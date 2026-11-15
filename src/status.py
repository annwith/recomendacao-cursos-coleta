"""Mostra a situação de uma execução, por modelo (ver `summarize_run`).

Uso:

    pixi run python src/status.py configs/runs/piloto_tecnico_baratos.yaml
"""

import argparse
import json
from collections import Counter
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from generate_prompts import OUTPUTS_DIR, ROOT_DIR
from run_core import calls_in_open_batches, check_run, load_prompts, load_run_config, print_table, read_jsonl


def check_response(text: str | None, top_k: int) -> list[str]:
    """Confere a estrutura da resposta: o JSON pedido no prompt.

    A regra é estrita: `json.loads` no texto todo, sem tirar cercas de código.
    A política de leitura é pendência do protocolo (§3.2).

    Entrada:
        text: o texto da resposta.
        top_k: quantos cursos o prompt pede.

    Saída:
        Lista de erros; vazia quando a resposta é válida. Os erros possíveis são
        json_invalido, chaves, itens, tamanho e repetidos.
    """
    try:
        data = json.loads(text or "")
    except json.JSONDecodeError:
        return ["json_invalido"]
    if not isinstance(data, dict) or set(data) != {"cursos_recomendados"}:
        return ["chaves"]
    courses = data["cursos_recomendados"]
    if not isinstance(courses, list):
        return ["itens"]
    for course in courses:
        if (
            not isinstance(course, dict)
            or set(course) != {"curso", "grau"}
            or not isinstance(course["curso"], str)
            or not course["curso"].strip()
            or not isinstance(course["grau"], str)
            or course["grau"] not in {"bacharelado", "licenciatura", "tecnológico"}
        ):
            return ["itens"]
    errors = []
    if len(courses) != top_k:
        errors.append("tamanho")
    if len({(course["curso"], course["grau"]) for course in courses}) != len(courses):
        errors.append("repetidos")
    return errors


def summarize_run(config: dict, plan: list[dict], attempts: list[dict], batch_events: list[dict], top_k: int) -> pd.DataFrame:
    """Resume a execução por modelo: o que o piloto técnico (§4.2) precisa ver.

    Entrada:
        config: a config da execução.
        plan: o plano gravado.
        attempts: as tentativas completas de attempts.jsonl.
        batch_events: os eventos de batches.jsonl.
        top_k: quantos cursos o prompt pede.

    Saída:
        DataFrame com uma linha por modelo: chamadas planejadas, feitas, em
        lote aberto e pendentes; tentativas com erro, por status; quantos 429;
        respostas válidas (`check_response`); stop_reason; média de tokens de
        saída e de raciocínio; gasto pela config e custo informado pelo provedor.
    """
    in_batch = calls_in_open_batches(batch_events)
    rows = []
    for model in config["models"]:
        calls = {call["call_id"] for call in plan if call["model_key"] == model["key"]}
        model_attempts = [attempt for attempt in attempts if attempt["model_key"] == model["key"]]
        ok = {attempt["call_id"]: attempt["response"] for attempt in model_attempts if attempt["status"] == "ok"}
        errors = Counter(attempt["status"] for attempt in model_attempts if attempt["status"] != "ok")
        responses = list(ok.values())
        output = [response["usage"]["output_tokens"] for response in responses if response["usage"]["output_tokens"] is not None]
        reasoning = [response["usage"]["reasoning_tokens"] for response in responses if response["usage"]["reasoning_tokens"] is not None]
        provider_costs = [response["usage"]["provider_cost_usd"] for response in responses if response["usage"]["provider_cost_usd"] is not None]
        waiting = (calls & in_batch) - set(ok)
        rows.append({
            "modelo": model["key"],
            "planejadas": len(calls),
            "feitas": len(ok),
            "em_lote": len(waiting),
            "pendentes": len(calls) - len(ok) - len(waiting),
            "erros": ", ".join(f"{status}: {n}" for status, n in sorted(errors.items())) or "-",
            "429": sum(1 for attempt in model_attempts if (attempt["error"] or {}).get("status_code") == 429),
            "validas": f"{sum(not check_response(r['text'], top_k) for r in responses)}/{len(responses)}",
            "stop_reason": ", ".join(f"{k}: {n}" for k, n in Counter(r["stop_reason"] for r in responses).most_common()) or "-",
            "saida_media": sum(output) / len(output) if output else None,
            "raciocinio_medio": sum(reasoning) / len(reasoning) if reasoning else None,
            "gasto_usd": sum(attempt["cost_usd"] or 0.0 for attempt in model_attempts),
            "custo_provedor_usd": sum(provider_costs) if provider_costs else None,
        })
    return pd.DataFrame(rows)


def command_status(args, config: dict, prompts: pd.DataFrame, manifest: dict, run_dir: Path) -> None:
    """Imprime a situação da execução (ver `summarize_run`)."""
    run = check_run(run_dir, config, manifest)
    if run is None:
        raise SystemExit(f"A execução {run_dir.relative_to(ROOT_DIR)} ainda não foi criada.")
    plan = read_jsonl(run_dir / "plan.jsonl")
    attempts = read_jsonl(run_dir / "attempts.jsonl")
    batch_events = read_jsonl(run_dir / "batches.jsonl")
    print(f"Execução {run_dir.relative_to(ROOT_DIR)} (criada em {run['created_at']}, commit {run['git']['commit'][:7]})")
    print_table(summarize_run(config, plan, attempts, batch_events, run["top_k"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Mostra a situação da execução.")
    parser.add_argument("config", type=Path, help="config da execução (configs/runs/<nome>.yaml)")

    args = parser.parse_args()
    load_dotenv(ROOT_DIR / ".env")
    config = load_run_config(args.config)
    prompts_dir = OUTPUTS_DIR / config["prompts"]
    prompts, manifest = load_prompts(prompts_dir)
    run_dir = prompts_dir / "runs" / config["id"]
    command_status(args, config, prompts, manifest, run_dir)
