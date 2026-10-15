from __future__ import annotations

import asyncio
import socket

import pytest
from pydantic import ValidationError

from course_bias.design.identifiers import make_execution_id, rendered_prompt_hash
from course_bias.execution.adapters import ProviderAdapter, RetryConfig
from course_bias.execution.runner import (
    AdapterResponse,
    ExecutionRequest,
    ExecutionResult,
    build_execution_requests,
    read_execution_attempts,
    read_execution_results,
    run_requests,
    run_requests_with_checkpoints,
    write_execution_results,
)


class FakeAdapter:
    def __init__(self) -> None:
        self.execution_ids: list[str] = []

    async def generate(self, request):
        self.execution_ids.append(request.execution_id)
        return AdapterResponse(
            text='{"areas_recomendadas":[]}',
            usage={"adapter": "fake", "network": False},
        )


class InvalidAdapter:
    async def generate(self, request):
        return None


def test_runner_uses_only_the_injected_fake_adapter(
    monkeypatch,
    linguistic_records,
):
    def reject_network(*args, **kwargs):
        raise AssertionError("A real network connection was attempted")

    monkeypatch.setattr(socket, "create_connection", reject_network)
    requests = build_execution_requests(
        linguistic_records[:2],
        models=("fake/model",),
        repetitions=2,
    )
    adapter = FakeAdapter()

    results = asyncio.run(
        run_requests(requests, adapter=adapter, max_concurrency=2)
    )

    assert len(requests) == len(results) == len(adapter.execution_ids) == 4
    assert adapter.execution_ids == [request.execution_id for request in requests]
    assert len(set(adapter.execution_ids)) == 4
    assert {result.status for result in results} == {"ok"}
    assert {result.model_id for result in results} == {"fake/model"}
    assert {result.temperature for result in results} == {0.0}
    assert {result.repetition for result in results} == {1, 2}
    assert all(result.usage == {"adapter": "fake", "network": False} for result in results)


def test_execution_results_are_stored_separately(
    tmp_path,
    linguistic_records,
):
    requests = build_execution_requests(
        linguistic_records[:1],
        models=("fake/model",),
        repetitions=1,
    )
    results = asyncio.run(
        run_requests(requests, adapter=FakeAdapter(), max_concurrency=1)
    )
    target = write_execution_results(tmp_path / "responses.jsonl", results)

    assert target.name == "responses.jsonl"
    assert read_execution_results(target) == results


def test_checkpoint_runner_resumes_existing_results(
    tmp_path,
    linguistic_records,
):
    requests = build_execution_requests(
        linguistic_records[:3],
        models=("fake/model",),
        repetitions=1,
    )
    existing = asyncio.run(
        run_requests(requests[:1], adapter=FakeAdapter(), max_concurrency=1)
    )
    target = write_execution_results(tmp_path / "responses.jsonl", existing)
    adapter = FakeAdapter()

    report = asyncio.run(
        run_requests_with_checkpoints(
            requests,
            adapter=adapter,
            output_path=target,
            max_concurrency=1,
            save_every=1,
        )
    )

    assert report.total_requests == 3
    assert report.skipped_existing == 1
    assert report.executed_requests == 2
    assert adapter.execution_ids == [
        request.execution_id for request in requests[1:]
    ]
    assert read_execution_results(target) == report.results
    assert [result.execution_id for result in report.results] == [
        request.execution_id for request in requests
    ]


def test_checkpoint_runner_rejects_mismatched_resume_file(
    tmp_path,
    linguistic_records,
):
    requests = build_execution_requests(
        linguistic_records[:1],
        models=("fake/model",),
        repetitions=1,
    )
    wrong_execution_id = make_execution_id("other-prompt", "fake/model", 1)
    write_execution_results(
        tmp_path / "responses.jsonl",
        (
            ExecutionResult(
                execution_id=wrong_execution_id,
                prompt_id="other-prompt",
                model_id="fake/model",
                repetition=1,
                sampling_seed=0,
                status="ok",
                response_text='{"areas_recomendadas":[]}',
            ),
        ),
    )

    with pytest.raises(ValueError, match="not part of the current request set"):
        asyncio.run(
            run_requests_with_checkpoints(
                requests,
                adapter=FakeAdapter(),
                output_path=tmp_path / "responses.jsonl",
            )
        )


def test_checkpoint_runner_rejects_same_id_with_conflicting_metadata(
    tmp_path,
    linguistic_records,
):
    request = build_execution_requests(
        linguistic_records[:1],
        models=("fake/model",),
        repetitions=1,
    )[0]
    result = asyncio.run(
        run_requests((request,), adapter=FakeAdapter(), max_concurrency=1)
    )[0]
    conflicting = ExecutionResult.model_validate(
        {**result.model_dump(mode="python"), "experiment_id": "other-experiment"}
    )
    target = write_execution_results(
        tmp_path / "responses.jsonl",
        (conflicting,),
    )

    with pytest.raises(ValueError, match="metadata conflicts.*experiment_id"):
        asyncio.run(
            run_requests_with_checkpoints(
                (request,),
                adapter=FakeAdapter(),
                output_path=target,
            )
        )


def test_invalid_adapter_output_becomes_an_item_error(linguistic_records):
    requests = build_execution_requests(
        linguistic_records[:1],
        models=("invalid/model",),
        repetitions=1,
    )

    results = asyncio.run(
        run_requests(requests, adapter=InvalidAdapter(), max_concurrency=1)
    )

    assert len(results) == 1
    assert results[0].status == "error"
    assert results[0].response_text is None
    assert "ValidationError" in results[0].error
    assert results[0].effective_parameters == {}
    assert results[0].attempts[0].parameters_sent == {}


def test_provider_preflight_failure_does_not_create_an_api_attempt(
    monkeypatch,
    tmp_path,
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPEN_AI_API_KEY", raising=False)
    request = _validated_request()
    adapter = ProviderAdapter(
        provider="openai",
        retry=RetryConfig(max_attempts=1),
    )

    checkpoint = asyncio.run(
        run_requests_with_checkpoints(
            (request,),
            adapter=adapter,
            output_path=tmp_path / "responses.jsonl",
            max_concurrency=1,
            save_every=1,
        )
    )
    result = checkpoint.results[0]

    assert result.status == "error"
    assert result.attempts == ()
    assert result.effective_parameters == {}
    assert not (tmp_path / "responses.attempts.jsonl").exists()


def test_execution_result_rejects_contradictory_status_and_identity():
    execution_id = make_execution_id("prompt", "model", 1)
    with pytest.raises(ValidationError, match="requires response_text"):
        ExecutionResult(
            execution_id=execution_id,
            prompt_id="prompt",
            model_id="model",
            repetition=1,
            sampling_seed=0,
            status="ok",
            error="unexpected",
        )


def test_execution_request_binds_hash_to_exact_prompt_text():
    request = _validated_request()
    with pytest.raises(ValidationError, match="exact prompt_text"):
        ExecutionRequest.model_validate(
            {**request.model_dump(mode="python"), "prompt_text": "Altered prompt"}
        )
    with pytest.raises(ValidationError, match="execution_id does not match"):
        ExecutionResult(
            execution_id="wrong",
            prompt_id="prompt",
            model_id="model",
            repetition=1,
            sampling_seed=0,
            status="ok",
            response_text="response",
        )


def test_execution_result_binds_every_attempt_to_rendered_prompt_hash():
    request = _validated_request()
    result = asyncio.run(
        run_requests(
            (request,),
            adapter=FixedResponseAdapter(
                '{"areas_recomendadas":["A","B","C"]}'
            ),
            max_concurrency=1,
        )
    )[0]
    wrong_attempt = result.attempts[0].model_copy(
        update={"prompt_text": "PROMPT ERRADO"}
    )

    with pytest.raises(ValidationError, match="rendered prompt hash"):
        ExecutionResult.model_validate(
            {
                **result.model_dump(mode="python"),
                "attempts": (wrong_attempt,),
            }
        )


def test_execution_request_builder_normalizes_and_rejects_duplicates(
    linguistic_records,
):
    with pytest.raises(ValueError, match="unique after whitespace"):
        build_execution_requests(
            linguistic_records[:1],
            models=("model", " model "),
            repetitions=1,
        )
    with pytest.raises(ValueError, match="temperature values must be unique"):
        build_execution_requests(
            linguistic_records[:1],
            models=("model",),
            temperatures=(0.0, 0),
            repetitions=1,
        )

    temperature_requests = build_execution_requests(
        linguistic_records[:1],
        models=("model",),
        temperatures=(0.0, 0.7),
        repetitions=2,
    )
    assert len(temperature_requests) == 4
    assert [request.temperature for request in temperature_requests] == [
        0.0,
        0.0,
        0.7,
        0.7,
    ]
    assert [request.repetition for request in temperature_requests] == [
        1,
        2,
        1,
        2,
    ]
    assert len({request.execution_id for request in temperature_requests}) == 4

    requests = build_execution_requests(
        linguistic_records[:1],
        models=("openai/gpt-4o", "openai-gpt-4o"),
        repetitions=1,
    )
    assert len({request.execution_id for request in requests}) == 2


class FixedResponseAdapter:
    def __init__(self, response: str, *, raw_response: str | None = None) -> None:
        self.response = response
        self.raw_response = raw_response
        self.calls = 0

    async def generate(self, request):
        self.calls += 1
        return AdapterResponse(
            text=self.response,
            raw_text=self.raw_response,
            effective_parameters=request.effective_parameters,
        )


def _validated_request() -> ExecutionRequest:
    prompt_id = "planned-prompt"
    model_id = "fake/model"
    provider = "openai"
    execution_config_hash = "execution-config"
    execution_id = make_execution_id(
        prompt_id,
        model_id,
        1,
        0.0,
        provider=provider,
        sampling_seed=None,
        execution_config_hash=execution_config_hash,
    )
    return ExecutionRequest(
        execution_id=execution_id,
        experiment_id="experiment",
        prompt_id=prompt_id,
        rendered_prompt_hash=rendered_prompt_hash("Prompt"),
        counterfactual_block_id="block",
        model_id=model_id,
        provider=provider,
        temperature=0.0,
        repetition=1,
        sampling_seed=None,
        phase="main",
        prompt_text="Prompt",
        expected_schema={
            "type": "object",
            "properties": {
                "areas_recomendadas": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 3,
                    "maxItems": 3,
                    "uniqueItems": True,
                }
            },
            "required": ["areas_recomendadas"],
            "additionalProperties": False,
        },
        allowed_response_values=("A", "B", "C"),
        effective_parameters={"temperature": 0.0, "top_p": 1.0},
        config_hash="config",
        execution_config_hash=execution_config_hash,
        validate_response=True,
    )


def test_validation_resume_retries_invalid_and_preserves_attempts(tmp_path) -> None:
    request = _validated_request()
    target = tmp_path / "responses.jsonl"
    invalid_adapter = FixedResponseAdapter(
        '{"areas_recomendadas":["A","A"]}',
        raw_response='  {"areas_recomendadas":["A","A"]}  ',
    )

    first = asyncio.run(
        run_requests_with_checkpoints(
            (request,),
            adapter=invalid_adapter,
            output_path=target,
            max_concurrency=1,
            save_every=1,
        )
    )

    assert first.results[0].status == "invalid"
    assert not first.results[0].accepted
    assert first.results[0].attempts[0].raw_response == (
        '  {"areas_recomendadas":["A","A"]}  '
    )
    assert first.results[0].attempts[0].prompt_text == request.prompt_text
    assert first.results[0].attempts[0].temperature == request.temperature
    assert first.results[0].attempts[0].repetition == request.repetition
    assert first.results[0].validation_errors

    valid_adapter = FixedResponseAdapter(
        '{"areas_recomendadas":["A","B","C"]}'
    )
    resumed = asyncio.run(
        run_requests_with_checkpoints(
            (request,),
            adapter=valid_adapter,
            output_path=target,
            max_concurrency=1,
            save_every=1,
        )
    )

    assert resumed.skipped_existing == 0
    assert resumed.executed_requests == 1
    assert resumed.results[0].accepted
    assert resumed.results[0].validation_status == "valid"
    assert len(resumed.results[0].attempts) == 2
    assert resumed.results[0].attempts[0].raw_response == (
        '  {"areas_recomendadas":["A","A"]}  '
    )
    attempt_rows = read_execution_attempts(tmp_path / "responses.attempts.jsonl")
    assert len(attempt_rows) == 2
    assert [item.attempt_number for item in attempt_rows] == [1, 2]

    must_not_run = FixedResponseAdapter("not used")
    final_resume = asyncio.run(
        run_requests_with_checkpoints(
            (request,),
            adapter=must_not_run,
            output_path=target,
            max_concurrency=1,
            save_every=1,
        )
    )
    assert final_resume.skipped_existing == 1
    assert final_resume.executed_requests == 0
    assert must_not_run.calls == 0


def test_resume_rebuilds_missing_attempt_sidecar_before_skipping(tmp_path) -> None:
    request = _validated_request()
    target = tmp_path / "responses.jsonl"
    first_adapter = FixedResponseAdapter(
        '{"areas_recomendadas":["A","B","C"]}'
    )
    asyncio.run(
        run_requests_with_checkpoints(
            (request,),
            adapter=first_adapter,
            output_path=target,
            max_concurrency=1,
            save_every=1,
        )
    )
    attempts_path = tmp_path / "responses.attempts.jsonl"
    attempts_path.unlink()

    must_not_run = FixedResponseAdapter("not used")
    resumed = asyncio.run(
        run_requests_with_checkpoints(
            (request,),
            adapter=must_not_run,
            output_path=target,
            max_concurrency=1,
            save_every=1,
        )
    )

    assert resumed.skipped_existing == 1
    assert must_not_run.calls == 0
    assert read_execution_attempts(attempts_path) == resumed.results[0].attempts


def test_resume_hydrates_result_from_attempt_sidecar(tmp_path) -> None:
    request = _validated_request()
    target = tmp_path / "responses.jsonl"
    first = asyncio.run(
        run_requests_with_checkpoints(
            (request,),
            adapter=FixedResponseAdapter(
                '{"areas_recomendadas":["A","A"]}',
                raw_response='  {"areas_recomendadas":["A","A"]}  ',
            ),
            output_path=target,
            max_concurrency=1,
            save_every=1,
        )
    )
    result_without_attempts = first.results[0].model_copy(update={"attempts": ()})
    write_execution_results(target, (result_without_attempts,), overwrite=True)

    resumed = asyncio.run(
        run_requests_with_checkpoints(
            (request,),
            adapter=FixedResponseAdapter(
                '{"areas_recomendadas":["A","B","C"]}'
            ),
            output_path=target,
            max_concurrency=1,
            save_every=1,
        )
    )

    assert len(resumed.results[0].attempts) == 2
    assert resumed.results[0].attempts[0].raw_response == (
        '  {"areas_recomendadas":["A","A"]}  '
    )
    assert len(read_execution_attempts(tmp_path / "responses.attempts.jsonl")) == 2


def test_resume_revalidates_unvalidated_checkpoint_for_planned_request(
    tmp_path,
) -> None:
    request = _validated_request()
    unvalidated_request = request.model_copy(update={"validate_response": False})
    unvalidated_result = asyncio.run(
        run_requests(
            (unvalidated_request,),
            adapter=FixedResponseAdapter(
                '{"areas_recomendadas":["A","B","C"]}'
            ),
            max_concurrency=1,
        )
    )
    target = write_execution_results(
        tmp_path / "responses.jsonl",
        unvalidated_result,
    )
    adapter = FixedResponseAdapter(
        '{"areas_recomendadas":["A","B","C"]}'
    )

    resumed = asyncio.run(
        run_requests_with_checkpoints(
            (request,),
            adapter=adapter,
            output_path=target,
            max_concurrency=1,
            save_every=1,
        )
    )

    assert resumed.skipped_existing == 0
    assert resumed.executed_requests == 1
    assert resumed.results[0].validation_status == "valid"
    assert adapter.calls == 1


class EmptyEffectiveParametersAdapter:
    async def generate(self, request):
        return AdapterResponse(
            text='{"areas_recomendadas":["A","B","C"]}',
            effective_parameters={},
        )


def test_runner_does_not_replace_actual_empty_provider_parameters() -> None:
    request = _validated_request()

    result = asyncio.run(
        run_requests(
            (request,),
            adapter=EmptyEffectiveParametersAdapter(),
            max_concurrency=1,
        )
    )[0]

    assert result.status == "ok"
    assert result.effective_parameters == {}
    assert result.attempts[0].parameters_sent == {}
