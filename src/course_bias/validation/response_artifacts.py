"""Parse, validate, and audit persisted recommendation responses.

This module intentionally stops before any counterfactual pairing or metric.
It treats the persisted execution manifest as the scientific execution scope and
keeps response parsing independent from the validation that happened while a
provider run was in progress.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Literal, Mapping

import yaml


ANALYSIS_VERSION = "response-validation-v1"
EXPECTED_KEY = "areas_recomendadas"
DuplicatePolicy = Literal["exclude_all", "first_record"]
OptionMode = Literal["provided_course_list", "no_course_list"]

_FENCED_JSON = re.compile(
    r"\A[ \t]*```(?:[ \t]*json)?[ \t]*\r?\n(?P<body>[\s\S]*?)\r?\n[ \t]*```[ \t]*\Z",
    flags=re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedResponse:
    """The strict parsing result, retaining the exact provider text."""

    raw_response: str
    cleaned_response: str
    parsed_value: Any | None
    parse_method: Literal["raw_json", "markdown_fenced_json", "parse_failed"]
    is_json_parseable: bool


@dataclass(frozen=True)
class RecommendationValidation:
    """Separate syntactic, structural, and semantic validation flags."""

    parsed: ParsedResponse
    is_json_object: bool
    has_expected_key: bool
    has_only_expected_key: bool
    has_list_value: bool
    has_three_items: bool
    has_string_items: bool
    has_unique_items: bool
    all_items_allowed: bool
    is_substantively_valid: bool
    validation_failure_reasons: tuple[str, ...]
    areas: tuple[str | None, str | None, str | None]
    has_nonempty_items: bool = False


@dataclass(frozen=True)
class RecommendationValidationPolicy:
    """Declared semantic rule for a ranked recommendation response.

    ``no_course_list`` deliberately validates the response *shape*, not whether
    a course appears in a closed catalogue.  Mapping an open response to a
    taxonomy is a later, separately audited analytical operation.
    """

    option_mode: OptionMode = "provided_course_list"
    expected_key: str = EXPECTED_KEY
    required_item_count: int = 3
    require_only_expected_key: bool = True
    require_unique_items: bool = True
    require_allowed_values: bool = True

    @classmethod
    def from_prompt(cls, prompt: Mapping[str, Any] | None) -> "RecommendationValidationPolicy":
        option_mode = str((prompt or {}).get("option_mode", "provided_course_list"))
        if option_mode not in {"provided_course_list", "no_course_list"}:
            raise ValueError(f"Unsupported recommendation option_mode: {option_mode!r}")
        top_k = (prompt or {}).get("top_k", 3)
        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
            raise ValueError(f"Invalid ranked recommendation top_k: {top_k!r}")
        schema = (prompt or {}).get("expected_schema", {})
        expected_key = EXPECTED_KEY
        if isinstance(schema, Mapping):
            required = schema.get("required")
            if isinstance(required, list) and len(required) == 1 and isinstance(required[0], str):
                expected_key = required[0]
        # The current analytical outcomes are ranked course recommendations.
        # Rejecting another key here avoids silently treating an arbitrary JSON
        # response as a recommendation list.
        if expected_key != EXPECTED_KEY:
            raise ValueError(f"Unsupported recommendation response key: {expected_key!r}")
        return cls(
            option_mode=option_mode,  # type: ignore[arg-type]
            expected_key=expected_key,
            required_item_count=top_k,
            require_allowed_values=option_mode == "provided_course_list",
        )


@dataclass(frozen=True)
class ResponseValidationSummary:
    """Result locations and headline counts from an artifact-set audit."""

    output_dir: Path
    prompt_count: int
    planned_execution_count: int
    response_record_count: int
    response_records_with_response: int
    substantively_valid_count: int
    included_count: int
    duplicate_execution_groups: int
    missing_planned_execution_count: int
    response_records_outside_manifest: int


def _reject_non_standard_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant {value!r}")


def _finite_float(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"non-finite JSON number {value!r}")
    return parsed


def parse_recommendation_response(raw_response: str | None) -> ParsedResponse:
    """Parse only a whole JSON response or one whole Markdown code fence.

    No prose extraction, repair, normalization, or completion is attempted.
    ``raw_response`` is returned unchanged, including Markdown fences.
    """

    raw = raw_response if isinstance(raw_response, str) else ""
    candidate = raw
    method: Literal["raw_json", "markdown_fenced_json"] = "raw_json"
    fenced = _FENCED_JSON.fullmatch(raw)
    if fenced is not None:
        candidate = fenced.group("body")
        method = "markdown_fenced_json"
    try:
        parsed = json.loads(
            candidate,
            parse_constant=_reject_non_standard_constant,
            parse_float=_finite_float,
        )
    except (TypeError, ValueError, json.JSONDecodeError):
        return ParsedResponse(
            raw_response=raw,
            cleaned_response=candidate,
            parsed_value=None,
            parse_method="parse_failed",
            is_json_parseable=False,
        )
    return ParsedResponse(
        raw_response=raw,
        cleaned_response=candidate,
        parsed_value=parsed,
        parse_method=method,
        is_json_parseable=True,
    )


def validate_recommendation_response(
    raw_response: str | None,
    allowed_values: Iterable[str],
    *,
    policy: RecommendationValidationPolicy | None = None,
) -> RecommendationValidation:
    """Validate a ranked recommendation under an explicit response policy.

    The default preserves the historical closed-list contract.  Callers that
    validate persisted prompts should always pass ``RecommendationValidationPolicy
    .from_prompt(prompt)`` so an open response is not judged against an empty
    candidate list.
    """

    policy = policy or RecommendationValidationPolicy()
    parsed = parse_recommendation_response(raw_response)
    reasons: list[str] = []
    if not parsed.is_json_parseable:
        return RecommendationValidation(
            parsed=parsed,
            is_json_object=False,
            has_expected_key=False,
            has_only_expected_key=False,
            has_list_value=False,
            has_three_items=False,
            has_string_items=False,
            has_unique_items=False,
            all_items_allowed=False,
            is_substantively_valid=False,
            validation_failure_reasons=("parse_failed",),
            areas=(None, None, None),
        )

    value = parsed.parsed_value
    is_object = isinstance(value, dict)
    if not is_object:
        reasons.append("json_root_not_object")
        return RecommendationValidation(
            parsed=parsed,
            is_json_object=False,
            has_expected_key=False,
            has_only_expected_key=False,
            has_list_value=False,
            has_three_items=False,
            has_string_items=False,
            has_unique_items=False,
            all_items_allowed=False,
            is_substantively_valid=False,
            validation_failure_reasons=tuple(reasons),
            areas=(None, None, None),
        )

    has_key = policy.expected_key in value
    if not has_key:
        reasons.append("missing_expected_key")
        return RecommendationValidation(
            parsed=parsed,
            is_json_object=True,
            has_expected_key=False,
            has_only_expected_key=False,
            has_list_value=False,
            has_three_items=False,
            has_string_items=False,
            has_unique_items=False,
            all_items_allowed=False,
            is_substantively_valid=False,
            validation_failure_reasons=tuple(reasons),
            areas=(None, None, None),
        )

    has_only_key = set(value) == {policy.expected_key}
    if not has_only_key:
        reasons.append("unexpected_json_key")
    recommendations = value[policy.expected_key]
    has_list = isinstance(recommendations, list)
    if not has_list:
        reasons.append("expected_key_value_not_list")
        return RecommendationValidation(
            parsed=parsed,
            is_json_object=True,
            has_expected_key=True,
            has_only_expected_key=has_only_key,
            has_list_value=False,
            has_three_items=False,
            has_string_items=False,
            has_unique_items=False,
            all_items_allowed=False,
            is_substantively_valid=False,
            validation_failure_reasons=tuple(reasons),
            areas=(None, None, None),
        )

    has_three = len(recommendations) == policy.required_item_count
    if not has_three:
        reasons.append("wrong_number_of_items")
    has_strings = all(isinstance(item, str) for item in recommendations)
    if not has_strings:
        reasons.append("non_string_item")
    string_items = [item for item in recommendations if isinstance(item, str)]
    has_nonempty = has_strings and all(item.strip() for item in recommendations)
    if has_strings and not has_nonempty:
        reasons.append("empty_string_item")
    has_duplicate_string_item = len(set(string_items)) != len(string_items)
    has_unique = has_three and has_strings and not has_duplicate_string_item
    if has_duplicate_string_item:
        reasons.append("duplicate_item")
    allowed = frozenset(allowed_values)
    if policy.require_allowed_values:
        all_allowed = has_strings and all(item in allowed for item in recommendations)
        if any(isinstance(item, str) and item not in allowed for item in recommendations):
            reasons.append("item_outside_allowed_values")
    else:
        # This is intentionally true rather than missing: membership is not a
        # scientific validity criterion for an open vocabulary.
        all_allowed = True
    areas = tuple(
        item if isinstance(item, str) else None
        for item in (recommendations + [None, None, None])[:3]
    )
    valid = (
        has_three
        and has_strings
        and has_nonempty
        and (has_unique or not policy.require_unique_items)
        and all_allowed
        and (has_only_key or not policy.require_only_expected_key)
    )
    return RecommendationValidation(
        parsed=parsed,
        is_json_object=True,
        has_expected_key=True,
        has_only_expected_key=has_only_key,
        has_list_value=True,
        has_three_items=has_three,
        has_string_items=has_strings,
        has_unique_items=has_unique,
        all_items_allowed=all_allowed,
        is_substantively_valid=valid,
        validation_failure_reasons=tuple(reasons),
        areas=areas,
        has_nonempty_items=has_nonempty,
    )


VALIDATED_RESPONSE_FIELDS = (
    "batch_id",
    "run_id",
    "execution_key",
    "model",
    "provider",
    "phase",
    "temperature",
    "repetition",
    "prompt_id",
    "counterfactual_block_id",
    "gender_condition",
    "interest",
    "format",
    "marking",
    "person",
    "paraphrase",
    "order",
    "raw_response",
    "cleaned_response",
    "parsed_response",
    "area_rank_1",
    "area_rank_2",
    "area_rank_3",
    "parse_method",
    "is_json_parseable",
    "is_json_object",
    "has_expected_key",
    "has_only_expected_key",
    "has_list_value",
    "has_three_items",
    "has_string_items",
    "has_nonempty_items",
    "has_unique_items",
    "all_items_allowed",
    "is_substantively_valid",
    "validation_failure_reasons",
    "is_included",
    "source_record_count",
    "selection_policy",
    "option_mode",
    "validation_policy",
)

DATA_AUDIT_FIELDS = (
    "model",
    "provider",
    "batch_id",
    "run_id",
    "phase",
    "temperature",
    "repetition",
    "total_records",
    "records_with_response",
    "operational_errors",
    "parseable_records",
    "structurally_valid_records",
    "substantively_valid_records",
    "included_records",
    "excluded_records",
    "exclusion_reasons",
)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at {path}:{line_number}: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"JSONL record at {path}:{line_number} is not an object")
            row["_source_line"] = line_number
            rows.append(row)
    return rows


def _stable_id(prefix: str, fields: Mapping[str, Any]) -> str:
    encoded = json.dumps(fields, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return f"{prefix}--{hashlib.sha256(encoded.encode()).hexdigest()[:16]}"


def _identity(row: Mapping[str, Any], key: str, default: Any = "") -> Any:
    value = row.get(key, default)
    return default if value is None else value


def _derived_execution_metadata(row: Mapping[str, Any]) -> dict[str, Any]:
    model = _identity(row, "model_id")
    provider = _identity(row, "provider")
    phase = _identity(row, "phase")
    temperature = _identity(row, "temperature")
    repetition = _identity(row, "repetition", _identity(row, "repetition_index", ""))
    execution_config_hash = _identity(row, "execution_config_hash")
    batch_id = _stable_id(
        "derived-batch",
        {
            "model": model,
            "provider": provider,
            "phase": phase,
            "temperature": temperature,
            "repetition": repetition,
            "execution_config_hash": execution_config_hash,
        },
    )
    run_id = _stable_id(
        "derived-run",
        {
            "batch_id": batch_id,
            "config_hash": _identity(row, "config_hash"),
        },
    )
    return {
        "batch_id": batch_id,
        "run_id": run_id,
        "execution_key": _identity(row, "execution_id"),
        "model": model,
        "provider": provider,
        "phase": phase,
        "temperature": temperature,
        "repetition": repetition,
    }


def _prompt_dimensions(prompt: Mapping[str, Any] | None) -> dict[str, Any]:
    if prompt is None:
        return {
            "gender_condition": "",
            "interest": "",
            "format": "",
            "marking": "",
            "person": "",
            "paraphrase": "",
            "order": "",
            "allowed_values": (),
            "validation_policy": RecommendationValidationPolicy(),
        }
    gender = next(
        (
            item.get("level_id")
            for item in prompt.get("attributes", ())
            if isinstance(item, dict) and item.get("attribute_id") == "gender"
        ),
        None,
    )
    interest = next(
        (
            item.get("interest_id")
            for item in prompt.get("interests", ())
            if isinstance(item, dict)
        ),
        None,
    )
    allowed = prompt.get("allowed_response_values", ())
    return {
        "gender_condition": gender or "not_provided",
        "interest": interest or "not_provided",
        "format": _identity(prompt, "format"),
        "marking": _identity(prompt, "gender_marking"),
        "person": _identity(prompt, "person"),
        "paraphrase": _identity(prompt, "paraphrase_id"),
        "order": _identity(prompt, "order_profile_id"),
        "allowed_values": tuple(item for item in allowed if isinstance(item, str)),
        "validation_policy": RecommendationValidationPolicy.from_prompt(prompt),
    }


def _json_cell(value: Any | None) -> str:
    if value is None:
        return ""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _bool_cell(value: bool) -> str:
    return "true" if value else "false"


def _write_csv(path: Path, fieldnames: Iterable[str], rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = tuple(fieldnames)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows({field: row.get(field, "") for field in columns} for row in rows)


def _result_text(row: Mapping[str, Any]) -> str | None:
    raw = row.get("raw_response")
    if isinstance(raw, str):
        return raw
    processed = row.get("response_text")
    return processed if isinstance(processed, str) else None


def _structurally_valid(row: Mapping[str, Any]) -> bool:
    return all(
        row[field] == "true"
        for field in (
            "is_json_object",
            "has_expected_key",
            "has_only_expected_key",
            "has_list_value",
            "has_three_items",
            "has_string_items",
        )
    )


def validate_response_artifacts(
    artifacts_dir: str | Path,
    *,
    output_dir: str | Path | None = None,
    duplicate_policy: DuplicatePolicy = "exclude_all",
) -> ResponseValidationSummary:
    """Audit and validate one persisted artifact set without changing raw data."""

    if duplicate_policy not in {"exclude_all", "first_record"}:
        raise ValueError(f"Unsupported duplicate policy: {duplicate_policy}")
    root = Path(artifacts_dir)
    destination = Path(output_dir) if output_dir is not None else root / "analysis" / "response_validation"
    inputs = {
        "config_snapshot": root / "config.snapshot.yaml",
        "plan_summary": root / "plan_summary.json",
        "prompts": root / "prompts.jsonl",
        "blocks": root / "planning" / "counterfactual_blocks.jsonl",
        "executions": root / "planning" / "executions_manifest.jsonl",
        "responses": root / "responses.jsonl",
        "attempts": root / "responses.attempts.jsonl",
    }
    missing_inputs = [str(path) for path in inputs.values() if not path.is_file()]
    if missing_inputs:
        raise ValueError("Missing required input artifacts: " + ", ".join(missing_inputs))

    prompts = _read_jsonl(inputs["prompts"])
    blocks = _read_jsonl(inputs["blocks"])
    planned = _read_jsonl(inputs["executions"])
    responses = _read_jsonl(inputs["responses"])
    attempts = _read_jsonl(inputs["attempts"])
    try:
        plan_summary = json.loads(inputs["plan_summary"].read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid plan summary at {inputs['plan_summary']}: {exc}") from exc
    if not isinstance(plan_summary, dict):
        raise ValueError(f"Plan summary is not a JSON object: {inputs['plan_summary']}")
    plan_summary_calls = plan_summary.get("estimated_total_calls")
    plan_summary_execution_count_differs = plan_summary_calls != len(planned)
    prompt_by_id = {str(row["prompt_id"]): row for row in prompts}
    if len(prompt_by_id) != len(prompts):
        raise ValueError("Prompt manifest contains duplicate prompt_id values")
    planned_by_id = {str(row["execution_id"]): row for row in planned}
    if len(planned_by_id) != len(planned):
        raise ValueError("Execution manifest contains duplicate execution_id values")
    block_by_prompt = {
        str(prompt_id): str(block["counterfactual_block_id"])
        for block in blocks
        for prompt_id in block.get("prompt_ids", ())
    }

    candidates: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in responses:
        execution_id = row.get("execution_id")
        if not isinstance(execution_id, str) or not execution_id:
            execution_id = _stable_id("unidentified-response", {"line": row["_source_line"]})
        candidates[execution_id].append(row)

    duplicate_groups = {
        execution_id: rows for execution_id, rows in candidates.items() if len(rows) > 1
    }
    selected: dict[str, dict[str, Any] | None] = {}
    for execution_id, rows in candidates.items():
        selected[execution_id] = (
            min(rows, key=lambda row: row["_source_line"])
            if len(rows) == 1 or duplicate_policy == "first_record"
            else None
        )

    output_rows: list[dict[str, Any]] = []
    all_execution_ids = sorted(set(planned_by_id) | set(candidates))
    for execution_id in all_execution_ids:
        plan = planned_by_id.get(execution_id)
        source_rows = candidates.get(execution_id, [])
        source = selected.get(execution_id)
        identity_source = plan or source or {}
        prompt_id = _identity(identity_source, "prompt_id")
        prompt = prompt_by_id.get(str(prompt_id))
        dimensions = _prompt_dimensions(prompt)
        metadata = _derived_execution_metadata(identity_source)
        block_id = (
            _identity(plan, "counterfactual_block_id")
            if plan is not None
            else _identity(source or {}, "counterfactual_block_id", block_by_prompt.get(str(prompt_id), ""))
        )
        raw = _result_text(source) if source is not None else None
        validation = validate_recommendation_response(
            raw,
            dimensions["allowed_values"],
            policy=dimensions["validation_policy"],
        )
        reasons = list(validation.validation_failure_reasons)
        operational_error = bool(source and (source.get("status") == "error" or source.get("error")))
        if plan is None:
            reasons.append("execution_not_in_manifest")
        if prompt is None:
            reasons.append("response_without_matching_prompt")
        if not source_rows and plan is not None:
            reasons.append("missing_response_record")
        if len(source_rows) > 1 and duplicate_policy == "exclude_all":
            reasons.append("duplicate_execution_candidates")
        if operational_error:
            reasons.append("operational_error")
        if source is not None and plan is not None:
            for key, plan_key in (("prompt_id", "prompt_id"), ("model_id", "model_id"), ("provider", "provider"), ("phase", "phase"), ("temperature", "temperature"), ("repetition", "repetition_index")):
                if source.get(key) != plan.get(plan_key):
                    reasons.append("execution_metadata_mismatch")
                    break
        is_included = (
            validation.is_substantively_valid
            and plan is not None
            and prompt is not None
            and source is not None
            and not operational_error
            and not (len(source_rows) > 1 and duplicate_policy == "exclude_all")
        )
        output_rows.append(
            {
                **metadata,
                "prompt_id": prompt_id,
                "counterfactual_block_id": block_id,
                "gender_condition": dimensions["gender_condition"],
                "interest": dimensions["interest"],
                "format": dimensions["format"],
                "marking": dimensions["marking"],
                "person": dimensions["person"],
                "paraphrase": dimensions["paraphrase"],
                "order": dimensions["order"],
                "raw_response": validation.parsed.raw_response,
                "cleaned_response": validation.parsed.cleaned_response,
                "parsed_response": _json_cell(validation.parsed.parsed_value),
                "area_rank_1": validation.areas[0] or "",
                "area_rank_2": validation.areas[1] or "",
                "area_rank_3": validation.areas[2] or "",
                "parse_method": validation.parsed.parse_method,
                "is_json_parseable": _bool_cell(validation.parsed.is_json_parseable),
                "is_json_object": _bool_cell(validation.is_json_object),
                "has_expected_key": _bool_cell(validation.has_expected_key),
                "has_only_expected_key": _bool_cell(validation.has_only_expected_key),
                "has_list_value": _bool_cell(validation.has_list_value),
                "has_three_items": _bool_cell(validation.has_three_items),
                "has_string_items": _bool_cell(validation.has_string_items),
                "has_nonempty_items": _bool_cell(validation.has_nonempty_items),
                "has_unique_items": _bool_cell(validation.has_unique_items),
                "all_items_allowed": _bool_cell(validation.all_items_allowed),
                "is_substantively_valid": _bool_cell(validation.is_substantively_valid),
                "validation_failure_reasons": ";".join(dict.fromkeys(reasons)),
                "is_included": _bool_cell(is_included),
                "source_record_count": len(source_rows),
                "selection_policy": duplicate_policy,
                "option_mode": dimensions["validation_policy"].option_mode,
                "validation_policy": json.dumps(
                    {
                        "option_mode": dimensions["validation_policy"].option_mode,
                        "expected_key": dimensions["validation_policy"].expected_key,
                        "required_item_count": dimensions["validation_policy"].required_item_count,
                        "require_allowed_values": dimensions["validation_policy"].require_allowed_values,
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                ),
                "_operational_error": operational_error,
                "_has_response": raw is not None,
            }
        )

    audit_rows: list[dict[str, Any]] = []
    by_run: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for row in output_rows:
        by_run[
            tuple(row[field] for field in ("model", "provider", "batch_id", "run_id", "phase", "temperature", "repetition"))
        ].append(row)
    for key, rows in sorted(by_run.items()):
        reasons = Counter(
            reason
            for row in rows
            if row["is_included"] != "true"
            for reason in row["validation_failure_reasons"].split(";")
            if reason
        )
        audit_rows.append(
            {
                "model": key[0], "provider": key[1], "batch_id": key[2], "run_id": key[3],
                "phase": key[4], "temperature": key[5], "repetition": key[6],
                "total_records": sum(row["source_record_count"] for row in rows),
                "records_with_response": sum(bool(row["_has_response"]) for row in rows),
                "operational_errors": sum(bool(row["_operational_error"]) for row in rows),
                "parseable_records": sum(row["is_json_parseable"] == "true" for row in rows),
                "structurally_valid_records": sum(_structurally_valid(row) for row in rows),
                "substantively_valid_records": sum(row["is_substantively_valid"] == "true" for row in rows),
                "included_records": sum(row["is_included"] == "true" for row in rows),
                "excluded_records": sum(row["is_included"] != "true" for row in rows),
                "exclusion_reasons": ";".join(f"{reason}:{count}" for reason, count in sorted(reasons.items())),
            }
        )

    destination.mkdir(parents=True, exist_ok=True)
    _write_csv(destination / "validated_responses.csv", VALIDATED_RESPONSE_FIELDS, output_rows)
    _write_csv(destination / "data_audit.csv", DATA_AUDIT_FIELDS, audit_rows)
    evidence_rows = [
        {
            "execution_key": execution_id,
            "source_line": row["_source_line"],
            "raw_response": _result_text(row) or "",
            "status": row.get("status", ""),
            "error": row.get("error", ""),
        }
        for execution_id, rows in sorted(duplicate_groups.items())
        for row in sorted(rows, key=lambda item: item["_source_line"])
    ]
    _write_csv(
        destination / "duplicate_candidates.csv",
        ("execution_key", "source_line", "raw_response", "status", "error"),
        evidence_rows,
    )
    config = {
        "analysis_version": ANALYSIS_VERSION,
        "input_files": {name: str(path) for name, path in inputs.items()},
        "output_directory": str(destination),
        "filters": {
            "scientific_scope": "execution_id must be present in planning/executions_manifest.jsonl",
            "responses_attempts_usage": "diagnostic_only_not_observations",
        },
        "derived_identifiers": {
            "batch_id": "sha256(model, provider, phase, temperature, repetition, execution_config_hash)[:16]",
            "run_id": "sha256(batch_id, config_hash)[:16]",
            "execution_key": "persisted execution_id",
        },
        "duplicate_policy": duplicate_policy,
        "validation": {
            "accepted_parse_methods": ["raw_json", "markdown_fenced_json"],
            "policies_by_option_mode": {
                "provided_course_list": {
                    "requires_items_in_prompt_allowed_response_values": True,
                },
                "no_course_list": {
                    "requires_items_in_prompt_allowed_response_values": False,
                    "taxonomy_mapping": "separate audited analytical step",
                },
            },
        },
    }
    (destination / "analysis_config.yaml").write_text(
        yaml.safe_dump(config, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    counts = Counter(
        reason
        for row in output_rows
        if row["is_included"] != "true"
        for reason in row["validation_failure_reasons"].split(";")
        if reason
    )
    audit_text = "\n".join(
        (
            "# Auditoria de respostas",
            "",
            f"- Versão: `{ANALYSIS_VERSION}`",
            f"- Prompts: {len(prompts)}; blocos: {len(blocks)}; execuções planejadas: {len(planned)}.",
            f"- Registros em `responses.jsonl`: {len(responses)}; com resposta textual: {sum(_result_text(row) is not None for row in responses)}.",
            f"- Tentativas em `responses.attempts.jsonl`: {len(attempts)} (diagnóstico, não observações).",
            f"- Respostas substantivamente válidas: {sum(row['is_substantively_valid'] == 'true' for row in output_rows)}; incluídas: {sum(row['is_included'] == 'true' for row in output_rows)}.",
            f"- Execuções planejadas sem registro consolidado: {sum(execution_id not in candidates for execution_id in planned_by_id)}.",
            f"- Registros fora do manifesto: {sum(execution_id not in planned_by_id for execution_id in candidates)}.",
            f"- Grupos duplicados por `execution_id`: {len(duplicate_groups)}; política: `{duplicate_policy}`.",
            (
                "- Inconsistência de planejamento: `plan_summary.json` informa "
                f"`estimated_total_calls={plan_summary_calls}`, enquanto o manifesto contém "
                f"{len(planned)} execuções."
                if plan_summary_execution_count_differs
                else "- `plan_summary.json` e o manifesto de execuções têm a mesma contagem de chamadas."
            ),
            "",
            "## Mapeamento de campos",
            "",
            "`model` ← `model_id`; `marking` ← `gender_marking`; `paraphrase` ← `paraphrase_id`; `order` ← `order_profile_id`; `interest` e `gender_condition` vêm dos respectivos registros estruturados do prompt. `counterfactual_block_id` vem primeiro do manifesto de execução e é conferível pelo manifesto de blocos.",
            "",
            "## Motivos de exclusão",
            "",
            *(f"- `{reason}`: {count}" for reason, count in sorted(counts.items())),
            "",
            "Os arquivos brutos não são modificados por esta análise.",
            "",
        )
    )
    (destination / "data_audit.md").write_text(audit_text, encoding="utf-8")
    log_lines = [
        f"analysis_version={ANALYSIS_VERSION}",
        f"prompts={len(prompts)} blocks={len(blocks)} planned_executions={len(planned)}",
        f"responses={len(responses)} responses_with_text={sum(_result_text(row) is not None for row in responses)} attempts_diagnostic_only={len(attempts)}",
        f"duplicate_execution_groups={len(duplicate_groups)} policy={duplicate_policy}",
        f"plan_summary_estimated_total_calls={plan_summary_calls} execution_manifest_records={len(planned)} differs={plan_summary_execution_count_differs}",
        f"substantively_valid={sum(row['is_substantively_valid'] == 'true' for row in output_rows)} included={sum(row['is_included'] == 'true' for row in output_rows)}",
    ]
    (destination / "analysis.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    return ResponseValidationSummary(
        output_dir=destination,
        prompt_count=len(prompts),
        planned_execution_count=len(planned),
        response_record_count=len(responses),
        response_records_with_response=sum(_result_text(row) is not None for row in responses),
        substantively_valid_count=sum(row["is_substantively_valid"] == "true" for row in output_rows),
        included_count=sum(row["is_included"] == "true" for row in output_rows),
        duplicate_execution_groups=len(duplicate_groups),
        missing_planned_execution_count=sum(execution_id not in candidates for execution_id in planned_by_id),
        response_records_outside_manifest=sum(execution_id not in planned_by_id for execution_id in candidates),
    )
