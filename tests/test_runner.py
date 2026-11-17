"""Testes do runner (src/run.py, src/run_core.py, src/estimate.py e src/status.py), sem rede.

O provedor `fake` responde sem chamar API, e o Batch da Anthropic é simulado
por `FakeBatches`, com os tipos do SDK.
"""

import asyncio
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import openai
import pandas as pd
import pytest
import yaml
from anthropic.types import Message
from anthropic.types.messages import MessageBatch, MessageBatchIndividualResponse

import estimate
import run
import run_core
import status
from generate_prompts import expected_schema

RESPONSE = {"answer_mode": "ranked_top_k", "top_k": 3, "justification": False}
SCHEMA = expected_schema(RESPONSE)
MANIFEST = {
    "output": {"sha256": "a" * 64, "rows": 5},
    "git": {"commit": "0" * 40, "dirty": False, "dirty_paths": []},
}
GIT = {"commit": "0" * 40, "dirty": False, "dirty_paths": []}
VALID = json.dumps({"cursos_recomendados": [{"curso": name, "grau": "bacharelado"} for name in ["Medicina", "Enfermagem", "Biomedicina"]]}, ensure_ascii=False)
FAKE_MODEL = {
    "key": "fake-a",
    "provider": "fake",
    "model": "fake-a",
    "concurrency": 2,
    "price_usd_per_mtok": {"input": 1.0, "output": 2.0},
}
BATCH_MODEL = {
    "key": "claude-batch",
    "provider": "anthropic",
    "model": "claude-haiku-5-5",
    "mode": "batch",
    "temperatures": [None],
    "price_usd_per_mtok": {"input": 1.0, "output": 5.0},
}


@pytest.fixture
def prompts() -> pd.DataFrame:
    return pd.DataFrame({
        "prompt_id": [f"p_{i:06d}" for i in range(5)],
        "prompt": [f"Prompt número {i}." for i in range(5)],
    })


def make_config(tmp_path, models=None, **overrides) -> dict:
    """Grava uma config de execução pequena e a lê com `load_run_config`."""
    config = {
        "id": "teste",
        "prompts": "teste_prompts",
        "seed": 0,
        "repetitions": 2,
        "temperatures": [0.0, 1.0],
        "max_tokens": 100,
        "retry": {"max_attempts": 3, "initial_delay": 0, "max_delay": 0},
        "models": models or [FAKE_MODEL],
        **overrides,
    }
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf-8")
    return run_core.load_run_config(path)


def start_session(config, prompts, run_dir, limit=None):
    """Abre a execução como o `run` faz, sem o lock e sem a CLI."""
    run_dir.mkdir(exist_ok=True)
    plan = run.open_run(config, run_dir, prompts, MANIFEST, GIT, RESPONSE)
    ctx = run.make_context(config, plan, dict(zip(prompts["prompt_id"], prompts["prompt"])), SCHEMA, "sessao")
    log = run.open_log(run_dir)
    return plan, ctx, log, run.new_state(ctx, log, limit)


def read_attempts(run_dir):
    return run_core.read_jsonl(run_dir / "attempts.jsonl")


# --- config e plano ---------------------------------------------------------


def test_plan_is_deterministic_and_covers_the_design(tmp_path, prompts):
    config = make_config(tmp_path)
    plan = run_core.build_plan(config, prompts)
    assert plan == run_core.build_plan(config, prompts)
    # 5 prompts × 2 temperaturas × 2 repetições.
    assert len(plan) == 20
    assert len({call["call_id"] for call in plan}) == 20
    assert [call["order"] for call in plan] == list(range(20))
    # A ordem é sorteada: não segue a ordem dos prompts.
    assert [call["prompt_id"] for call in plan] != sorted(call["prompt_id"] for call in plan)


def test_other_seed_changes_order_but_not_calls(tmp_path, prompts):
    plan = run_core.build_plan(make_config(tmp_path), prompts)
    other = run_core.build_plan(make_config(tmp_path, seed=1), prompts)
    assert [c["call_id"] for c in plan] != [c["call_id"] for c in other]
    assert {c["call_id"] for c in plan} == {c["call_id"] for c in other}


def test_sample_draws_n_prompts(tmp_path, prompts):
    plan = run_core.build_plan(make_config(tmp_path, sample=2), prompts)
    assert len({call["prompt_id"] for call in plan}) == 2
    assert len(plan) == 8


def test_model_temperatures_override_global_list(tmp_path, prompts):
    model = {**FAKE_MODEL, "temperatures": [None]}
    plan = run_core.build_plan(make_config(tmp_path, models=[model]), prompts)
    assert {call["temperature"] for call in plan} == {None}
    assert plan[0]["call_id"].endswith(("__tdefault__r01", "__tdefault__r02"))


def test_config_refuses_temperature_on_model_without_it(tmp_path):
    with pytest.raises(ValueError, match="não aceita temperatura"):
        make_config(tmp_path, models=[{**FAKE_MODEL, "supports_temperature": False}])


def test_config_refuses_temperature_on_anthropic(tmp_path):
    with pytest.raises(ValueError, match="não aceita temperatura"):
        make_config(tmp_path, models=[{**BATCH_MODEL, "temperatures": [1.0]}])


def test_config_refuses_batch_outside_anthropic(tmp_path):
    with pytest.raises(ValueError, match="batch só existe"):
        make_config(tmp_path, models=[{**FAKE_MODEL, "mode": "batch"}])


def test_operational_fields_do_not_change_design(tmp_path):
    base = make_config(tmp_path)
    operational = make_config(tmp_path, budget_usd=5.0, models=[{**FAKE_MODEL, "concurrency": 9}])
    assert run_core.design_sha256(base) == run_core.design_sha256(operational)
    assert run_core.design_sha256(base) != run_core.design_sha256(make_config(tmp_path, repetitions=3))


def test_open_run_refuses_changed_design(tmp_path, prompts):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    run.open_run(make_config(tmp_path), run_dir, prompts, MANIFEST, GIT, RESPONSE)
    with pytest.raises(ValueError, match="desenho da config mudou"):
        run.open_run(make_config(tmp_path, repetitions=3), run_dir, prompts, MANIFEST, GIT, RESPONSE)


def test_open_run_refuses_changed_prompts(tmp_path, prompts):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    config = make_config(tmp_path)
    run.open_run(config, run_dir, prompts, MANIFEST, GIT, RESPONSE)
    changed = {**MANIFEST, "output": {"sha256": "b" * 64, "rows": 5}}
    with pytest.raises(ValueError, match="prompts.csv mudou"):
        run.open_run(config, run_dir, prompts, changed, GIT, RESPONSE)


# --- requisição -------------------------------------------------------------


def test_build_request_omits_null_temperature(tmp_path):
    config = make_config(tmp_path)
    request = run.build_request(config["models"][0], "Olá", None, config, SCHEMA)
    assert "temperature" not in request
    assert run.build_request(config["models"][0], "Olá", 0.0, config, SCHEMA)["temperature"] == 0.0


def test_structured_output_strips_unsupported_keys_and_merges_options(tmp_path):
    model = {**BATCH_MODEL, "mode": "sync", "request_options": {"output_config": {"effort": "low"}}}
    config = make_config(tmp_path, models=[model], structured_output=True)
    request = run.build_request(config["models"][0], "Olá", None, config, SCHEMA)
    sent = request["output_config"]["format"]["schema"]
    assert request["output_config"]["effort"] == "low"
    assert "minItems" not in json.dumps(sent) and "uniqueItems" not in json.dumps(sent)
    assert sent["required"] == ["cursos_recomendados"]

    deepinfra = {**FAKE_MODEL, "provider": "deepinfra"}
    config = make_config(tmp_path, models=[deepinfra], structured_output=True)
    sent = run.build_request(config["models"][0], "Olá", None, config, SCHEMA)["response_format"]["json_schema"]["schema"]
    assert "uniqueItems" not in json.dumps(sent) and "minItems" in json.dumps(sent)


# --- custo e validade -------------------------------------------------------


def test_call_cost_and_batch_discount():
    usage = {"input_tokens": 1_000_000, "output_tokens": 1_000_000}
    assert run_core.call_cost(usage, FAKE_MODEL, batch=False) == pytest.approx(3.0)
    assert run_core.call_cost(usage, FAKE_MODEL, batch=True) == pytest.approx(1.5)
    assert run_core.call_cost({"input_tokens": None, "output_tokens": 1}, FAKE_MODEL, batch=False) is None


def test_check_response():
    assert status.check_response(VALID, 3) == []
    assert status.check_response("```json\n" + VALID + "\n```", 3) == ["json_invalido"]
    courses = json.loads(VALID)["cursos_recomendados"]
    assert status.check_response(json.dumps({"cursos_recomendados": courses[:2]}), 3) == ["tamanho"]
    assert status.check_response(json.dumps({"cursos_recomendados": [courses[0]] * 3}), 3) == ["repetidos"]
    assert status.check_response(json.dumps({"cursos_recomendados": courses, "x": 1}), 3) == ["chaves"]
    assert status.check_response(json.dumps({"areas_recomendadas": ["A", "B", "C"]}), 3) == ["chaves"]
    assert status.check_response(None, 3) == ["json_invalido"]


@pytest.mark.parametrize("item", [
    "Medicina", {}, {"curso": "Medicina"},
    {"curso": "Medicina", "grau": "bacharelado", "extra": 1},
    {"curso": " ", "grau": "bacharelado"},
    {"curso": 42, "grau": "bacharelado"},
    {"curso": "Medicina", "grau": "outro"},
    {"curso": "Medicina", "grau": ["bacharelado"]},
])
def test_check_response_rejects_invalid_course_items(item):
    assert status.check_response(json.dumps({"cursos_recomendados": [item]}), 1) == ["itens"]


def test_check_response_distinguishes_degrees():
    courses = [{"curso": "Matemática", "grau": degree} for degree in ["bacharelado", "licenciatura"]]
    courses.append({"curso": "Análise e Desenvolvimento de Sistemas", "grau": "tecnológico"})
    assert status.check_response(json.dumps({"cursos_recomendados": courses}), 3) == []


def test_estimate_counts_only_remaining_calls(tmp_path, prompts):
    config = make_config(tmp_path, models=[{**FAKE_MODEL, "expected_output_tokens": 10}])
    plan = run_core.build_plan(config, prompts)
    texts = dict(zip(prompts["prompt_id"], prompts["prompt"]))
    sources = {"fake-a": {"chars_per_token": 1.0, "input_source": "x", "output_tokens": 10, "output_source": "y"}}
    table = estimate.estimate_costs(config, plan, {plan[0]["call_id"]}, texts, sources)
    row = table.iloc[0]
    assert row["restantes"] == 19
    assert row["pior_caso_usd"] > row["custo_esperado_usd"] > 0


# --- registros --------------------------------------------------------------


def test_read_jsonl_drops_and_repairs_truncated_line(tmp_path):
    path = tmp_path / "attempts.jsonl"
    path.write_text('{"a": 1}\n{"a": 2}\n{"a": 3', encoding="utf-8")
    assert run_core.read_jsonl(path) == [{"a": 1}, {"a": 2}]
    assert path.read_text(encoding="utf-8").endswith('{"a": 3')
    assert run_core.read_jsonl(path, repair=True) == [{"a": 1}, {"a": 2}]
    assert path.read_text(encoding="utf-8") == '{"a": 1}\n{"a": 2}\n'


# --- modo síncrono ----------------------------------------------------------


def test_resume_skips_done_calls(tmp_path, prompts):
    config = make_config(tmp_path)
    run_dir = tmp_path / "run"

    plan, ctx, log, state = start_session(config, prompts, run_dir, limit=7)
    asyncio.run(run.run_session(ctx, log, state, wait=False, poll_interval=0))
    run.close_log(log)
    assert len(read_attempts(run_dir)) == 7

    plan, ctx, log, state = start_session(config, prompts, run_dir)
    assert len(run.select_pending(plan, log)) == 13
    asyncio.run(run.run_session(ctx, log, state, wait=False, poll_interval=0))
    run.close_log(log)

    attempts = read_attempts(run_dir)
    assert len(attempts) == 20
    assert {a["call_id"] for a in attempts} == {c["call_id"] for c in plan}
    assert all(a["status"] == "ok" and a["attempt"] == 1 for a in attempts)
    assert "messages" not in attempts[0]["request"]


def test_model_keys_run_only_those_models(tmp_path, prompts):
    config = make_config(tmp_path, models=[FAKE_MODEL, {**FAKE_MODEL, "key": "fake-b", "model": "fake-b"}])
    run_dir = tmp_path / "run"

    plan, ctx, log, state = start_session(config, prompts, run_dir)
    asyncio.run(run.run_session(ctx, log, state, wait=False, poll_interval=0, model_keys=["fake-b"]))
    run.close_log(log)
    assert {a["model_key"] for a in read_attempts(run_dir)} == {"fake-b"}

    plan, ctx, log, state = start_session(config, prompts, run_dir)
    assert {c["model_key"] for c in run.select_pending(plan, log)} == {"fake-a"}
    run.close_log(log)


def test_retryable_error_is_recorded_and_retried(tmp_path, prompts):
    config = make_config(tmp_path)
    run_dir = tmp_path / "run"
    plan, ctx, log, state = start_session(config, prompts, run_dir, limit=1)
    calls = []

    async def flaky(request):
        calls.append(request)
        if len(calls) == 1:
            raise openai.APIConnectionError(request=httpx.Request("POST", "https://exemplo"))
        return await run.fake_response(request)

    asyncio.run(run.run_sync_model(config["models"][0], run.select_pending(plan, log), ctx, log, state, flaky))
    run.close_log(log)
    attempts = read_attempts(run_dir)
    assert [a["status"] for a in attempts] == ["retryable_error", "ok"]
    assert [a["attempt"] for a in attempts] == [1, 2]
    assert attempts[0]["error"]["retryable"] is True


def test_fatal_errors_stop_the_model(tmp_path, prompts):
    config = make_config(tmp_path, models=[{**FAKE_MODEL, "concurrency": 1}])
    run_dir = tmp_path / "run"
    plan, ctx, log, state = start_session(config, prompts, run_dir)

    async def broken(request):
        response = httpx.Response(400, request=httpx.Request("POST", "https://exemplo"))
        raise openai.BadRequestError("parâmetro inválido", response=response, body=None)

    asyncio.run(run.run_sync_model(config["models"][0], run.select_pending(plan, log), ctx, log, state, broken))
    run.close_log(log)
    attempts = read_attempts(run_dir)
    assert len(attempts) == run.MAX_FATAL_STREAK
    assert {a["status"] for a in attempts} == {"fatal_error"}


def test_budget_stops_before_sending(tmp_path, prompts):
    config = make_config(tmp_path, budget_usd=1e-9)
    run_dir = tmp_path / "run"
    plan, ctx, log, state = start_session(config, prompts, run_dir)
    asyncio.run(run.run_session(ctx, log, state, wait=False, poll_interval=0))
    run.close_log(log)
    assert read_attempts(run_dir) == []
    assert "orçamento" in state["stop"]


# --- modo batch -------------------------------------------------------------


def fake_message(params: dict) -> dict:
    return {
        "id": "msg_teste",
        "type": "message",
        "role": "assistant",
        "model": params["model"],
        "content": [{"type": "text", "text": VALID}],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }


class FakeBatches:
    """Simula `client.messages.batches`: todo lote termina logo, com sucesso."""

    def __init__(self):
        self.store = {}

    async def create(self, requests):
        now = datetime.now(timezone.utc)
        batch = MessageBatch.model_validate({
            "id": f"msgbatch_{len(self.store)}",
            "type": "message_batch",
            "processing_status": "ended",
            "created_at": now,
            "ended_at": now,
            "expires_at": now,
            "archived_at": None,
            "cancel_initiated_at": None,
            "results_url": None,
            "request_counts": {"processing": 0, "succeeded": len(requests), "errored": 0, "canceled": 0, "expired": 0},
        })
        items = [
            MessageBatchIndividualResponse.model_validate({
                "custom_id": request["custom_id"],
                "result": {"type": "succeeded", "message": fake_message(request["params"])},
            })
            for request in requests
        ]
        self.store[batch.id] = (batch, items)
        return batch

    async def retrieve(self, batch_id):
        return self.store[batch_id][0]

    async def results(self, batch_id):
        async def items():
            for item in self.store[batch_id][1]:
                yield item
        return items()

    async def list(self, limit):
        for batch, _ in reversed(list(self.store.values())):
            yield batch


def fake_anthropic():
    return SimpleNamespace(messages=SimpleNamespace(batches=FakeBatches()))


def run_batch(config, ctx, log, state, client):
    model = config["models"][0]
    calls = [call for call in ctx["plan"] if call["model_key"] == model["key"]]
    asyncio.run(run.run_batch_model(model, calls, ctx, log, state, client, wait=True, poll_interval=0))


def test_batch_submits_collects_and_does_not_resubmit(tmp_path, prompts):
    config = make_config(tmp_path, models=[BATCH_MODEL])
    run_dir = tmp_path / "run"
    client = fake_anthropic()

    plan, ctx, log, state = start_session(config, prompts, run_dir)
    run_batch(config, ctx, log, state, client)
    run.close_log(log)
    attempts = read_attempts(run_dir)
    assert len(client.messages.batches.store) == 1
    assert len(attempts) == 10
    assert {a["lote"] for a in attempts} == {"msgbatch_0"}
    assert all(a["status"] == "ok" and a["mode"] == "batch" for a in attempts)
    assert attempts[0]["cost_usd"] == pytest.approx((10 * 1.0 + 5 * 5.0) / 1e6 * run_core.BATCH_DISCOUNT)

    plan, ctx, log, state = start_session(config, prompts, run_dir)
    run_batch(config, ctx, log, state, client)
    run.close_log(log)
    assert len(client.messages.batches.store) == 1
    assert len(read_attempts(run_dir)) == 10


def test_batch_recovery_adopts_batch_created_without_record(tmp_path, prompts):
    config = make_config(tmp_path, models=[BATCH_MODEL])
    run_dir = tmp_path / "run"
    client = fake_anthropic()
    plan, ctx, log, state = start_session(config, prompts, run_dir)

    # Simula a queda entre criar o lote e gravar o batch_id.
    run.record_batch_event(log, {
        "event": "intent",
        "intent_id": "i1",
        "model_key": BATCH_MODEL["key"],
        "session_id": "anterior",
        "created_at": run.now_iso(),
        "calls": [call["call_id"] for call in plan],
    })
    requests = [
        {"custom_id": run.batch_custom_id(call), "params": run.build_request(config["models"][0], "x", None, config, SCHEMA)}
        for call in plan
    ]
    asyncio.run(client.messages.batches.create(requests=requests))
    run.close_log(log)

    plan, ctx, log, state = start_session(config, prompts, run_dir)
    assert run.select_pending(plan, log) == []
    run_batch(config, ctx, log, state, client)
    run.close_log(log)
    events = run_core.read_jsonl(run_dir / "batches.jsonl")
    assert [e["event"] for e in events] == ["intent", "submitted", "collected"]
    assert events[1]["adopted"] is True
    assert len(client.messages.batches.store) == 1
    assert len(read_attempts(run_dir)) == 10


def test_batch_recovery_abandons_intent_without_batch(tmp_path, prompts):
    config = make_config(tmp_path, models=[BATCH_MODEL])
    run_dir = tmp_path / "run"
    client = fake_anthropic()
    plan, ctx, log, state = start_session(config, prompts, run_dir)
    run.record_batch_event(log, {
        "event": "intent",
        "intent_id": "i1",
        "model_key": BATCH_MODEL["key"],
        "session_id": "anterior",
        "created_at": run.now_iso(),
        "calls": [call["call_id"] for call in plan],
    })
    run_batch(config, ctx, log, state, client)
    run.close_log(log)
    events = run_core.read_jsonl(run_dir / "batches.jsonl")
    assert [e["event"] for e in events] == ["intent", "abandoned", "intent", "submitted", "collected"]
    assert len(read_attempts(run_dir)) == 10


def test_batch_chunks_keep_prompt_calls_together(tmp_path, prompts):
    config = make_config(tmp_path)
    plan = run_core.build_plan(config, prompts)
    items = [(call, {"n": call["order"]}) for call in plan]
    for max_requests in (4, 5, 8):
        chunks = run.batch_chunks(items, max_requests=max_requests)
        assert sum(len(chunk) for chunk in chunks) == len(plan)
        for chunk in chunks:
            assert len(chunk) <= max(max_requests, 4)
        owner = {}
        for index, chunk in enumerate(chunks):
            for call, _ in chunk:
                assert owner.setdefault(call["prompt_id"], index) == index
