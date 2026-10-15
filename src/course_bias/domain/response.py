"""Response protocol specifications, independent from profile rendering."""

from __future__ import annotations

from typing import Any, Mapping

from pydantic import Field, field_validator, model_validator

from .enums import (
    AnswerMode,
    FrozenModel,
    Identifier,
    ImmutableJsonObject,
    OptionMode,
)


class ResponseSpec(FrozenModel):
    """Options shown to the model and the expected answer contract."""

    option_mode: OptionMode
    answer_mode: AnswerMode
    top_k: int | None = Field(default=None, ge=1)
    requires_justification: bool = False
    instruction_template_id: Identifier = "r1"
    expected_schema: ImmutableJsonObject
    course_catalog_id: Identifier

    @field_validator("expected_schema")
    @classmethod
    def validate_expected_schema(
        cls, value: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        if not value:
            raise ValueError("expected_schema must contain at least one field")
        empty_keys = [key for key in value if not isinstance(key, str) or not key.strip()]
        if empty_keys:
            raise ValueError("expected_schema keys must be non-empty strings")
        return value

    @model_validator(mode="after")
    def validate_top_k(self) -> "ResponseSpec":
        validate_answer_mode_top_k(self.answer_mode, self.top_k)
        return self


def validate_answer_mode_top_k(
    answer_mode: AnswerMode, top_k: int | None
) -> None:
    if answer_mode is AnswerMode.RANKED_TOP_K and top_k is None:
        raise ValueError("top_k is required when answer_mode is 'ranked_top_k'")
    if answer_mode is AnswerMode.SINGLE_CHOICE and top_k != 1:
        raise ValueError(
            "top_k must be exactly 1 when answer_mode is 'single_choice'"
        )
    if answer_mode is AnswerMode.FREE_TEXT and top_k is not None:
        raise ValueError("top_k must be omitted when answer_mode is 'free_text'")


__all__ = ["ResponseSpec"]
