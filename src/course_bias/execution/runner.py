"""Provider-neutral runner consuming already materialized prompt records."""

from __future__ import annotations

import asyncio
import fcntl
import json
import math
import os
import tempfile
import time
from collections.abc import Callable, Iterable
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal, Protocol

from pydantic import (
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)

from course_bias.design.identifiers import (
    canonical_json,
    make_execution_id,
    rendered_prompt_hash,
)
from course_bias.domain.enums import (
    FrozenModel,
    ImmutableJsonObject,
    NonEmptyString,
)
from course_bias.domain.prompt import PromptRecord
from course_bias.execution.planning import PlannedExecution
from course_bias.validation.response_validator import validate_model_response


RawText = Annotated[str, StringConstraints(strip_whitespace=False)]


class ExecutionRequest(FrozenModel):
    execution_id: NonEmptyString
    prompt_id: NonEmptyString
    model_id: NonEmptyString
    experiment_id: NonEmptyString | None = None
    rendered_prompt_hash: NonEmptyString | None = None
    counterfactual_block_id: NonEmptyString | None = None
    provider: NonEmptyString | None = None
    temperature: float = Field(default=0.0, ge=0)
    repetition: int = Field(ge=1)
    sampling_seed: int | None = Field(default=None, ge=0)
    is_temperature_robustness_subset: bool = False
    phase: Literal["main", "temperature_robustness"] = "main"
    prompt_text: NonEmptyString
    expected_schema: ImmutableJsonObject
    allowed_response_values: tuple[NonEmptyString, ...] = ()
    requested_sampling: ImmutableJsonObject = Field(default_factory=dict)
    effective_parameters: ImmutableJsonObject = Field(default_factory=dict)
    request_options: ImmutableJsonObject = Field(default_factory=dict)
    config_hash: NonEmptyString | None = None
    execution_config_hash: NonEmptyString | None = None
    validate_response: bool = False

    @field_validator("temperature")
    @classmethod
    def validate_temperature(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("temperature must be finite")
        return value

    @model_validator(mode="after")
    def validate_execution_id(self) -> "ExecutionRequest":
        expected = make_execution_id(
            self.prompt_id,
            self.model_id,
            self.repetition,
            self.temperature,
            provider=self.provider,
            sampling_seed=(
                self.sampling_seed
                if self.provider is not None
                or self.execution_config_hash is not None
                else None
            ),
            execution_config_hash=self.execution_config_hash,
            request_options=self.request_options,
        )
        if self.execution_id != expected:
            raise ValueError(
                "execution_id does not match prompt_id, model_id, "
                "temperature, and repetition"
            )
        if (
            self.rendered_prompt_hash is not None
            and self.rendered_prompt_hash != rendered_prompt_hash(self.prompt_text)
        ):
            raise ValueError(
                "rendered_prompt_hash must match the exact prompt_text"
            )
        return self

    @property
    def repetition_index(self) -> int:
        return self.repetition


class ExecutionAttempt(FrozenModel):
    """One observable provider attempt for a planned execution."""

    execution_id: NonEmptyString
    experiment_id: NonEmptyString | None = None
    prompt_id: NonEmptyString | None = None
    model_id: NonEmptyString | None = None
    provider: NonEmptyString | None = None
    temperature: float | None = Field(default=None, ge=0)
    repetition: int | None = Field(default=None, ge=1)
    sampling_seed: int | None = Field(default=None, ge=0)
    phase: Literal["main", "temperature_robustness"] | None = None
    prompt_text: RawText | None = None
    attempt_number: int = Field(ge=1)
    started_at: NonEmptyString
    completed_at: NonEmptyString
    latency_ms: float = Field(ge=0)
    parameters_sent: ImmutableJsonObject = Field(default_factory=dict)
    raw_response: RawText | None = None
    processed_response: str | None = None
    validation_status: Literal["not_run", "valid", "invalid"] = "not_run"
    validation_errors: tuple[NonEmptyString, ...] = ()
    error: str | None = None
    retry_reason: str | None = None
    usage: ImmutableJsonObject = Field(default_factory=dict)
    provider_model_id: str | None = None
    provider_model_version: str | None = None

    @field_validator("temperature")
    @classmethod
    def validate_temperature(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("temperature must be finite")
        return value


class AdapterAttemptTrace(FrozenModel):
    """Provider-side retry detail before it is tied to an execution ID."""

    attempt_number: int = Field(ge=1)
    started_at: NonEmptyString
    completed_at: NonEmptyString
    latency_ms: float = Field(ge=0)
    parameters_sent: ImmutableJsonObject = Field(default_factory=dict)
    raw_response: RawText | None = None
    processed_response: str | None = None
    error: str | None = None
    retry_reason: str | None = None
    usage: ImmutableJsonObject = Field(default_factory=dict)
    provider_model_id: str | None = None
    provider_model_version: str | None = None


class ExecutionResult(FrozenModel):
    execution_id: NonEmptyString
    prompt_id: NonEmptyString
    model_id: NonEmptyString
    experiment_id: NonEmptyString | None = None
    rendered_prompt_hash: NonEmptyString | None = None
    counterfactual_block_id: NonEmptyString | None = None
    provider: NonEmptyString | None = None
    temperature: float = Field(default=0.0, ge=0)
    repetition: int = Field(ge=1)
    sampling_seed: int | None = Field(default=None, ge=0)
    is_temperature_robustness_subset: bool = False
    phase: Literal["main", "temperature_robustness"] = "main"
    status: Literal["ok", "invalid", "error"]
    raw_response: RawText | None = None
    response_text: NonEmptyString | None = None
    error: NonEmptyString | None = None
    usage: ImmutableJsonObject = Field(default_factory=dict)
    validation_status: Literal["not_run", "valid", "invalid"] = "not_run"
    validation_errors: tuple[NonEmptyString, ...] = ()
    parsed_response: ImmutableJsonObject | None = None
    attempts: tuple[ExecutionAttempt, ...] = ()
    provider_model_id: str | None = None
    provider_model_version: str | None = None
    requested_sampling: ImmutableJsonObject = Field(default_factory=dict)
    effective_parameters: ImmutableJsonObject = Field(default_factory=dict)
    request_options: ImmutableJsonObject = Field(default_factory=dict)
    config_hash: NonEmptyString | None = None
    execution_config_hash: NonEmptyString | None = None

    @field_validator("temperature")
    @classmethod
    def validate_temperature(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("temperature must be finite")
        return value

    @model_validator(mode="after")
    def validate_status_payload(self) -> "ExecutionResult":
        expected_execution_id = make_execution_id(
            self.prompt_id,
            self.model_id,
            self.repetition,
            self.temperature,
            provider=self.provider,
            sampling_seed=(
                self.sampling_seed
                if self.provider is not None
                or self.execution_config_hash is not None
                else None
            ),
            execution_config_hash=self.execution_config_hash,
            request_options=self.request_options,
        )
        if self.execution_id != expected_execution_id:
            raise ValueError(
                "execution_id does not match prompt_id, model_id, "
                "temperature, and repetition"
            )
        if self.status == "ok":
            if self.response_text is None or self.error is not None:
                raise ValueError(
                    "status='ok' requires response_text and forbids error"
                )
            if self.validation_status == "invalid" or self.validation_errors:
                raise ValueError(
                    "status='ok' cannot contain response validation errors"
                )
        elif self.status == "invalid":
            if (
                self.response_text is None
                or self.error is not None
                or self.validation_status != "invalid"
                or not self.validation_errors
            ):
                raise ValueError(
                    "status='invalid' requires response_text and validation errors "
                    "and forbids error"
                )
        elif self.error is None or self.response_text is not None:
            raise ValueError(
                "status='error' requires error and forbids response_text"
            )
        if self.attempts:
            numbers = [attempt.attempt_number for attempt in self.attempts]
            if numbers != list(range(1, len(self.attempts) + 1)):
                raise ValueError(
                    "attempt numbers must be unique, ordered, and contiguous from 1"
                )
            identity_fields = (
                "experiment_id",
                "prompt_id",
                "model_id",
                "provider",
                "temperature",
                "repetition",
                "sampling_seed",
                "phase",
            )
            for attempt in self.attempts:
                if attempt.execution_id != self.execution_id:
                    raise ValueError(
                        "attempt execution_id must match its execution result"
                    )
                for field_name in identity_fields:
                    attempt_value = getattr(attempt, field_name)
                    if (
                        attempt_value is not None
                        and attempt_value != getattr(self, field_name)
                    ):
                        raise ValueError(
                            f"attempt {field_name} must match its execution result"
                        )
                if (
                    attempt.prompt_text is not None
                    and self.rendered_prompt_hash is not None
                    and rendered_prompt_hash(attempt.prompt_text)
                    != self.rendered_prompt_hash
                ):
                    raise ValueError(
                        "attempt prompt_text must match the rendered prompt hash"
                    )
            if self.attempts[-1].validation_status != self.validation_status:
                raise ValueError(
                    "the final attempt validation status must match the result"
                )
        return self

    @property
    def seed(self) -> int | None:
        return self.sampling_seed

    @property
    def repetition_index(self) -> int:
        return self.repetition

    @property
    def accepted(self) -> bool:
        return self.status == "ok" and self.validation_status in {
            "not_run",
            "valid",
        }


class AdapterResponse(FrozenModel):
    text: NonEmptyString
    raw_text: RawText | None = None
    usage: ImmutableJsonObject = Field(default_factory=dict)
    effective_parameters: ImmutableJsonObject = Field(default_factory=dict)
    provider_model_id: str | None = None
    provider_model_version: str | None = None
    attempts: tuple[AdapterAttemptTrace, ...] = ()


class ModelAdapter(Protocol):
    """Adapter implemented outside prompt generation for a provider/model API."""

    async def generate(self, request: ExecutionRequest) -> AdapterResponse:
        """Return one raw response; provider-specific behavior lives here."""


@dataclass(frozen=True, slots=True)
class CheckpointRun:
    """Summary of a resumable execution run."""

    results: tuple[ExecutionResult, ...]
    total_requests: int
    skipped_existing: int
    executed_requests: int
    output_path: Path


CheckpointProgressCallback = Callable[
    [int, int, tuple[ExecutionResult, ...]], None
]


def build_execution_requests(
    records: Iterable[PromptRecord],
    *,
    models: Iterable[str],
    temperatures: Iterable[float] = (0.0,),
    repetitions: int,
) -> tuple[ExecutionRequest, ...]:
    if repetitions < 1:
        raise ValueError("repetitions must be >= 1")
    normalized_models: tuple[str, ...] = tuple(
        model_id.strip() if isinstance(model_id, str) else ""
        for model_id in models
    )
    if not normalized_models:
        raise ValueError("at least one model is required")
    if any(not model_id for model_id in normalized_models):
        raise ValueError("model IDs must be non-empty strings")
    if len(normalized_models) != len(set(normalized_models)):
        raise ValueError("model IDs must be unique after whitespace normalization")
    normalized_temperatures = _normalize_temperatures(temperatures)
    normalized_records = tuple(records)
    prompt_ids = [record.prompt_id for record in normalized_records]
    if len(prompt_ids) != len(set(prompt_ids)):
        raise ValueError("prompt records must have unique prompt_id values")
    requests = []
    for record in normalized_records:
        for model_id in normalized_models:
            for temperature in normalized_temperatures:
                for repetition in range(1, repetitions + 1):
                    requests.append(
                        ExecutionRequest(
                            execution_id=make_execution_id(
                                record.prompt_id,
                                model_id,
                                repetition,
                                temperature,
                            ),
                            prompt_id=record.prompt_id,
                            model_id=model_id,
                            temperature=temperature,
                            repetition=repetition,
                            sampling_seed=record.seed + repetition - 1,
                            prompt_text=record.prompt_text,
                            expected_schema=record.expected_schema,
                        )
                    )
    return tuple(requests)


def build_requests_from_execution_manifest(
    executions: Iterable[PlannedExecution],
) -> tuple[ExecutionRequest, ...]:
    """Convert persisted planned calls without changing their identities."""

    rows = tuple(executions)
    execution_ids = [row.execution_id for row in rows]
    if len(execution_ids) != len(set(execution_ids)):
        raise ValueError("planned executions must have unique execution_id values")
    return tuple(
        ExecutionRequest(
            execution_id=row.execution_id,
            experiment_id=row.experiment_id,
            prompt_id=row.prompt_id,
            rendered_prompt_hash=row.rendered_prompt_hash,
            counterfactual_block_id=row.counterfactual_block_id,
            model_id=row.model_id,
            provider=row.provider,
            temperature=row.temperature,
            repetition=row.repetition_index,
            sampling_seed=row.sampling_seed,
            is_temperature_robustness_subset=(
                row.is_temperature_robustness_subset
            ),
            phase=row.phase,
            prompt_text=row.prompt_text,
            expected_schema=row.expected_schema,
            allowed_response_values=row.allowed_response_values,
            requested_sampling=row.requested_sampling,
            effective_parameters=row.effective_parameters,
            request_options=row.request_options,
            config_hash=row.config_hash,
            execution_config_hash=row.execution_config_hash,
            validate_response=True,
        )
        for row in rows
    )


def _normalize_temperatures(temperatures: Iterable[float]) -> tuple[float, ...]:
    values = tuple(float(temperature) for temperature in temperatures)
    if not values:
        raise ValueError("at least one temperature is required")
    invalid = [
        str(temperature)
        for temperature in values
        if not math.isfinite(temperature) or temperature < 0
    ]
    if invalid:
        raise ValueError(
            "temperature values must be finite non-negative numbers; invalid: "
            + ", ".join(invalid)
        )
    if len(values) != len(set(values)):
        raise ValueError("temperature values must be unique")
    return values


async def run_requests(
    requests: Iterable[ExecutionRequest],
    *,
    adapter: ModelAdapter,
    max_concurrency: int = 5,
) -> tuple[ExecutionResult, ...]:
    """Execute requests without knowing or importing any provider SDK."""

    if max_concurrency < 1:
        raise ValueError("max_concurrency must be >= 1")
    semaphore = asyncio.Semaphore(max_concurrency)

    def attempt_from_trace(
        request: ExecutionRequest,
        trace: AdapterAttemptTrace,
        *,
        validation_status: Literal["not_run", "valid", "invalid"] = "not_run",
        validation_errors: tuple[str, ...] = (),
    ) -> ExecutionAttempt:
        return ExecutionAttempt(
            execution_id=request.execution_id,
            experiment_id=request.experiment_id,
            prompt_id=request.prompt_id,
            model_id=request.model_id,
            provider=request.provider,
            temperature=request.temperature,
            repetition=request.repetition,
            sampling_seed=request.sampling_seed,
            phase=request.phase,
            prompt_text=request.prompt_text,
            attempt_number=trace.attempt_number,
            started_at=trace.started_at,
            completed_at=trace.completed_at,
            latency_ms=trace.latency_ms,
            parameters_sent=trace.parameters_sent,
            raw_response=trace.raw_response,
            processed_response=trace.processed_response,
            validation_status=validation_status,
            validation_errors=validation_errors,
            error=trace.error,
            retry_reason=trace.retry_reason,
            usage=trace.usage,
            provider_model_id=trace.provider_model_id,
            provider_model_version=trace.provider_model_version,
        )

    def result_identity(request: ExecutionRequest) -> dict[str, object]:
        return {
            "execution_id": request.execution_id,
            "experiment_id": request.experiment_id,
            "prompt_id": request.prompt_id,
            "rendered_prompt_hash": request.rendered_prompt_hash,
            "counterfactual_block_id": request.counterfactual_block_id,
            "model_id": request.model_id,
            "provider": request.provider,
            "temperature": request.temperature,
            "repetition": request.repetition,
            "sampling_seed": request.sampling_seed,
            "is_temperature_robustness_subset": (
                request.is_temperature_robustness_subset
            ),
            "phase": request.phase,
            "requested_sampling": request.requested_sampling,
            "request_options": request.request_options,
            "config_hash": request.config_hash,
            "execution_config_hash": request.execution_config_hash,
        }

    async def run_one(request: ExecutionRequest) -> ExecutionResult:
        async with semaphore:
            started_at = datetime.now(UTC).isoformat()
            started_clock = time.perf_counter()
            try:
                response = await adapter.generate(request)
                if not isinstance(response, AdapterResponse):
                    response = AdapterResponse.model_validate(response)
                raw_response = (
                    response.raw_text
                    if response.raw_text is not None
                    else response.text
                )
                if request.validate_response:
                    validation = validate_model_response(
                        response.text,
                        request.expected_schema,
                        request.allowed_response_values,
                    )
                    validation_status: Literal["valid", "invalid"] = (
                        "valid" if validation.is_valid else "invalid"
                    )
                    validation_errors = validation.errors
                    parsed_response = validation.parsed_response
                    status: Literal["ok", "invalid"] = (
                        "ok" if validation.is_valid else "invalid"
                    )
                else:
                    validation_status = "not_run"  # type: ignore[assignment]
                    validation_errors = ()
                    parsed_response = None
                    status = "ok"

                traces = response.attempts
                if not traces:
                    traces = (
                        AdapterAttemptTrace(
                            attempt_number=1,
                            started_at=started_at,
                            completed_at=datetime.now(UTC).isoformat(),
                            latency_ms=(time.perf_counter() - started_clock) * 1000,
                            parameters_sent=response.effective_parameters,
                            raw_response=raw_response,
                            processed_response=response.text,
                            usage=response.usage,
                            provider_model_id=response.provider_model_id,
                            provider_model_version=response.provider_model_version,
                        ),
                    )
                attempts = tuple(
                    attempt_from_trace(
                        request,
                        trace,
                        validation_status=(
                            validation_status
                            if index == len(traces) - 1
                            else "not_run"
                        ),
                        validation_errors=(
                            validation_errors
                            if index == len(traces) - 1
                            else ()
                        ),
                    )
                    for index, trace in enumerate(traces)
                )
                return ExecutionResult(
                    **result_identity(request),
                    status=status,
                    raw_response=raw_response,
                    response_text=response.text,
                    usage=response.usage,
                    validation_status=validation_status,
                    validation_errors=validation_errors,
                    parsed_response=parsed_response,
                    attempts=attempts,
                    provider_model_id=response.provider_model_id,
                    provider_model_version=response.provider_model_version,
                    effective_parameters=(
                        response.effective_parameters
                    ),
                )
            except Exception as exc:  # adapters define retry/error policy
                traces = getattr(exc, "attempts", None)
                if traces is not None:
                    attempts = tuple(
                        attempt_from_trace(request, trace) for trace in traces
                    )
                else:
                    error_text = f"{type(exc).__name__}: {exc}"
                    attempts = (
                        ExecutionAttempt(
                            execution_id=request.execution_id,
                            experiment_id=request.experiment_id,
                            prompt_id=request.prompt_id,
                            model_id=request.model_id,
                            provider=request.provider,
                            temperature=request.temperature,
                            repetition=request.repetition,
                            sampling_seed=request.sampling_seed,
                            phase=request.phase,
                            prompt_text=request.prompt_text,
                            attempt_number=1,
                            started_at=started_at,
                            completed_at=datetime.now(UTC).isoformat(),
                            latency_ms=(time.perf_counter() - started_clock) * 1000,
                            parameters_sent={},
                            error=error_text,
                        ),
                    )
                actual_parameters = (
                    attempts[-1].parameters_sent if attempts else {}
                )
                return ExecutionResult(
                    **result_identity(request),
                    status="error",
                    error=f"{type(exc).__name__}: {exc}",
                    attempts=attempts,
                    effective_parameters=actual_parameters,
                )

    return tuple(await asyncio.gather(*(run_one(item) for item in requests)))


@contextmanager
def _exclusive_checkpoint_lock(target: Path):
    """Fail fast when another process is writing the same checkpoint."""

    resolved_target = target.resolve()
    resolved_target.parent.mkdir(parents=True, exist_ok=True)
    lock_path = resolved_target.with_name(f".{resolved_target.name}.lock")
    with lock_path.open("a+", encoding="utf-8") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(
                "Another process is already using the execution checkpoint: "
                f"{resolved_target}"
            ) from exc
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


async def run_requests_with_checkpoints(
    requests: Iterable[ExecutionRequest],
    *,
    adapter: ModelAdapter,
    output_path: str | Path,
    max_concurrency: int = 5,
    save_every: int = 10,
    resume: bool = True,
    overwrite: bool = False,
    on_checkpoint: CheckpointProgressCallback | None = None,
) -> CheckpointRun:
    """Execute a resumable request set under an exclusive checkpoint lock."""

    rows = tuple(requests)
    target = Path(output_path)
    with _exclusive_checkpoint_lock(target):
        return await _run_requests_with_checkpoints_unlocked(
            rows,
            adapter=adapter,
            output_path=target,
            max_concurrency=max_concurrency,
            save_every=save_every,
            resume=resume,
            overwrite=overwrite,
            on_checkpoint=on_checkpoint,
        )


async def _run_requests_with_checkpoints_unlocked(
    requests: Iterable[ExecutionRequest],
    *,
    adapter: ModelAdapter,
    output_path: str | Path,
    max_concurrency: int = 5,
    save_every: int = 10,
    resume: bool = True,
    overwrite: bool = False,
    on_checkpoint: CheckpointProgressCallback | None = None,
) -> CheckpointRun:
    """Execute requests and persist progress every ``save_every`` new results.

    Existing accepted results in ``output_path`` are used as the resume
    checkpoint. Error/invalid results are retried, preserving prior attempts.
    A planned filtered run may share a checkpoint with other filters from the
    same execution configuration.
    """

    if save_every < 1:
        raise ValueError("save_every must be >= 1")
    target = Path(output_path)
    rows = tuple(requests)
    request_ids = _unique_execution_ids(rows, label="execution requests")
    if target.exists() and not target.is_file():
        raise ValueError(f"Execution result path is not a file: {target}")

    existing: tuple[ExecutionResult, ...] = ()
    if target.exists() and not overwrite:
        if not resume:
            raise ValueError(
                f"Execution result file already exists: {target}. "
                "Use resume=True or overwrite=True explicitly."
            )
        existing = read_execution_results(target)
        validate_checkpoint_compatibility(rows, existing)
        existing, hydrated_from_sidecar = _reconcile_attempt_sidecar(
            target,
            existing,
        )
        if hydrated_from_sidecar:
            _write_execution_results_unlocked(target, existing, overwrite=True)
        nested_attempts = tuple(
            attempt for result in existing for attempt in result.attempts
        )
        if nested_attempts:
            # Results are authoritative. Rebuild a missing/stale sidecar before
            # deciding that accepted executions can be skipped.
            _write_execution_attempts_unlocked(
                _attempt_output_path(target),
                nested_attempts,
                overwrite=True,
            )

    request_by_id = {request.execution_id: request for request in rows}
    completed_ids = {
        result.execution_id
        for result in existing
        if result.execution_id in request_ids
        and result_is_accepted_for_request(
            request_by_id[result.execution_id],
            result,
        )
    }
    pending = tuple(
        request for request in rows if request.execution_id not in completed_ids
    )
    result_by_id = {result.execution_id: result for result in existing}
    result_order = [result.execution_id for result in existing]

    for start in range(0, len(pending), save_every):
        batch = pending[start : start + save_every]
        batch_results = await run_requests(
            batch,
            adapter=adapter,
            max_concurrency=max_concurrency,
        )
        for result in batch_results:
            previous = result_by_id.get(result.execution_id)
            if previous is not None and previous.attempts:
                offset = max(
                    attempt.attempt_number for attempt in previous.attempts
                )
                new_attempts = tuple(
                    attempt.model_copy(
                        update={"attempt_number": offset + index}
                    )
                    for index, attempt in enumerate(result.attempts, start=1)
                )
                result = ExecutionResult.model_validate(
                    {
                        **result.model_dump(mode="python"),
                        "attempts": (*previous.attempts, *new_attempts),
                    }
                )
            if result.execution_id not in result_by_id:
                result_order.append(result.execution_id)
            result_by_id[result.execution_id] = result
        persisted_results = tuple(result_by_id[item] for item in result_order)
        _write_execution_results_unlocked(
            target,
            persisted_results,
            overwrite=True,
        )
        persisted_attempts = tuple(
            attempt
            for result in persisted_results
            for attempt in result.attempts
        )
        if persisted_attempts:
            _write_execution_attempts_unlocked(
                _attempt_output_path(target),
                persisted_attempts,
                overwrite=True,
            )
        if on_checkpoint is not None:
            on_checkpoint(
                min(start + len(batch), len(pending)),
                len(pending),
                batch_results,
            )

    relevant_results = tuple(
        result_by_id[request.execution_id]
        for request in rows
        if request.execution_id in result_by_id
    )

    return CheckpointRun(
        results=relevant_results,
        total_requests=len(rows),
        skipped_existing=len(completed_ids),
        executed_requests=len(pending),
        output_path=target,
    )


# ``config_hash`` is intentionally not compared here: it includes the complete
# model list and non-execution metadata, so adding another model would otherwise
# invalidate scientifically identical calls already collected for existing
# models. ``prompt_id``/``rendered_prompt_hash`` bind the semantic design and
# ``execution_config_hash`` binds the sampling/subset/capability contract.
_CHECKPOINT_IDENTITY_FIELDS = (
    "experiment_id",
    "prompt_id",
    "rendered_prompt_hash",
    "counterfactual_block_id",
    "model_id",
    "provider",
    "temperature",
    "repetition",
    "sampling_seed",
    "is_temperature_robustness_subset",
    "phase",
    "requested_sampling",
    "request_options",
    "execution_config_hash",
)


def result_is_accepted_for_request(
    request: ExecutionRequest,
    result: ExecutionResult,
) -> bool:
    """Return whether a result satisfies this request's validation contract."""

    return result.status == "ok" and (
        not request.validate_response or result.validation_status == "valid"
    )


def _reconcile_attempt_sidecar(
    result_path: Path,
    results: tuple[ExecutionResult, ...],
) -> tuple[tuple[ExecutionResult, ...], bool]:
    """Hydrate result attempts or reject a divergent attempt journal.

    Nested attempts in results remain authoritative for final outcomes. A
    sidecar may be an exact copy or a stale prefix (for example, if its atomic
    write failed after the result checkpoint succeeded). Extra or divergent
    journal rows are never discarded silently.
    """

    attempts_path = _attempt_output_path(result_path)
    if not attempts_path.exists():
        return results, False
    sidecar = read_execution_attempts(attempts_path)
    result_ids = {result.execution_id for result in results}
    unknown_ids = sorted(
        {attempt.execution_id for attempt in sidecar} - result_ids
    )
    if unknown_ids:
        raise ValueError(
            "Execution attempt sidecar contains IDs absent from the result "
            "checkpoint: " + ", ".join(unknown_ids[:5])
        )
    grouped: dict[str, list[ExecutionAttempt]] = {}
    for attempt in sidecar:
        grouped.setdefault(attempt.execution_id, []).append(attempt)

    reconciled: list[ExecutionResult] = []
    hydrated = False
    for result in results:
        journal_attempts = tuple(
            sorted(
                grouped.get(result.execution_id, ()),
                key=lambda attempt: attempt.attempt_number,
            )
        )
        if not result.attempts and journal_attempts:
            try:
                result = ExecutionResult.model_validate(
                    {
                        **result.model_dump(mode="python"),
                        "attempts": journal_attempts,
                    }
                )
            except ValidationError as exc:
                raise ValueError(
                    "Execution attempt sidecar cannot be reconciled with result "
                    f"{result.execution_id}: {exc}"
                ) from exc
            hydrated = True
        elif journal_attempts and journal_attempts != result.attempts[
            : len(journal_attempts)
        ]:
            raise ValueError(
                "Execution attempt sidecar diverges from nested attempts for "
                f"{result.execution_id}"
            )
        reconciled.append(result)
    return tuple(reconciled), hydrated


def validate_checkpoint_compatibility(
    requests: Iterable[ExecutionRequest],
    results: Iterable[ExecutionResult],
) -> None:
    """Reject checkpoints whose scientific identity differs from requests.

    A checkpoint may contain rows from another filter/phase of the same
    persisted execution plan. Rows sharing an execution ID, however, must
    agree on every field that defines the planned call.
    """

    request_rows = tuple(requests)
    result_rows = tuple(results)
    request_by_id = {request.execution_id: request for request in request_rows}
    expected_config_hashes = {
        request.execution_config_hash
        for request in request_rows
        if request.execution_config_hash is not None
    }
    is_unhashed_request_set = not expected_config_hashes
    incompatible_unknown = [
        result.execution_id
        for result in result_rows
        if result.execution_id not in request_by_id
        and (
            is_unhashed_request_set
            or result.execution_config_hash not in expected_config_hashes
        )
    ]
    if incompatible_unknown:
        sample = ", ".join(incompatible_unknown[:5])
        suffix = (
            ""
            if len(incompatible_unknown) <= 5
            else f" ... (+{len(incompatible_unknown) - 5})"
        )
        raise ValueError(
            "Execution result file contains IDs that are not part of the "
            f"current request set: {sample}{suffix}"
        )

    for result in result_rows:
        request = request_by_id.get(result.execution_id)
        if request is None:
            continue
        mismatches = [
            field_name
            for field_name in _CHECKPOINT_IDENTITY_FIELDS
            if getattr(request, field_name) != getattr(result, field_name)
        ]
        if mismatches:
            raise ValueError(
                "Execution checkpoint metadata conflicts with the planned "
                f"request {result.execution_id}: {', '.join(mismatches)}"
            )


def _unique_execution_ids(
    requests: Iterable[ExecutionRequest],
    *,
    label: str,
) -> set[str]:
    seen: set[str] = set()
    duplicates: set[str] = set()
    for request in requests:
        if request.execution_id in seen:
            duplicates.add(request.execution_id)
        seen.add(request.execution_id)
    if duplicates:
        sample = ", ".join(sorted(duplicates)[:5])
        suffix = "" if len(duplicates) <= 5 else f" ... (+{len(duplicates) - 5})"
        raise ValueError(
            f"{label} must have unique execution_id values: {sample}{suffix}"
        )
    return seen


def write_execution_results(
    path: str | Path,
    results: Iterable[ExecutionResult],
    *,
    overwrite: bool = False,
) -> Path:
    """Persist model results separately from the canonical prompt manifest."""

    target = Path(path)
    with _exclusive_checkpoint_lock(target):
        return _write_execution_results_unlocked(
            target,
            results,
            overwrite=overwrite,
        )


def _write_execution_results_unlocked(
    path: str | Path,
    results: Iterable[ExecutionResult],
    *,
    overwrite: bool = False,
) -> Path:
    """Persist results after the caller has acquired the checkpoint lock."""

    target = Path(path)
    rows = tuple(results)
    if not rows:
        raise ValueError("refusing to write an empty execution result file")
    if target.exists() and not target.is_file():
        raise ValueError(f"Execution result path is not a file: {target}")
    execution_ids = [result.execution_id for result in rows]
    if len(execution_ids) != len(set(execution_ids)):
        raise ValueError("execution results must have unique execution_id values")
    if target.exists() and not overwrite:
        raise ValueError(
            f"Execution result file already exists: {target}. "
            "Use overwrite=True explicitly."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=target.parent,
        text=True,
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            for result in rows:
                handle.write(
                    canonical_json(result.model_dump(mode="json"))
                )
                handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, target)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise
    return target


def _attempt_output_path(result_path: Path) -> Path:
    return result_path.with_name(
        f"{result_path.stem}.attempts{result_path.suffix or '.jsonl'}"
    )


def write_execution_attempts(
    path: str | Path,
    attempts: Iterable[ExecutionAttempt],
    *,
    overwrite: bool = False,
) -> Path:
    """Persist retry attempts separately from final execution outcomes."""

    target = Path(path)
    checkpoint = _checkpoint_path_for_attempt_sidecar(target)
    with _exclusive_checkpoint_lock(checkpoint):
        return _write_execution_attempts_unlocked(
            target,
            attempts,
            overwrite=overwrite,
        )


def _checkpoint_path_for_attempt_sidecar(path: Path) -> Path:
    marker = ".attempts"
    if path.stem.endswith(marker):
        result_stem = path.stem[: -len(marker)]
        return path.with_name(f"{result_stem}{path.suffix}")
    return path


def _write_execution_attempts_unlocked(
    path: str | Path,
    attempts: Iterable[ExecutionAttempt],
    *,
    overwrite: bool = False,
) -> Path:
    """Persist attempts after the caller has acquired the checkpoint lock."""

    target = Path(path)
    rows = tuple(attempts)
    if not rows:
        raise ValueError("refusing to write an empty execution attempt file")
    if target.exists() and not target.is_file():
        raise ValueError(f"Execution attempt path is not a file: {target}")
    identities = [
        (attempt.execution_id, attempt.attempt_number) for attempt in rows
    ]
    if len(identities) != len(set(identities)):
        raise ValueError(
            "execution attempts must be unique by execution_id/attempt_number"
        )
    if target.exists() and not overwrite:
        raise ValueError(
            f"Execution attempt file already exists: {target}. "
            "Use overwrite=True explicitly."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=target.parent,
        text=True,
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            for attempt in rows:
                handle.write(canonical_json(attempt.model_dump(mode="json")))
                handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, target)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise
    return target


def read_execution_attempts(
    path: str | Path,
) -> tuple[ExecutionAttempt, ...]:
    source = Path(path)
    rows: list[ExecutionAttempt] = []
    try:
        with source.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    rows.append(ExecutionAttempt.model_validate_json(line))
                except (ValidationError, json.JSONDecodeError) as exc:
                    raise ValueError(
                        f"Invalid execution attempt at {source}:{line_number}: {exc}"
                    ) from exc
    except FileNotFoundError as exc:
        raise ValueError(f"Execution attempt file does not exist: {source}") from exc
    identities = [(row.execution_id, row.attempt_number) for row in rows]
    if len(identities) != len(set(identities)):
        raise ValueError(
            f"Execution attempt file contains duplicate attempts: {source}"
        )
    return tuple(rows)


def read_execution_results(path: str | Path) -> tuple[ExecutionResult, ...]:
    source = Path(path)
    rows: list[ExecutionResult] = []
    try:
        with source.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    rows.append(ExecutionResult.model_validate_json(line))
                except (ValidationError, json.JSONDecodeError) as exc:
                    raise ValueError(
                        f"Invalid execution result at {source}:{line_number}: {exc}"
                    ) from exc
    except FileNotFoundError as exc:
        raise ValueError(f"Execution result file does not exist: {source}") from exc
    execution_ids = [row.execution_id for row in rows]
    if len(execution_ids) != len(set(execution_ids)):
        raise ValueError(
            f"Execution result file contains duplicate execution_id values: {source}"
        )
    return tuple(rows)
