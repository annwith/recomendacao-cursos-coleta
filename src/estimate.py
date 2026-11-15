"""Estima tokens e custo das chamadas que faltam numa execução.

Sem medida, a conta usa CHARS_PER_TOKEN e o `expected_output_tokens` de cada
modelo da config. `--count-tokens` conta os tokens de entrada no Claude, e
`--from-run` mede os tokens de uma execução já feita (ver `command_estimate`).

Uso:

    pixi run python src/estimate.py configs/runs/piloto_tecnico_baratos.yaml
"""

import argparse
import random
from pathlib import Path

import anthropic
import pandas as pd
from dotenv import load_dotenv

from generate_prompts import OUTPUTS_DIR, ROOT_DIR
from run_core import (
    CHARS_PER_TOKEN,
    build_plan,
    call_cost,
    check_run,
    load_prompts,
    load_run_config,
    print_table,
    read_jsonl,
)


def measure_run(run_dir: Path) -> dict:
    """Mede, por modelo, os tokens das chamadas "ok" de uma execução já feita (um piloto).

    Entrada:
        run_dir: a pasta da execução medida. O prompts.csv dela é o da pasta
            de prompts que a contém (outputs/<prompts>/runs/<id>).

    Saída:
        {model_key: {"chars_per_token": caracteres do prompt por token de
         entrada, "output_tokens": média de tokens de saída, "n": chamadas}}.
    """
    prompts, _ = load_prompts(run_dir.parent.parent)
    texts = dict(zip(prompts["prompt_id"], prompts["prompt"]))
    measured = {}
    ok = [attempt for attempt in read_jsonl(run_dir / "attempts.jsonl") if attempt["status"] == "ok"]
    for model_key in sorted({attempt["model_key"] for attempt in ok}):
        usages = [(texts[a["prompt_id"]], a["response"]["usage"]) for a in ok if a["model_key"] == model_key]
        usages = [(text, usage) for text, usage in usages if usage["input_tokens"] and usage["output_tokens"] is not None]
        if not usages:
            continue
        measured[model_key] = {
            "chars_per_token": sum(len(text) for text, _ in usages) / sum(usage["input_tokens"] for _, usage in usages),
            "output_tokens": sum(usage["output_tokens"] for _, usage in usages) / len(usages),
            "n": len(usages),
        }
    return measured


def count_chars_per_token(model: dict, texts: list[str]) -> float:
    """Conta os tokens de entrada de uma amostra com o `count_tokens` da Anthropic (gratuito).

    Saída:
        Caracteres por token na amostra.
    """
    client = anthropic.Anthropic()
    tokens = sum(
        client.messages.count_tokens(model=model["model"], messages=[{"role": "user", "content": text}]).input_tokens
        for text in texts
    )
    return sum(len(text) for text in texts) / tokens


def estimate_costs(config: dict, plan: list[dict], done: set, texts: dict, sources: dict) -> pd.DataFrame:
    """Estima tokens e custo das chamadas que faltam, por modelo.

    Entrada:
        config: a config da execução.
        plan: o plano (gravado, ou montado na hora se a execução não existe).
        done: call_ids já feitos, que saem da conta.
        texts: {prompt_id: texto}.
        sources: {model_key: {"chars_per_token", "input_source",
            "output_tokens" (média por chamada, ou None), "output_source"}}.

    Saída:
        DataFrame com uma linha por modelo: chamadas, restantes, tokens de
        entrada e de saída esperados (em milhões), custo esperado e pior caso
        (saída = max_tokens), já com o desconto do batch.
    """
    rows = []
    for model in config["models"]:
        calls = [call for call in plan if call["model_key"] == model["key"]]
        remaining = [call for call in calls if call["call_id"] not in done]
        source = sources[model["key"]]
        batch = model["mode"] == "batch"
        input_tokens = sum(len(texts[call["prompt_id"]]) for call in remaining) / source["chars_per_token"]
        output_tokens = None if source["output_tokens"] is None else source["output_tokens"] * len(remaining)
        rows.append({
            "modelo": model["key"],
            "modo": model["mode"],
            "chamadas": len(calls),
            "restantes": len(remaining),
            "entrada_mtok": input_tokens / 1e6,
            "saida_esperada_mtok": None if output_tokens is None else output_tokens / 1e6,
            "custo_esperado_usd": call_cost({"input_tokens": input_tokens, "output_tokens": output_tokens}, model, batch),
            "pior_caso_usd": call_cost(
                {"input_tokens": input_tokens, "output_tokens": config["max_tokens"] * len(remaining)}, model, batch
            ),
            "fonte_entrada": source["input_source"],
            "fonte_saida": source["output_source"],
        })
    return pd.DataFrame(rows)


def command_estimate(args, config: dict, prompts: pd.DataFrame, manifest: dict, run_dir: Path) -> None:
    """Imprime a estimativa de custo (ver `estimate_costs`)."""
    texts = dict(zip(prompts["prompt_id"], prompts["prompt"]))
    if check_run(run_dir, config, manifest) is not None:
        plan = read_jsonl(run_dir / "plan.jsonl")
        attempts = read_jsonl(run_dir / "attempts.jsonl")
        done = {attempt["call_id"] for attempt in attempts if attempt["status"] == "ok"}
    else:
        plan, done = build_plan(config, prompts), set()

    sources = {}
    for model in config["models"]:
        expected = model["expected_output_tokens"]
        sources[model["key"]] = {
            "chars_per_token": CHARS_PER_TOKEN,
            "input_source": f"aprox. ({CHARS_PER_TOKEN:g} caracteres/token)",
            "output_tokens": expected,
            "output_source": "config" if expected is not None else "sem estimativa",
        }
    if args.count_tokens:
        rng = random.Random(config["seed"])
        prompt_ids = sorted({call["prompt_id"] for call in plan})
        sample = [texts[prompt_id] for prompt_id in rng.sample(prompt_ids, min(50, len(prompt_ids)))]
        for model in config["models"]:
            if model["provider"] == "anthropic":
                sources[model["key"]]["chars_per_token"] = count_chars_per_token(model, sample)
                sources[model["key"]]["input_source"] = f"count_tokens ({len(sample)} prompts)"
    if args.from_run:
        for model_key, measured in measure_run(args.from_run).items():
            if model_key in sources:
                sources[model_key].update({
                    "chars_per_token": measured["chars_per_token"],
                    "input_source": f"medido ({measured['n']} chamadas)",
                    "output_tokens": measured["output_tokens"],
                    "output_source": f"medido ({measured['n']} chamadas)",
                })

    table = estimate_costs(config, plan, done, texts, sources)
    print_table(table)
    expected = table["custo_esperado_usd"]
    total = "?" if expected.isna().any() else f"US$ {expected.sum():,.2f}"
    print(f"\nTotal esperado: {total}. Pior caso: US$ {table['pior_caso_usd'].sum():,.2f}.")
    if config["budget_usd"] is not None:
        print(f"Orçamento da config: US$ {config['budget_usd']:,.2f}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Estima tokens e custo das chamadas que faltam.")
    parser.add_argument("config", type=Path, help="config da execução (configs/runs/<nome>.yaml)")
    parser.add_argument("--from-run", type=Path, help="pasta de uma execução já feita, para medir os tokens")
    parser.add_argument(
        "--count-tokens", action="store_true", help="conta os tokens de entrada no Claude com count_tokens (gratuito)"
    )

    args = parser.parse_args()
    load_dotenv(ROOT_DIR / ".env")
    config = load_run_config(args.config)
    prompts_dir = OUTPUTS_DIR / config["prompts"]
    prompts, manifest = load_prompts(prompts_dir)
    run_dir = prompts_dir / "runs" / config["id"]
    command_estimate(args, config, prompts, manifest, run_dir)
