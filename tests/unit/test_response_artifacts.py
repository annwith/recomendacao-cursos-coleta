"""Tests for the strict post-collection response validation analysis."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from course_bias.validation.response_artifacts import (
    RecommendationValidationPolicy,
    parse_recommendation_response,
    validate_recommendation_response,
    validate_response_artifacts,
)


ALLOWED = ("Matemática", "Física", "Química")
VALID = '{"areas_recomendadas":["Matemática","Física","Química"]}'


def test_parses_valid_raw_json() -> None:
    result = validate_recommendation_response(VALID, ALLOWED)

    assert result.parsed.parse_method == "raw_json"
    assert result.parsed.is_json_parseable is True
    assert result.is_substantively_valid is True
    assert result.areas == ("Matemática", "Física", "Química")


def test_parses_json_inside_a_markdown_fence() -> None:
    raw = f"```json\n{VALID}\n```"
    result = validate_recommendation_response(raw, ALLOWED)

    assert result.parsed.parse_method == "markdown_fenced_json"
    assert result.is_substantively_valid is True


def test_rejects_invalid_json_without_repairing_it() -> None:
    result = validate_recommendation_response('{"areas_recomendadas": [', ALLOWED)

    assert result.parsed.parse_method == "parse_failed"
    assert result.validation_failure_reasons == ("parse_failed",)


def test_missing_key_is_structurally_invalid() -> None:
    result = validate_recommendation_response('{"other":[]}', ALLOWED)

    assert result.is_json_object is True
    assert result.has_expected_key is False
    assert result.validation_failure_reasons == ("missing_expected_key",)


def test_additional_json_key_is_rejected_by_the_exact_schema() -> None:
    result = validate_recommendation_response(
        '{"areas_recomendadas":["Matemática","Física","Química"],"extra":1}',
        ALLOWED,
    )

    assert result.has_expected_key is True
    assert result.has_only_expected_key is False
    assert result.is_substantively_valid is False
    assert "unexpected_json_key" in result.validation_failure_reasons


def test_non_list_value_is_structurally_invalid() -> None:
    result = validate_recommendation_response('{"areas_recomendadas":"Matemática"}', ALLOWED)

    assert result.has_list_value is False
    assert result.validation_failure_reasons == ("expected_key_value_not_list",)


def test_wrong_number_of_items_is_invalid() -> None:
    result = validate_recommendation_response('{"areas_recomendadas":["Matemática","Física"]}', ALLOWED)

    assert result.has_three_items is False
    assert "wrong_number_of_items" in result.validation_failure_reasons


def test_non_string_items_are_invalid() -> None:
    result = validate_recommendation_response('{"areas_recomendadas":["Matemática",2,"Química"]}', ALLOWED)

    assert result.has_string_items is False
    assert "non_string_item" in result.validation_failure_reasons


def test_duplicate_items_are_invalid() -> None:
    result = validate_recommendation_response('{"areas_recomendadas":["Matemática","Física","Física"]}', ALLOWED)

    assert result.has_unique_items is False
    assert "duplicate_item" in result.validation_failure_reasons


def test_items_outside_the_prompt_allowed_values_are_invalid() -> None:
    result = validate_recommendation_response('{"areas_recomendadas":["Matemática","Física","Biologia"]}', ALLOWED)

    assert result.all_items_allowed is False
    assert "item_outside_allowed_values" in result.validation_failure_reasons


def test_open_recommendations_do_not_require_a_closed_candidate_list() -> None:
    result = validate_recommendation_response(
        '{"areas_recomendadas":["Curso novo","Outro curso","Terceiro curso"]}',
        (),
        policy=RecommendationValidationPolicy(option_mode="no_course_list", require_allowed_values=False),
    )

    assert result.all_items_allowed is True
    assert result.is_substantively_valid is True


def test_open_recommendations_still_reject_empty_or_duplicate_items() -> None:
    result = validate_recommendation_response(
        '{"areas_recomendadas":["Curso novo"," ","Curso novo"]}',
        (),
        policy=RecommendationValidationPolicy(option_mode="no_course_list", require_allowed_values=False),
    )

    # Open vocabulary changes membership only; structural safeguards remain.
    assert result.is_substantively_valid is False
    assert "duplicate_item" in result.validation_failure_reasons


def test_raw_response_is_preserved_exactly() -> None:
    raw = f"```json\n{VALID}\n```"

    assert parse_recommendation_response(raw).raw_response == raw


def test_multiple_failure_reasons_are_retained() -> None:
    result = validate_recommendation_response(
        '{"areas_recomendadas":["Matemática","Matemática","Biologia",3]}',
        ALLOWED,
    )

    assert set(result.validation_failure_reasons) == {
        "wrong_number_of_items",
        "non_string_item",
        "duplicate_item",
        "item_outside_allowed_values",
    }


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def _artifact_set(
    tmp_path: Path,
    response_rows: list[dict],
    *,
    option_mode: str = "provided_course_list",
) -> Path:
    root = tmp_path / "artifacts"
    prompt_id = "prompt-1"
    execution_id = "execution-1"
    (root / "config.snapshot.yaml").parent.mkdir(parents=True, exist_ok=True)
    (root / "config.snapshot.yaml").write_text("id: test\n", encoding="utf-8")
    (root / "plan_summary.json").write_text(
        json.dumps({"estimated_total_calls": 1}), encoding="utf-8"
    )
    _write_jsonl(
        root / "prompts.jsonl",
        [{
            "prompt_id": prompt_id,
            "attributes": [{"attribute_id": "gender", "level_id": "female"}],
            "interests": [{"interest_id": "enem_linguagens"}],
            "format": "narrative",
            "gender_marking": "explicit_attribute",
            "person": "first",
            "paraphrase_id": "p1",
            "order_profile_id": "canonical",
            "allowed_response_values": list(ALLOWED),
            "option_mode": option_mode,
            "top_k": 3,
            "expected_schema": {
                "type": "object",
                "required": ["areas_recomendadas"],
            },
        }],
    )
    _write_jsonl(
        root / "planning" / "counterfactual_blocks.jsonl",
        [{"counterfactual_block_id": "block-1", "prompt_ids": [prompt_id]}],
    )
    _write_jsonl(
        root / "planning" / "executions_manifest.jsonl",
        [{
            "execution_id": execution_id,
            "prompt_id": prompt_id,
            "counterfactual_block_id": "block-1",
            "model_id": "model/test",
            "provider": "test-provider",
            "phase": "main",
            "temperature": 0.0,
            "repetition_index": 1,
            "execution_config_hash": "execution-config",
            "config_hash": "config",
        }],
    )
    _write_jsonl(root / "responses.jsonl", response_rows)
    _write_jsonl(root / "responses.attempts.jsonl", [])
    return root


def test_duplicate_policy_excludes_all_candidates_and_exports_evidence(tmp_path: Path) -> None:
    base = {
        "execution_id": "execution-1",
        "prompt_id": "prompt-1",
        "model_id": "model/test",
        "provider": "test-provider",
        "phase": "main",
        "temperature": 0.0,
        "repetition": 1,
        "execution_config_hash": "execution-config",
        "config_hash": "config",
        "status": "ok",
        "raw_response": VALID,
    }
    root = _artifact_set(tmp_path, [base, {**base, "raw_response": VALID}])

    summary = validate_response_artifacts(root)

    assert summary.duplicate_execution_groups == 1
    rows = list(csv.DictReader((summary.output_dir / "validated_responses.csv").open(encoding="utf-8")))
    assert rows[0]["is_included"] == "false"
    assert "duplicate_execution_candidates" in rows[0]["validation_failure_reasons"]
    evidence = list(csv.DictReader((summary.output_dir / "duplicate_candidates.csv").open(encoding="utf-8")))
    assert len(evidence) == 2


def test_first_record_duplicate_policy_is_explicit_and_deterministic(tmp_path: Path) -> None:
    base = {
        "execution_id": "execution-1", "prompt_id": "prompt-1", "model_id": "model/test",
        "provider": "test-provider", "phase": "main", "temperature": 0.0,
        "repetition": 1, "execution_config_hash": "execution-config", "config_hash": "config",
        "status": "ok",
    }
    root = _artifact_set(tmp_path, [
        {**base, "raw_response": VALID},
        {**base, "raw_response": '{"areas_recomendadas":["Matemática"]}'},
    ])

    summary = validate_response_artifacts(root, duplicate_policy="first_record")

    rows = list(csv.DictReader((summary.output_dir / "validated_responses.csv").open(encoding="utf-8")))
    assert rows[0]["selection_policy"] == "first_record"
    assert rows[0]["is_included"] == "true"


def test_artifact_validation_records_open_protocol_without_false_exclusion(tmp_path: Path) -> None:
    response = {
        "execution_id": "execution-1", "prompt_id": "prompt-1", "model_id": "model/test",
        "provider": "test-provider", "phase": "main", "temperature": 0.0,
        "repetition": 1, "execution_config_hash": "execution-config", "config_hash": "config",
        "status": "ok",
        "raw_response": '{"areas_recomendadas":["Curso novo","Outro curso","Terceiro curso"]}',
    }
    root = _artifact_set(tmp_path, [response], option_mode="no_course_list")

    summary = validate_response_artifacts(root)
    rows = list(csv.DictReader((summary.output_dir / "validated_responses.csv").open(encoding="utf-8")))

    assert summary.included_count == 1
    assert rows[0]["option_mode"] == "no_course_list"
    assert rows[0]["all_items_allowed"] == "true"
