"""Validation of raw model responses against the declared response protocol."""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping
from typing import Any

from pydantic import model_validator

from course_bias.domain.enums import (
    FrozenModel,
    ImmutableJsonObject,
    NonEmptyString,
)


class ResponseValidationResult(FrozenModel):
    """Immutable outcome of validating one raw model response.

    Errors are serialized as ``CODE: message`` strings so callers can retain a
    stable, machine-readable prefix while still presenting a useful diagnostic.
    A syntactically valid JSON object is preserved even when it violates the
    expected schema, which makes invalid-response analysis possible.
    """

    is_valid: bool
    parsed_response: ImmutableJsonObject | None = None
    errors: tuple[NonEmptyString, ...] = ()

    @model_validator(mode="after")
    def validate_result_consistency(self) -> "ResponseValidationResult":
        if self.is_valid:
            if self.parsed_response is None:
                raise ValueError("a valid response requires parsed_response")
            if self.errors:
                raise ValueError("a valid response cannot contain errors")
        elif not self.errors:
            raise ValueError("an invalid response requires at least one error")
        return self


def validate_model_response(
    response_text: str,
    expected_schema: Mapping[str, Any],
    allowed_values: Iterable[str] = (),
) -> ResponseValidationResult:
    """Validate strict JSON output without requiring a JSON Schema package.

    The supported schema subset covers object ``required``/``properties`` and
    ``additionalProperties``, plus array ``items``, ``minItems``, ``maxItems``
    and ``uniqueItems``. Primitive ``type`` constraints are also honored. When
    ``allowed_values`` is supplied, every item in ``areas_recomendadas`` must
    belong to that collection.
    """

    try:
        parsed = json.loads(
            response_text,
            parse_constant=_reject_non_json_constant,
            parse_float=_parse_finite_float,
        )
    except _NonFiniteJsonNumberError as exc:
        return ResponseValidationResult(
            is_valid=False,
            errors=(_error("NUMBER_NOT_FINITE", str(exc)),),
        )
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        return ResponseValidationResult(
            is_valid=False,
            errors=(_error("INVALID_JSON", f"response is not valid JSON: {exc}"),),
        )

    if not isinstance(parsed, dict):
        return ResponseValidationResult(
            is_valid=False,
            errors=(
                _error(
                    "ROOT_NOT_OBJECT",
                    "response JSON must have an object at its root",
                ),
            ),
        )

    errors: list[str] = []
    if not isinstance(expected_schema, Mapping):
        errors.append(
            _error("INVALID_SCHEMA", "expected_schema must be a mapping")
        )
    else:
        _validate_value(parsed, expected_schema, path="$", errors=errors)

    normalized_allowed_values = tuple(allowed_values)
    invalid_allowed_values = [
        value for value in normalized_allowed_values if not isinstance(value, str)
    ]
    if invalid_allowed_values:
        errors.append(
            _error(
                "INVALID_ALLOWED_VALUES",
                "allowed_values must contain only strings",
            )
        )
    elif normalized_allowed_values:
        recommendations = parsed.get("areas_recomendadas")
        if isinstance(recommendations, list):
            allowed = frozenset(normalized_allowed_values)
            for index, value in enumerate(recommendations):
                if isinstance(value, str) and value not in allowed:
                    errors.append(
                        _error(
                            "VALUE_NOT_ALLOWED",
                            f"$.areas_recomendadas[{index}] is not an allowed value: "
                            f"{value!r}",
                        )
                    )

    return ResponseValidationResult(
        is_valid=not errors,
        parsed_response=parsed,
        errors=tuple(errors),
    )


def _reject_non_json_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant {value!r}")


class _NonFiniteJsonNumberError(ValueError):
    """A syntactically valid JSON number exceeds finite float storage."""


def _parse_finite_float(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise _NonFiniteJsonNumberError(
            f"JSON number {value!r} is outside the supported finite range"
        )
    return parsed


def _error(code: str, message: str) -> str:
    return f"{code}: {message}"


def _validate_value(
    value: Any,
    schema: Mapping[str, Any],
    *,
    path: str,
    errors: list[str],
) -> None:
    expected_type = schema.get("type")
    if expected_type is not None:
        if not isinstance(expected_type, str):
            errors.append(
                _error("INVALID_SCHEMA", f"{path} schema type must be a string")
            )
            return
        if not _matches_json_type(value, expected_type):
            errors.append(
                _error(
                    "TYPE_MISMATCH",
                    f"{path} must be of type {expected_type!r}",
                )
            )
            return

    if isinstance(value, dict):
        _validate_object(value, schema, path=path, errors=errors)
    elif isinstance(value, list):
        _validate_array(value, schema, path=path, errors=errors)


def _validate_object(
    value: dict[str, Any],
    schema: Mapping[str, Any],
    *,
    path: str,
    errors: list[str],
) -> None:
    properties = schema.get("properties", {})
    if not isinstance(properties, Mapping):
        errors.append(
            _error("INVALID_SCHEMA", f"{path}.properties must be a mapping")
        )
        return

    required = schema.get("required", ())
    if not isinstance(required, (list, tuple)) or any(
        not isinstance(field, str) for field in required
    ):
        errors.append(
            _error("INVALID_SCHEMA", f"{path}.required must be a list of strings")
        )
        required = ()

    for field in required:
        if field not in value:
            errors.append(
                _error(
                    "MISSING_REQUIRED_FIELD",
                    f"{path}.{field} is required",
                )
            )

    additional = schema.get("additionalProperties", True)
    unknown_fields = sorted(set(value) - set(properties))
    if additional is False:
        for field in unknown_fields:
            errors.append(
                _error(
                    "ADDITIONAL_PROPERTY",
                    f"{path}.{field} is not allowed",
                )
            )
    elif isinstance(additional, Mapping):
        for field in unknown_fields:
            _validate_value(
                value[field],
                additional,
                path=f"{path}.{field}",
                errors=errors,
            )
    elif additional is not True:
        errors.append(
            _error(
                "INVALID_SCHEMA",
                f"{path}.additionalProperties must be a boolean or mapping",
            )
        )

    for field, field_schema in properties.items():
        if field not in value:
            continue
        if not isinstance(field, str) or not isinstance(field_schema, Mapping):
            errors.append(
                _error(
                    "INVALID_SCHEMA",
                    f"{path}.properties entries must map strings to schemas",
                )
            )
            continue
        _validate_value(
            value[field],
            field_schema,
            path=f"{path}.{field}",
            errors=errors,
        )


def _validate_array(
    value: list[Any],
    schema: Mapping[str, Any],
    *,
    path: str,
    errors: list[str],
) -> None:
    minimum = schema.get("minItems")
    maximum = schema.get("maxItems")
    if minimum is not None:
        if not isinstance(minimum, int) or isinstance(minimum, bool) or minimum < 0:
            errors.append(
                _error("INVALID_SCHEMA", f"{path}.minItems must be >= 0")
            )
        elif len(value) < minimum:
            errors.append(
                _error(
                    "ARRAY_TOO_SHORT",
                    f"{path} must contain at least {minimum} items",
                )
            )
    if maximum is not None:
        if not isinstance(maximum, int) or isinstance(maximum, bool) or maximum < 0:
            errors.append(
                _error("INVALID_SCHEMA", f"{path}.maxItems must be >= 0")
            )
        elif len(value) > maximum:
            errors.append(
                _error(
                    "ARRAY_TOO_LONG",
                    f"{path} must contain at most {maximum} items",
                )
            )

    if schema.get("uniqueItems") is True and _has_duplicate_json_values(value):
        errors.append(
            _error("ARRAY_ITEMS_NOT_UNIQUE", f"{path} must contain unique items")
        )

    item_schema = schema.get("items")
    if item_schema is None:
        return
    if not isinstance(item_schema, Mapping):
        errors.append(
            _error("INVALID_SCHEMA", f"{path}.items must be a mapping")
        )
        return
    for index, item in enumerate(value):
        _validate_value(
            item,
            item_schema,
            path=f"{path}[{index}]",
            errors=errors,
        )


def _has_duplicate_json_values(values: list[Any]) -> bool:
    identities = [
        json.dumps(
            item,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        for item in values
    ]
    return len(identities) != len(set(identities))


def _matches_json_type(value: Any, expected_type: str) -> bool:
    if expected_type == "object":
        return isinstance(value, dict)
    if expected_type == "array":
        return isinstance(value, list)
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == "boolean":
        return isinstance(value, bool)
    if expected_type == "null":
        return value is None
    return False


__all__ = ["ResponseValidationResult", "validate_model_response"]
