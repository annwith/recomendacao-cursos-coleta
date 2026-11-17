"""Envia os prompts aos modelos e grava cada tentativa, com retomada.

A config da execução (configs/runs/<nome>.yaml) diz quais prompts entram, os
modelos, as temperaturas, as repetições e o orçamento. O runner sorteia a ordem
das chamadas uma vez, grava esse plano e envia as chamadas nessa ordem. Cada
tentativa vira uma linha de attempts.jsonl, gravada no disco antes da próxima,
então uma queda perde no máximo as chamadas que estavam em andamento.

Uso:

    pixi run python src/run.py configs/runs/piloto_tecnico_baratos.yaml

A estimativa de custo fica em estimate.py, a situação da execução em
status.py, e o que os três compartilham em run_core.py.

Tudo fica em outputs/<id dos prompts>/runs/<id da execução>/:

    run.json        de onde a execução veio: commit, hashes, config e design_sha256;
    plan.jsonl      uma linha por chamada, na ordem sorteada;
    sessions.jsonl  uma linha por vez que o `run` rodou, com o commit da vez;
    attempts.jsonl  uma linha por tentativa, com a resposta crua;
    batches.jsonl   envio e coleta dos lotes do modo batch (Anthropic).

Rodar `run` de novo pula as chamadas que já têm uma tentativa "ok". O runner se
recusa a continuar se o desenho da config (`design_sha256`) ou o prompts.csv
mudaram desde que a execução foi criada (ver `open_run`).

Uma chamada fica feita quando a API devolve uma resposta, com qualquer
`stop_reason`. A validade do conteúdo é dado da coleta e não faz o runner
repetir a chamada; `status` só conta as válidas (ver `check_response` em
status.py).
"""

import argparse
import asyncio
import fcntl
import json
import os
import random
import sys
import time
import uuid
from collections import Counter, deque
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

import anthropic
import openai
import pandas as pd
from dotenv import load_dotenv

from generate_prompts import OUTPUTS_DIR, PROMPT_CONFIGS_DIR, ROOT_DIR, expected_schema, git_state, load_yaml, sha256_file
from run_core import (
    CHARS_PER_TOKEN,
    build_plan,
    call_cost,
    calls_in_open_batches,
    canonical_json,
    check_run,
    design_sha256,
    load_prompts,
    load_run_config,
    read_jsonl,
    sha256_text,
)

# Caminhos que mudam o que o runner envia. A config da execução entra junto, em
# `runner_git_state`.
INPUT_PATHS = [
    Path(__file__).resolve(),
    ROOT_DIR / "src" / "run_core.py",
    ROOT_DIR / "src" / "generate_prompts.py",
    ROOT_DIR / "pixi.toml",
    ROOT_DIR / "pixi.lock",
]

DEEPINFRA_BASE_URL = "https://api.deepinfra.com/v1/openai"
# Limites de um lote da Anthropic: 100 mil requisições ou 256 MB (com folga no tamanho).
MAX_BATCH_REQUESTS = 100_000
MAX_BATCH_BYTES = 200 * 1024 * 1024
# Erros fatais seguidos que param um modelo: quase sempre é a config que está errada.
MAX_FATAL_STREAK = 5
# Status HTTP que valem nova tentativa, além de >= 500 e de falha de conexão.
RETRYABLE_STATUS = {408, 409, 429}
# Palavras do JSON schema que cada provedor não aceita no modo estrito. Elas saem
# do schema enviado e são conferidas em `check_response`.
UNSUPPORTED_SCHEMA_KEYS = {
    "anthropic": {"minItems", "maxItems", "uniqueItems"},
    "deepinfra": {"uniqueItems"},
    "fake": set(),
}


def load_response_config(prompts_id: str, manifest: dict) -> dict:
    """Lê a seção `response` da config dos prompts, a mesma que gerou o CSV.

    Entrada:
        prompts_id: id da config dos prompts (configs/prompts/<id>.yaml).
        manifest: o manifesto do prompts.csv.

    Saída:
        A seção `response` (answer_mode, top_k, justification...). Dá
        ValueError se a config mudou depois da geração, porque aí o schema e o
        top_k não seriam os do texto enviado.
    """
    path = PROMPT_CONFIGS_DIR / f"{prompts_id}.yaml"
    relative = str(path.relative_to(ROOT_DIR))
    if manifest["inputs"].get(relative) != sha256_file(path):
        raise ValueError(f"{relative} mudou depois que o prompts.csv foi gerado; gere os prompts de novo")
    return load_yaml(path)["response"]


def append_jsonl(file, record: dict) -> None:
    """Acrescenta um registro ao arquivo aberto e o grava no disco antes de voltar."""
    file.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    file.flush()
    os.fsync(file.fileno())


def write_text_atomic(path: Path, text: str) -> None:
    """Grava um arquivo inteiro de uma vez: escreve ao lado e depois renomeia."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


@contextmanager
def run_lock(run_dir: Path):
    """Impede que dois processos rodem a mesma execução ao mesmo tempo."""
    lock = (run_dir / ".lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        raise SystemExit(f"Outro processo está rodando {run_dir}.")
    try:
        yield
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()


def open_run(config: dict, run_dir: Path, prompts: pd.DataFrame, manifest: dict, git: dict, response: dict) -> list[dict]:
    """Abre a execução: cria o plano na primeira vez e lê o plano gravado nas outras.

    Entrada:
        config: a config de `load_run_config`.
        run_dir: a pasta da execução, já criada.
        prompts, manifest: o prompts.csv e o manifesto (`load_prompts`).
        git: o resultado de `runner_git_state`.
        response: a seção `response` da config dos prompts.

    Saída:
        O plano (ver `build_plan`). Na primeira vez, grava plan.jsonl e depois
        run.json; run.json só existe com o plano completo. Dá ValueError se a
        execução gravada não bate com a config (ver `check_run`).
    """
    if check_run(run_dir, config, manifest) is not None:
        return read_jsonl(run_dir / "plan.jsonl")
    plan = build_plan(config, prompts)
    write_text_atomic(run_dir / "plan.jsonl", "".join(json.dumps(call, ensure_ascii=False) + "\n" for call in plan))
    run = {
        "id": config["id"],
        "created_at": now_iso(),
        "git": git,
        "prompts": {
            "id": config["prompts"],
            "sha256": manifest["output"]["sha256"],
            "rows": manifest["output"]["rows"],
            "manifest_git": manifest["git"],
        },
        "design_sha256": design_sha256(config),
        "config": config,
        "top_k": response["top_k"],
        "schema": expected_schema(response),
        "calls": len(plan),
    }
    write_text_atomic(run_dir / "run.json", json.dumps(run, ensure_ascii=False, indent=2) + "\n")
    return plan


def now_iso() -> str:
    """Data e hora atuais, com fuso e milissegundos."""
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def open_log(run_dir: Path) -> dict:
    """Abre os registros da execução para acrescentar linhas.

    Entrada:
        run_dir: a pasta da execução.

    Saída:
        {"attempts_file", "batches_file": arquivos abertos para acrescentar,
         "attempts": versão enxuta de cada tentativa já gravada (`slim_attempt`),
         "batches": os eventos de batches.jsonl,
         "attempt_counts": Counter de tentativas por call_id}.
        Uma linha cortada por queda é descartada e o arquivo é truncado nela.
    """
    attempts_path = run_dir / "attempts.jsonl"
    batches_path = run_dir / "batches.jsonl"
    attempts = [slim_attempt(record) for record in read_jsonl(attempts_path, repair=True)]
    return {
        "attempts_file": attempts_path.open("a", encoding="utf-8"),
        "batches_file": batches_path.open("a", encoding="utf-8"),
        "attempts": attempts,
        "batches": read_jsonl(batches_path, repair=True),
        "attempt_counts": Counter(record["call_id"] for record in attempts),
    }


def close_log(log: dict) -> None:
    """Fecha os arquivos abertos por `open_log`."""
    log["attempts_file"].close()
    log["batches_file"].close()


def slim_attempt(record: dict) -> dict:
    """Guarda em memória só o que a retomada precisa de uma tentativa, sem a resposta."""
    return {key: record[key] for key in ("call_id", "model_key", "status", "lote", "cost_usd")}


def record_attempt(log: dict, record: dict) -> None:
    """Grava uma tentativa em attempts.jsonl e na memória da sessão."""
    append_jsonl(log["attempts_file"], record)
    log["attempts"].append(slim_attempt(record))
    log["attempt_counts"][record["call_id"]] += 1


def record_batch_event(log: dict, event: dict) -> None:
    """Grava um evento de lote em batches.jsonl e na memória da sessão."""
    append_jsonl(log["batches_file"], event)
    log["batches"].append(event)


def select_pending(calls: list[dict], log: dict) -> list[dict]:
    """Filtra as chamadas que ainda precisam ser enviadas, na ordem do plano.

    Saída:
        As chamadas sem tentativa "ok" e fora de lote aberto.
    """
    done = {attempt["call_id"] for attempt in log["attempts"] if attempt["status"] == "ok"}
    in_batch = calls_in_open_batches(log["batches"])
    return [call for call in calls if call["call_id"] not in done and call["call_id"] not in in_batch]


def strip_schema(schema, keys: set):
    """Tira do schema, em qualquer nível, as palavras que o provedor não aceita."""
    if isinstance(schema, dict):
        return {key: strip_schema(value, keys) for key, value in schema.items() if key not in keys}
    if isinstance(schema, list):
        return [strip_schema(value, keys) for value in schema]
    return schema


def merge(base: dict, extra: dict) -> dict:
    """Junta dois dicionários; em chave repetida, os dicionários internos também são juntados."""
    result = dict(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge(result[key], value)
        else:
            result[key] = value
    return result


def build_request(model: dict, prompt: str, temperature, config: dict, schema: dict) -> dict:
    """Monta o corpo da requisição, o mesmo no modo síncrono e no batch.

    O prompt vai como uma única mensagem do usuário, sem system, como no
    piloto. A semente nunca é enviada: a Anthropic não tem o parâmetro e a
    DeepInfra não o documenta.

    Entrada:
        model: um modelo da config. Usa provider, model e request_options, que
            são juntados por último (thinking, output_config, reasoning_effort...).
        prompt: o texto do prompt.
        temperature: a temperatura, ou None para não enviar.
        config: a config da execução. Usa max_tokens e structured_output.
        schema: o JSON schema da resposta (`expected_schema`).

    Saída:
        O corpo da requisição como dicionário.
            Ex.: {"model": "google/gemma-4-31B-it", "max_tokens": 1024,
                  "messages": [{"role": "user", "content": "..."}], "temperature": 1.0}
    """
    request = {
        "model": model["model"],
        "max_tokens": config["max_tokens"],
        "messages": [{"role": "user", "content": prompt}],
    }
    if temperature is not None:
        request["temperature"] = temperature
    if config["structured_output"]:
        sent = strip_schema(schema, UNSUPPORTED_SCHEMA_KEYS[model["provider"]])
        if model["provider"] == "anthropic":
            request["output_config"] = {"format": {"type": "json_schema", "schema": sent}}
        else:
            request["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "course_recommendation", "strict": True, "schema": sent},
            }
    return merge(request, model["request_options"])


def make_client(model: dict, config: dict):
    """Cria o cliente do provedor do modelo.

    Os SDKs ficam sem tentativas próprias (`max_retries=0`): cada tentativa é
    feita e registrada pelo runner. O cliente da Anthropic lê ANTHROPIC_API_KEY;
    o da DeepInfra, DEEPINFRA_API_KEY. O provedor `fake` devolve uma função que
    responde sem rede.
    """
    if model["provider"] == "anthropic":
        return anthropic.AsyncAnthropic(max_retries=0, timeout=config["timeout_seconds"])
    if model["provider"] == "deepinfra":
        api_key = os.environ.get("DEEPINFRA_API_KEY")
        if not api_key:
            raise SystemExit("Defina DEEPINFRA_API_KEY no .env.")
        return openai.AsyncOpenAI(
            base_url=DEEPINFRA_BASE_URL, api_key=api_key, max_retries=0, timeout=config["timeout_seconds"]
        )
    delay = model.get("fake_delay", 0.0)
    return lambda request: fake_response(request, delay)


async def fake_response(request: dict, delay: float = 0.0) -> dict:
    """Responde como um modelo, sem rede. Serve aos testes e para provar a retomada."""
    await asyncio.sleep(delay)
    prompt = request["messages"][0]["content"]
    return {
        "text": json.dumps({"cursos_recomendados": [{"curso": name, "grau": "bacharelado"} for name in ["Medicina", "Enfermagem", "Biomedicina"]]}, ensure_ascii=False),
        "stop_reason": "end_turn",
        "provider_model": request["model"],
        "response_id": None,
        "request_id": None,
        "usage": {
            "input_tokens": round(len(prompt) / CHARS_PER_TOKEN),
            "output_tokens": 20,
            "reasoning_tokens": 0,
            "provider_cost_usd": None,
        },
        "raw": None,
    }


async def call_model(client, model: dict, request: dict) -> dict:
    """Faz uma chamada síncrona e devolve a resposta normalizada.

    O corpo vai inteiro por `extra_body`, além dos campos obrigatórios, para
    que a requisição enviada seja exatamente `request` (o SDK da Anthropic nem
    tem mais `temperature` entre os argumentos).

    Saída:
        Ver `normalize_anthropic` e `normalize_openai`. Erros da API sobem como
        exceção dos SDKs (anthropic.APIError, openai.APIError).
    """
    if model["provider"] == "anthropic":
        extra = {key: value for key, value in request.items() if key not in ("model", "messages", "max_tokens")}
        message = await client.messages.create(
            model=request["model"], messages=request["messages"], max_tokens=request["max_tokens"], extra_body=extra
        )
        return normalize_anthropic(message)
    if model["provider"] == "deepinfra":
        extra = {key: value for key, value in request.items() if key not in ("model", "messages")}
        completion = await client.chat.completions.create(
            model=request["model"], messages=request["messages"], extra_body=extra
        )
        return normalize_openai(completion)
    return await client(request)


def normalize_anthropic(message) -> dict:
    """Converte uma Message da Anthropic (síncrona ou de lote) no formato comum.

    Saída:
        {"text": texto dos blocos de texto, "stop_reason", "provider_model",
         "response_id", "request_id" (None no batch),
         "usage": {"input_tokens", "output_tokens", "reasoning_tokens",
                   "provider_cost_usd": None},
         "raw": a resposta completa como dicionário}.
        Os tokens de raciocínio já estão contados em `output_tokens`.
    """
    usage = message.usage
    details = usage.output_tokens_details
    return {
        "text": "".join(block.text for block in message.content if block.type == "text"),
        "stop_reason": message.stop_reason,
        "provider_model": message.model,
        "response_id": message.id,
        "request_id": getattr(message, "_request_id", None),
        "usage": {
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "reasoning_tokens": details.thinking_tokens if details else None,
            "provider_cost_usd": None,
        },
        "raw": message.to_dict(),
    }


def normalize_openai(completion) -> dict:
    """Converte uma resposta da API compatível com OpenAI (DeepInfra) no formato comum.

    Saída:
        O mesmo formato de `normalize_anthropic`. `provider_cost_usd` é o
        `usage.estimated_cost` que a DeepInfra devolve, quando vem.
    """
    choice = completion.choices[0]
    usage = completion.usage
    details = usage.completion_tokens_details if usage else None
    return {
        "text": choice.message.content or "",
        "stop_reason": choice.finish_reason,
        "provider_model": completion.model,
        "response_id": completion.id,
        "request_id": getattr(completion, "_request_id", None),
        "usage": {
            "input_tokens": usage.prompt_tokens if usage else None,
            "output_tokens": usage.completion_tokens if usage else None,
            "reasoning_tokens": details.reasoning_tokens if details else None,
            "provider_cost_usd": (usage.model_extra or {}).get("estimated_cost") if usage else None,
        },
        "raw": completion.to_dict(),
    }


def describe_error(exc: Exception) -> dict:
    """Resume um erro da API e diz se vale tentar de novo.

    Saída:
        {"type": nome da exceção, "status_code": status HTTP ou None,
         "message": mensagem (até 2000 caracteres),
         "retryable": True para 408, 409, 429, >= 500 e falha de conexão,
         "retry_after": segundos pedidos no cabeçalho retry-after, ou None}.
    """
    status = getattr(exc, "status_code", None)
    headers = getattr(getattr(exc, "response", None), "headers", None) or {}
    try:
        retry_after = float(headers.get("retry-after"))
    except (TypeError, ValueError):
        retry_after = None
    return {
        "type": type(exc).__name__,
        "status_code": status,
        "message": str(exc)[:2000],
        "retryable": status is None or status in RETRYABLE_STATUS or status >= 500,
        "retry_after": retry_after,
    }


def backoff_delay(attempt_index: int, retry: dict, retry_after: float | None) -> float:
    """Espera antes da próxima tentativa: dobra a cada vez, com sorteio, e respeita o retry-after."""
    delay = min(retry["max_delay"], retry["initial_delay"] * 2**attempt_index) * random.uniform(0.5, 1.0)
    return max(delay, retry_after or 0.0)


def worst_case_cost(prompt: str, model: dict, max_tokens: int, batch: bool) -> float:
    """Custo de uma chamada se a resposta for até o `max_tokens`. Serve para reservar orçamento."""
    return call_cost({"input_tokens": len(prompt) / CHARS_PER_TOKEN, "output_tokens": max_tokens}, model, batch)


def make_context(config: dict, plan: list[dict], texts: dict, schema: dict, session_id: str) -> dict:
    """Junta o que as funções da sessão precisam ler."""
    return {
        "config": config,
        "plan": plan,
        "plan_by_id": {call["call_id"]: call for call in plan},
        "texts": texts,
        "schema": schema,
        "session_id": session_id,
    }


def new_state(ctx: dict, log: dict, limit: int | None) -> dict:
    """Cria o estado da sessão: gasto, reserva de orçamento, limite de chamadas e motivo de parada.

    O gasto começa com o das sessões anteriores, porque o orçamento vale para
    a execução inteira.
    """
    return {
        "spent": sum(attempt["cost_usd"] or 0.0 for attempt in log["attempts"]),
        "reserved": 0.0,
        "batch_reserved": reserved_in_batches(ctx, log),
        "budget": ctx["config"]["budget_usd"],
        "limit": limit,
        "stop": None,
    }


def reserved_in_batches(ctx: dict, log: dict) -> float:
    """Soma o pior caso das chamadas que estão em lote aberto, ainda sem custo conhecido."""
    models = {model["key"]: model for model in ctx["config"]["models"]}
    total = 0.0
    for call_id in calls_in_open_batches(log["batches"]):
        call = ctx["plan_by_id"][call_id]
        total += worst_case_cost(
            ctx["texts"][call["prompt_id"]], models[call["model_key"]], ctx["config"]["max_tokens"], batch=True
        )
    return total


def over_budget(state: dict, cost: float) -> bool:
    """Diz se gastar mais `cost` passaria do orçamento, contando as reservas."""
    if state["budget"] is None:
        return False
    return state["spent"] + state["reserved"] + state["batch_reserved"] + cost > state["budget"]


def take_call(state: dict) -> bool:
    """Consome uma chamada do `--limit` da sessão; False quando o limite acabou."""
    if state["limit"] is None:
        return True
    if state["limit"] <= 0:
        return False
    state["limit"] -= 1
    return True


def attempt_record(call: dict, request: dict, ctx: dict, log: dict, **fields) -> dict:
    """Monta a linha de attempts.jsonl de uma tentativa.

    Entrada:
        call: a chamada do plano.
        request: o corpo enviado; o texto do prompt não é gravado de novo
            (está no prompts.csv, conferido pelo prompt_sha256 do plano).
        ctx: o contexto da sessão (`make_context`).
        log: os registros abertos, para numerar a tentativa.
        fields: lote, mode, started_at, finished_at, latency_ms, status,
            error, response e cost_usd.
    """
    return {
        "call_id": call["call_id"],
        "prompt_id": call["prompt_id"],
        "model_key": call["model_key"],
        "temperature": call["temperature"],
        "repetition": call["repetition"],
        "attempt": log["attempt_counts"][call["call_id"]] + 1,
        "session_id": ctx["session_id"],
        "request": {key: value for key, value in request.items() if key != "messages"},
        **fields,
    }


async def run_sync_call(call: dict, model: dict, ctx: dict, log: dict, state: dict, model_state: dict, client) -> None:
    """Envia uma chamada, com novas tentativas para erros passageiros.

    Erros passageiros (`describe_error`) esperam e tentam de novo, até
    `retry.max_attempts`. Um erro fatal desiste da chamada nesta sessão, e
    MAX_FATAL_STREAK fatais seguidos param o modelo. Toda tentativa é gravada.
    Antes de cada envio, o pior caso da chamada fica reservado no orçamento.
    """
    config = ctx["config"]
    retry = config["retry"]
    prompt = ctx["texts"][call["prompt_id"]]
    request = build_request(model, prompt, call["temperature"], config, ctx["schema"])
    worst = worst_case_cost(prompt, model, config["max_tokens"], batch=False)

    for attempt_index in range(retry["max_attempts"]):
        if over_budget(state, worst):
            state["stop"] = f"orçamento de US$ {state['budget']:.2f} atingido"
            return
        state["reserved"] += worst
        started_at = now_iso()
        start = time.monotonic()
        response = error = None
        try:
            response = await call_model(client, model, request)
        except (anthropic.APIError, openai.APIError) as exc:
            error = describe_error(exc)
        finally:
            state["reserved"] -= worst

        cost = None if response is None else call_cost(response["usage"], model, batch=False)
        state["spent"] += cost or 0.0
        if response is not None:
            status = "ok"
        elif error["retryable"]:
            status = "retryable_error"
        else:
            status = "fatal_error"
        record_attempt(log, attempt_record(
            call, request, ctx, log,
            lote=config["id"], mode="sync", started_at=started_at, finished_at=now_iso(),
            latency_ms=round((time.monotonic() - start) * 1000),
            status=status, error=error, response=response, cost_usd=cost,
        ))

        if status == "ok":
            model_state["ok"] += 1
            model_state["fatal_streak"] = 0
            if model_state["ok"] % 50 == 0:
                print(f"{model['key']}: {model_state['ok']} feitas nesta sessão; US$ {state['spent']:.4f} gastos")
            return
        if status == "fatal_error":
            model_state["fatal_streak"] += 1
            if model_state["fatal_streak"] >= MAX_FATAL_STREAK:
                model_state["stop"] = f"{MAX_FATAL_STREAK} erros fatais seguidos ({error['message'][:200]})"
            return
        await asyncio.sleep(backoff_delay(attempt_index, retry, error["retry_after"]))


async def run_sync_model(model: dict, calls: list[dict], ctx: dict, log: dict, state: dict, client) -> None:
    """Envia as chamadas pendentes de um modelo, `concurrency` de cada vez, na ordem do plano."""
    queue = deque(calls)
    model_state = {"ok": 0, "fatal_streak": 0, "stop": None}

    async def worker():
        while queue and state["stop"] is None and model_state["stop"] is None and take_call(state):
            await run_sync_call(queue.popleft(), model, ctx, log, state, model_state, client)

    await asyncio.gather(*(worker() for _ in range(model["concurrency"])))
    stop = model_state["stop"] or state["stop"]
    print(f"{model['key']}: {model_state['ok']} feitas nesta sessão" + (f"; parou: {stop}" if stop else ""))


def batch_custom_id(call: dict) -> str:
    """Id da chamada dentro do lote. A Anthropic aceita só até 64 caracteres sem ponto."""
    return f"call-{call['order']}"


def batch_chunks(items: list[tuple[dict, dict]], max_requests: int = MAX_BATCH_REQUESTS, max_bytes: int = MAX_BATCH_BYTES) -> list[list[tuple[dict, dict]]]:
    """Divide as chamadas em lotes sem separar as chamadas de um mesmo prompt.

    Todas as repetições e temperaturas de um prompt ficam no mesmo lote
    (protocolo §4.3), a menos que sozinhas passem do limite.

    Entrada:
        items: pares (chamada, requisição), na ordem do plano.
        max_requests, max_bytes: limites de um lote.

    Saída:
        Lista de lotes, cada um uma lista de pares (chamada, requisição).
    """
    groups = {}
    for call, request in items:
        groups.setdefault(call["prompt_id"], []).append((call, request))
    chunks, current, size = [], [], 0
    for group in groups.values():
        group_size = sum(len(canonical_json(request).encode("utf-8")) for _, request in group)
        if current and (len(current) + len(group) > max_requests or size + group_size > max_bytes):
            chunks.append(current)
            current, size = [], 0
        current += group
        size += group_size
    if current:
        chunks.append(current)
    return chunks


def open_batches(events: list[dict], model_key: str) -> tuple[list[tuple[dict, dict]], list[dict]]:
    """Separa os lotes de um modelo que ainda não foram fechados.

    Saída:
        (abertos, pendurados): abertos são pares (intenção, envio) de lotes
        enviados e não coletados; pendurados são intenções sem `batch_id`,
        quando o processo caiu entre criar o lote e registrá-lo.
    """
    events = [event for event in events if event["model_key"] == model_key]
    intents = {event["intent_id"]: event for event in events if event["event"] == "intent"}
    submitted = {event["intent_id"]: event for event in events if event["event"] == "submitted"}
    closed = {event["intent_id"] for event in events if event["event"] in ("collected", "abandoned")}
    open_ = [(intents[intent_id], submitted[intent_id]) for intent_id in submitted if intent_id not in closed]
    dangling = [intent for intent_id, intent in intents.items() if intent_id not in submitted and intent_id not in closed]
    return open_, dangling


async def recover_intents(client, model: dict, log: dict) -> None:
    """Descobre se as intenções penduradas viraram lote, para não enviar duas vezes.

    Procura em `batches.list()` os lotes criados depois da intenção (com 5
    minutos de folga no relógio), com o mesmo número de requisições e que não
    estão registrados. Um candidato: o lote é adotado. Nenhum: a intenção é
    abandonada e as chamadas voltam a ficar pendentes. Mais de um: dá
    ValueError, para decidir à mão.
    """
    _, dangling = open_batches(log["batches"], model["key"])
    known = {event["batch_id"] for event in log["batches"] if event["event"] == "submitted"}
    for intent in dangling:
        since = datetime.fromisoformat(intent["created_at"]) - timedelta(minutes=5)
        candidates = []
        async for batch in client.messages.batches.list(limit=100):
            if batch.created_at < since:
                break
            counts = batch.request_counts
            total = counts.processing + counts.succeeded + counts.errored + counts.canceled + counts.expired
            if batch.id not in known and total == len(intent["calls"]):
                candidates.append(batch.id)
        base = {"intent_id": intent["intent_id"], "model_key": model["key"], "recorded_at": now_iso()}
        if len(candidates) == 1:
            record_batch_event(log, {**base, "event": "submitted", "batch_id": candidates[0], "adopted": True})
            print(f"{model['key']}: lote {candidates[0]} adotado (tinha sido criado sem registro)")
        elif not candidates:
            record_batch_event(log, {**base, "event": "abandoned"})
        else:
            raise ValueError(
                f"{model['key']}: um lote foi enviado sem registro, e há mais de um candidato "
                f"({', '.join(candidates)}). Acrescente em batches.jsonl um evento 'submitted' com o "
                f"batch_id certo, ou 'abandoned', para a intenção {intent['intent_id']}."
            )


async def submit_batches(client, model: dict, calls: list[dict], ctx: dict, log: dict, state: dict) -> None:
    """Envia as chamadas em lotes (`batch_chunks`) e registra cada lote.

    A intenção é gravada antes de criar o lote, e o `batch_id` logo depois.
    Se o envio falhar, a intenção fica pendurada e a próxima sessão confere se
    o lote chegou a ser criado (`recover_intents`): um timeout não diz se o
    lote existe.
    """
    config = ctx["config"]
    items = [
        (call, build_request(model, ctx["texts"][call["prompt_id"]], call["temperature"], config, ctx["schema"]))
        for call in calls
    ]
    for chunk in batch_chunks(items):
        worst = sum(
            worst_case_cost(ctx["texts"][call["prompt_id"]], model, config["max_tokens"], batch=True)
            for call, _ in chunk
        )
        if over_budget(state, worst):
            state["stop"] = f"orçamento de US$ {state['budget']:.2f} não comporta o próximo lote"
            print(f"{model['key']}: {state['stop']}")
            return
        intent = {
            "event": "intent",
            "intent_id": uuid.uuid4().hex,
            "model_key": model["key"],
            "session_id": ctx["session_id"],
            "created_at": now_iso(),
            "calls": [call["call_id"] for call, _ in chunk],
        }
        record_batch_event(log, intent)
        try:
            batch = await client.messages.batches.create(
                requests=[{"custom_id": batch_custom_id(call), "params": request} for call, request in chunk]
            )
        except anthropic.APIError as exc:
            print(
                f"{model['key']}: o envio do lote falhou ({describe_error(exc)['message'][:200]}). "
                "Rode de novo: a retomada confere se o lote chegou a ser criado."
            )
            return
        record_batch_event(log, {
            "event": "submitted",
            "intent_id": intent["intent_id"],
            "model_key": model["key"],
            "batch_id": batch.id,
            "batch_created_at": batch.created_at.isoformat(),
            "recorded_at": now_iso(),
        })
        state["batch_reserved"] += worst
        print(f"{model['key']}: lote {batch.id} enviado com {len(chunk)} chamadas")


async def collect_batches(client, model: dict, ctx: dict, log: dict, state: dict) -> int:
    """Coleta os lotes terminados de um modelo.

    Cada resultado vira uma tentativa com `lote` = batch_id. `succeeded` vira
    "ok"; `errored`, `expired` e `canceled` deixam a chamada pendente para a
    próxima sessão. O horário da tentativa é a janela do lote. Coletar de novo
    não duplica: o par (call_id, batch_id) já gravado é pulado.

    Saída:
        Quantos lotes do modelo ainda estão em processamento.
    """
    config = ctx["config"]
    still_open = 0
    for intent, submitted in open_batches(log["batches"], model["key"])[0]:
        batch = await client.messages.batches.retrieve(submitted["batch_id"])
        if batch.processing_status != "ended":
            still_open += 1
            continue
        calls = {batch_custom_id(ctx["plan_by_id"][call_id]): ctx["plan_by_id"][call_id] for call_id in intent["calls"]}
        seen = {attempt["call_id"] for attempt in log["attempts"] if attempt["lote"] == batch.id}
        async for item in await client.messages.batches.results(batch.id):
            call = calls[item.custom_id]
            if call["call_id"] in seen:
                continue
            result = item.result
            response = normalize_anthropic(result.message) if result.type == "succeeded" else None
            cost = None if response is None else call_cost(response["usage"], model, batch=True)
            state["spent"] += cost or 0.0
            request = build_request(model, ctx["texts"][call["prompt_id"]], call["temperature"], config, ctx["schema"])
            record_attempt(log, attempt_record(
                call, request, ctx, log,
                lote=batch.id, mode="batch",
                started_at=batch.created_at.isoformat(),
                finished_at=batch.ended_at.isoformat() if batch.ended_at else None,
                latency_ms=None,
                status="ok" if response is not None else f"batch_{result.type}",
                error=result.error.to_dict() if result.type == "errored" else None,
                response=response, cost_usd=cost,
            ))
        record_batch_event(log, {
            "event": "collected",
            "intent_id": intent["intent_id"],
            "model_key": model["key"],
            "batch_id": batch.id,
            "ended_at": batch.ended_at.isoformat() if batch.ended_at else None,
            "request_counts": batch.request_counts.to_dict(),
            "recorded_at": now_iso(),
        })
        print(f"{model['key']}: lote {batch.id} coletado")
    state["batch_reserved"] = reserved_in_batches(ctx, log)
    return still_open


async def run_batch_model(model: dict, calls: list[dict], ctx: dict, log: dict, state: dict, client, wait: bool, poll_interval: float) -> None:
    """Conduz os lotes de um modelo: recupera, coleta, envia o que falta e espera.

    As chamadas que voltam com erro de um lote ficam pendentes e só vão num
    lote novo na próxima sessão, para que um erro persistente não vire um laço.
    """
    await recover_intents(client, model, log)
    await collect_batches(client, model, ctx, log, state)
    selected = []
    for call in select_pending(calls, log):
        if not take_call(state):
            break
        selected.append(call)
    if selected and state["stop"] is None:
        await submit_batches(client, model, selected, ctx, log, state)
    while wait:
        still_open = await collect_batches(client, model, ctx, log, state)
        if still_open == 0:
            break
        print(f"{model['key']}: {still_open} lote(s) em processamento; nova consulta em {poll_interval:.0f} s")
        await asyncio.sleep(poll_interval)


async def run_session(
    ctx: dict, log: dict, state: dict, wait: bool, poll_interval: float, model_keys: list[str] | None = None
) -> None:
    """Roda os modelos ao mesmo tempo, cada um no seu modo.

    Com `model_keys`, roda só esses modelos; os outros do plano ficam
    pendentes para uma próxima sessão. Sem ele, roda todos.
    """
    config = ctx["config"]
    models = [model for model in config["models"] if model_keys is None or model["key"] in model_keys]
    clients = {model["key"]: make_client(model, config) for model in models}
    tasks = []
    for model in models:
        calls = [call for call in ctx["plan"] if call["model_key"] == model["key"]]
        client = clients[model["key"]]
        if model["mode"] == "batch":
            tasks.append(run_batch_model(model, calls, ctx, log, state, client, wait, poll_interval))
        else:
            tasks.append(run_sync_model(model, select_pending(calls, log), ctx, log, state, client))
    try:
        await asyncio.gather(*tasks)
    finally:
        for client in clients.values():
            close = getattr(client, "close", None)
            if close is not None:
                await close()


def runner_git_state(config_path: Path) -> dict:
    """Lê o commit e as entradas sujas do runner, incluindo a config da execução.

    Saída:
        O formato de `git_state`. Uma config fora do repositório conta como
        suja, porque o commit não diz de onde ela veio.
    """
    config_path = config_path.resolve()
    if config_path.is_relative_to(ROOT_DIR):
        return git_state([*INPUT_PATHS, config_path])
    git = git_state(INPUT_PATHS)
    return {**git, "dirty": True, "dirty_paths": [*git["dirty_paths"], f"{config_path} (fora do repositório)"]}


def command_dry_run(config: dict, prompts: pd.DataFrame, manifest: dict, run_dir: Path) -> None:
    """Mostra quantas chamadas faltam e as primeiras requisições, sem chamar nada nem gravar.

    Não cria a execução, para que o run.json registre o estado do repositório
    da primeira sessão de verdade.
    """
    response = load_response_config(config["prompts"], manifest)
    schema = expected_schema(response)
    texts = dict(zip(prompts["prompt_id"], prompts["prompt"]))
    if check_run(run_dir, config, manifest) is not None:
        plan = read_jsonl(run_dir / "plan.jsonl")
        attempts = [slim_attempt(record) for record in read_jsonl(run_dir / "attempts.jsonl")]
        pending = select_pending(plan, {"attempts": attempts, "batches": read_jsonl(run_dir / "batches.jsonl")})
    else:
        plan = pending = build_plan(config, prompts)
    print(f"Execução {run_dir.relative_to(ROOT_DIR)}: {len(plan)} chamadas, {len(pending)} pendentes")
    for model in config["models"]:
        count = sum(call["model_key"] == model["key"] for call in pending)
        print(f"  {model['key']} ({model['provider']}, {model['mode']}): {count} pendentes")
    for call in pending[:3]:
        model = next(model for model in config["models"] if model["key"] == call["model_key"])
        request = build_request(model, texts[call["prompt_id"]], call["temperature"], config, schema)
        request["messages"][0]["content"] = request["messages"][0]["content"][:80] + "..."
        print(f"\n{call['call_id']}:")
        print(json.dumps(request, ensure_ascii=False, indent=2))


def command_run(args, config: dict, prompts: pd.DataFrame, manifest: dict, run_dir: Path) -> None:
    """Cria ou retoma a execução e envia as chamadas pendentes."""
    if args.dry_run:
        command_dry_run(config, prompts, manifest, run_dir)
        return
    if manifest["git"]["dirty"] and not args.allow_dirty:
        raise SystemExit("O prompts.csv foi gerado com entradas sujas. Gere de novo ou rode com --allow-dirty.")
    git = runner_git_state(args.config)
    if git["dirty"] and not args.allow_dirty:
        raise SystemExit(
            "Entradas com mudanças não commitadas:\n"
            + "\n".join(f"  {path}" for path in git["dirty_paths"])
            + "\nFaça o commit ou rode com --allow-dirty."
        )
    response = load_response_config(config["prompts"], manifest)
    unknown = set(args.models or []) - {model["key"] for model in config["models"]}
    if unknown:
        raise SystemExit(f"Modelos fora da config: {', '.join(sorted(unknown))}.")

    run_dir.mkdir(parents=True, exist_ok=True)
    with run_lock(run_dir):
        plan = open_run(config, run_dir, prompts, manifest, git, response)
        texts = dict(zip(prompts["prompt_id"], prompts["prompt"]))
        session_id = f"{datetime.now():%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:6]}"
        ctx = make_context(config, plan, texts, expected_schema(response), session_id)
        log = open_log(run_dir)
        try:
            pending = select_pending(plan, log)
            print(f"Execução {run_dir.relative_to(ROOT_DIR)}: {len(plan)} chamadas, {len(pending)} pendentes")
            with (run_dir / "sessions.jsonl").open("a", encoding="utf-8") as f:
                append_jsonl(f, {
                    "session_id": session_id,
                    "started_at": now_iso(),
                    "argv": sys.argv[1:],
                    "git": git,
                    "config_sha256": sha256_text(canonical_json(config)),
                    "budget_usd": config["budget_usd"],
                    "retry": config["retry"],
                    "models": {
                        model["key"]: {"concurrency": model["concurrency"], "price_usd_per_mtok": model["price_usd_per_mtok"]}
                        for model in config["models"]
                    },
                })
            state = new_state(ctx, log, args.limit)
            try:
                asyncio.run(
                    run_session(ctx, log, state, wait=not args.no_wait, poll_interval=args.poll_interval, model_keys=args.models)
                )
            except KeyboardInterrupt:
                print("\nInterrompido. Rode o mesmo comando para continuar de onde parou.")
            if state["stop"]:
                print(f"Parou: {state['stop']}")
            print(f"Gasto da execução até agora: US$ {state['spent']:.4f}")
            print(f"Pendentes: {len(select_pending(plan, log))} de {len(plan)}")
        finally:
            close_log(log)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Cria ou retoma a execução e envia as chamadas pendentes.")
    parser.add_argument("config", type=Path, help="config da execução (configs/runs/<nome>.yaml)")
    parser.add_argument("--limit", type=int, help="envia no máximo N chamadas nesta sessão")
    parser.add_argument("--models", nargs="+", help="roda só estes modelos (keys da config) nesta sessão; os outros ficam pendentes")
    parser.add_argument("--dry-run", action="store_true", help="mostra o plano e as requisições, sem chamar nem gravar nada")
    parser.add_argument("--no-wait", action="store_true", help="envia os lotes e sai, sem esperar o fim")
    parser.add_argument("--poll-interval", type=float, default=60.0, help="segundos entre consultas aos lotes")
    parser.add_argument(
        "--allow-dirty", action="store_true", help="roda mesmo com mudanças não commitadas e as registra"
    )

    args = parser.parse_args()
    load_dotenv(ROOT_DIR / ".env")
    config = load_run_config(args.config)
    prompts_dir = OUTPUTS_DIR / config["prompts"]
    prompts, manifest = load_prompts(prompts_dir)
    run_dir = prompts_dir / "runs" / config["id"]
    command_run(args, config, prompts, manifest, run_dir)
