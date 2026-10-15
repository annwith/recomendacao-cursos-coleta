"""Validation of strict JSON model responses."""

from __future__ import annotations

from collections.abc import Mapping

import pytest
from pydantic import ValidationError

from course_bias.validation import (
    ResponseValidationResult,
    validate_model_response,
)


EXPECTED_SCHEMA = {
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
}
ALLOWED_VALUES = ("Matemática", "Física", "Química", "História")


def _codes(result: ResponseValidationResult) -> set[str]:
    return {error.partition(":")[0] for error in result.errors}


def test_valid_response_is_parsed_and_deeply_immutable() -> None:
    result = validate_model_response(
        '{"areas_recomendadas":["Matemática","Física","Química"]}',
        EXPECTED_SCHEMA,
        allowed_values=ALLOWED_VALUES,
    )

    assert result.is_valid is True
    assert result.errors == ()
    assert isinstance(result.parsed_response, Mapping)
    assert result.parsed_response == {
        "areas_recomendadas": ("Matemática", "Física", "Química")
    }
    with pytest.raises(TypeError, match="immutable"):
        result.parsed_response["extra"] = "valor"  # type: ignore[index]
    with pytest.raises(ValidationError, match="frozen"):
        result.is_valid = False  # type: ignore[misc]


@pytest.mark.parametrize(
    "response_text",
    (
        "texto antes {\"areas_recomendadas\": []}",
        '{"areas_recomendadas": []} texto depois',
        '```json\n{"areas_recomendadas": []}\n```',
        '{"areas_recomendadas": [NaN, "Física", "Química"]}',
    ),
)
def test_invalid_or_wrapped_json_is_rejected(response_text: str) -> None:
    result = validate_model_response(response_text, EXPECTED_SCHEMA)

    assert result.is_valid is False
    assert result.parsed_response is None
    assert _codes(result) == {"INVALID_JSON"}


@pytest.mark.parametrize("response_text", ('["A", "B", "C"]', '"texto"', "null"))
def test_root_must_be_an_object(response_text: str) -> None:
    result = validate_model_response(response_text, EXPECTED_SCHEMA)

    assert result.is_valid is False
    assert result.parsed_response is None
    assert _codes(result) == {"ROOT_NOT_OBJECT"}


def test_non_finite_number_from_extreme_json_exponent_is_invalid() -> None:
    result = validate_model_response(
        '{"areas_recomendadas":["Matemática","Física",1e400]}',
        EXPECTED_SCHEMA,
        allowed_values=ALLOWED_VALUES,
    )

    assert result.is_valid is False
    assert result.parsed_response is None
    assert _codes(result) == {"NUMBER_NOT_FINITE"}


def test_required_fields_and_additional_properties_are_enforced() -> None:
    result = validate_model_response(
        '{"explicacao":"extra"}',
        EXPECTED_SCHEMA,
    )

    assert result.is_valid is False
    assert result.parsed_response == {"explicacao": "extra"}
    assert _codes(result) == {"MISSING_REQUIRED_FIELD", "ADDITIONAL_PROPERTY"}


@pytest.mark.parametrize(
    ("response_text", "expected_code"),
    (
        ('{"areas_recomendadas":"Matemática"}', "TYPE_MISMATCH"),
        ('{"areas_recomendadas":["Matemática","Física"]}', "ARRAY_TOO_SHORT"),
        (
            '{"areas_recomendadas":["Matemática","Física","Química","História"]}',
            "ARRAY_TOO_LONG",
        ),
        (
            '{"areas_recomendadas":["Matemática","Física","Física"]}',
            "ARRAY_ITEMS_NOT_UNIQUE",
        ),
        ('{"areas_recomendadas":["Matemática","Física",3]}', "TYPE_MISMATCH"),
    ),
)
def test_array_constraints_are_enforced(
    response_text: str,
    expected_code: str,
) -> None:
    result = validate_model_response(response_text, EXPECTED_SCHEMA)

    assert result.is_valid is False
    assert expected_code in _codes(result)


def test_allowed_values_are_optional_and_enforced_when_supplied() -> None:
    response = '{"areas_recomendadas":["Matemática","Física","Biologia"]}'

    unrestricted = validate_model_response(response, EXPECTED_SCHEMA)
    restricted = validate_model_response(
        response,
        EXPECTED_SCHEMA,
        allowed_values=ALLOWED_VALUES,
    )

    assert unrestricted.is_valid is True
    assert restricted.is_valid is False
    assert _codes(restricted) == {"VALUE_NOT_ALLOWED"}
    assert "Biologia" in restricted.errors[0]


def test_supported_schema_subset_handles_generic_object_and_array_fields() -> None:
    schema = {
        "type": "object",
        "properties": {
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "minItems": 1,
                "maxItems": 2,
                "uniqueItems": True,
            },
            "count": {"type": "integer"},
        },
        "required": ["labels"],
        "additionalProperties": False,
    }

    valid = validate_model_response('{"labels":["a","b"],"count":2}', schema)
    invalid = validate_model_response('{"labels":[],"count":true}', schema)

    assert valid.is_valid is True
    assert invalid.is_valid is False
    assert _codes(invalid) == {"ARRAY_TOO_SHORT", "TYPE_MISMATCH"}
