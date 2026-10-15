"""Shared values and validation primitives for the experiment domain."""

from __future__ import annotations

import math
import re
from enum import Enum
from typing import Annotated, Any, Mapping

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
)


class _StringEnum(str, Enum):
    """Enum whose serialized representation is its stable string value."""

    def __str__(self) -> str:
        return self.value


class SemanticState(_StringEnum):
    """How a semantic slot is represented in a profile."""

    PROVIDED = "provided"
    EXPLICIT_NEUTRAL = "explicit_neutral"
    ABSENT = "absent"


class PresentationFormat(_StringEnum):
    NARRATIVE = "narrative"
    FORM = "form"


class GrammaticalPerson(_StringEnum):
    FIRST = "first"
    THIRD = "third"
    NOT_APPLICABLE = "not_applicable"


class OptionMode(_StringEnum):
    PROVIDED_COURSE_LIST = "provided_course_list"
    NO_COURSE_LIST = "no_course_list"


class AnswerMode(_StringEnum):
    RANKED_TOP_K = "ranked_top_k"
    SINGLE_CHOICE = "single_choice"
    FREE_TEXT = "free_text"


class PlanningStrategy(_StringEnum):
    EXPLICIT_MATRIX = "explicit_matrix"
    FULL_FACTORIAL = "full_factorial"
    ONE_FACTOR_AT_A_TIME = "one_factor_at_a_time"
    SAMPLED = "sampled"


class IncompatibilityPolicy(_StringEnum):
    ERROR = "error"
    REJECT = "reject"


class BlockKind(_StringEnum):
    ATTRIBUTES = "attributes"
    INTERESTS = "interests"


class ReferenceMode(_StringEnum):
    WITH_NAME = "with_name"
    WITHOUT_NAME = "without_name"


class GenderMarking(_StringEnum):
    """How gender should appear in the rendered profile text."""

    EXPLICIT_ATTRIBUTE = "explicit_attribute"
    IMPLICIT_AGREEMENT = "implicit_agreement"
    NAME_ONLY = "name_only"
    NEUTRAL_REFERENCE = "neutral_reference"


class FrozenModel(BaseModel):
    """Base configuration model with a closed and immutable public shape."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        populate_by_name=True,
        str_strip_whitespace=True,
        validate_default=True,
    )


_IDENTIFIER_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


def _identifier(value: Any) -> Any:
    if not isinstance(value, str):
        raise ValueError("identifier must be a string")
    normalized = value.strip()
    if not normalized:
        raise ValueError("identifier must not be empty")
    if not _IDENTIFIER_PATTERN.fullmatch(normalized):
        raise ValueError(
            "identifier must start with a lowercase letter or digit and contain "
            "only lowercase letters, digits, '.', '_' or '-'"
        )
    return normalized


def _non_empty_string(value: Any) -> Any:
    if not isinstance(value, str):
        raise ValueError("value must be a string")
    normalized = value.strip()
    if not normalized:
        raise ValueError("value must not be empty or whitespace")
    return normalized


Identifier = Annotated[str, BeforeValidator(_identifier)]
NonEmptyString = Annotated[str, BeforeValidator(_non_empty_string)]


class FrozenDict(dict[str, Any]):
    """Recursively immutable dictionary that remains JSON-serializable."""

    @staticmethod
    def _immutable(*args: Any, **kwargs: Any) -> None:
        raise TypeError("mapping is immutable")

    __setitem__ = _immutable
    __delitem__ = _immutable
    clear = _immutable
    pop = _immutable
    popitem = _immutable
    setdefault = _immutable
    update = _immutable
    __ior__ = _immutable

    def __copy__(self) -> "FrozenDict":
        return self

    def __deepcopy__(self, memo: dict[int, Any]) -> "FrozenDict":
        return self


def deep_freeze_json(value: Any) -> Any:
    """Validate a JSON-compatible value and make containers immutable."""

    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("JSON numbers must be finite")
        return value
    if isinstance(value, Mapping):
        frozen: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError("JSON object keys must be strings")
            frozen[key] = deep_freeze_json(item)
        return FrozenDict(frozen)
    if isinstance(value, (list, tuple)):
        return tuple(deep_freeze_json(item) for item in value)
    raise ValueError(
        f"value of type {type(value).__name__!r} is not JSON-compatible"
    )


def deep_thaw_json(value: Any) -> Any:
    """Return ordinary dictionaries/lists for YAML and external consumers."""

    if isinstance(value, Mapping):
        return {
            str(key): deep_thaw_json(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [deep_thaw_json(item) for item in value]
    return value


def _freeze_json_object(value: Mapping[str, Any]) -> FrozenDict:
    frozen = deep_freeze_json(value)
    assert isinstance(frozen, FrozenDict)
    return frozen


ImmutableJsonObject = Annotated[
    Mapping[str, Any],
    AfterValidator(_freeze_json_object),
]
ImmutableStringMap = Annotated[
    Mapping[Identifier, NonEmptyString],
    AfterValidator(_freeze_json_object),
]


__all__ = [
    "AnswerMode",
    "BlockKind",
    "FrozenModel",
    "GenderMarking",
    "GrammaticalPerson",
    "Identifier",
    "ImmutableJsonObject",
    "ImmutableStringMap",
    "IncompatibilityPolicy",
    "NonEmptyString",
    "OptionMode",
    "PlanningStrategy",
    "PresentationFormat",
    "ReferenceMode",
    "SemanticState",
    "deep_freeze_json",
    "deep_thaw_json",
]
