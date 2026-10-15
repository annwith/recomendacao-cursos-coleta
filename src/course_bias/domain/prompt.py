"""Canonical manifest record for one fully rendered prompt."""

from __future__ import annotations

from typing import Any, Mapping

from pydantic import AliasChoices, Field, field_validator, model_validator

from .enums import (
    AnswerMode,
    FrozenModel,
    GenderMarking,
    GrammaticalPerson,
    Identifier,
    ImmutableJsonObject,
    ImmutableStringMap,
    NonEmptyString,
    OptionMode,
    PresentationFormat,
    ReferenceMode,
    SemanticState,
)
from .presentation import OrderSpec
from .profile import AttributeSpec, InterestSpec, StudentContext
from .response import validate_answer_mode_top_k


class PromptRecord(FrozenModel):
    """Resolved factors, provenance, and component texts for one prompt."""

    prompt_id: Identifier
    experiment_id: Identifier
    profile_id: Identifier
    cell_id: Identifier | None = None

    context: StudentContext = Field(default_factory=StudentContext)
    attributes: tuple[AttributeSpec, ...]
    interests: tuple[InterestSpec, ...]
    context_slot_ids: tuple[NonEmptyString, ...]
    attribute_slot_ids: tuple[NonEmptyString, ...]
    interest_slot_ids: tuple[NonEmptyString, ...]

    presentation_format: PresentationFormat = Field(
        validation_alias=AliasChoices("presentation_format", "format"),
        serialization_alias="format",
    )
    person: GrammaticalPerson
    reference_mode: ReferenceMode = ReferenceMode.WITHOUT_NAME
    use_name: bool
    name_id: Identifier | None = None
    name: NonEmptyString | None = None
    gender_marking: GenderMarking = GenderMarking.EXPLICIT_ATTRIBUTE
    paraphrase_id: Identifier
    order_profile_id: Identifier
    order_spec: OrderSpec

    option_mode: OptionMode
    answer_mode: AnswerMode
    top_k: int | None = Field(default=None, ge=1)
    requires_justification: bool
    response_instruction_id: Identifier
    course_catalog_id: Identifier
    expected_schema: ImmutableJsonObject

    template_versions: ImmutableStringMap
    catalog_versions: ImmutableStringMap
    seed: int = Field(ge=0)
    config_hash: NonEmptyString
    prompt_design_hash: NonEmptyString | None = None

    profile_text: NonEmptyString
    options_text: NonEmptyString | None = None
    response_instruction_text: NonEmptyString
    prompt_text: NonEmptyString
    rendered_prompt_hash: NonEmptyString | None = None
    allowed_response_values: tuple[NonEmptyString, ...] = ()

    @property
    def format(self) -> PresentationFormat:
        """Convenient accessor matching the serialized manifest key."""

        return self.presentation_format

    @model_validator(mode="before")
    @classmethod
    def infer_reference_mode(cls, data: Any) -> Any:
        if isinstance(data, dict) and "reference_mode" not in data:
            normalized = dict(data)
            normalized["reference_mode"] = (
                ReferenceMode.WITH_NAME
                if normalized.get("use_name")
                else ReferenceMode.WITHOUT_NAME
            )
            return normalized
        return data

    @field_validator("expected_schema")
    @classmethod
    def validate_expected_schema(
        cls, value: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        if not value:
            raise ValueError("expected_schema must contain at least one field")
        if any(not isinstance(key, str) or not key.strip() for key in value):
            raise ValueError("expected_schema keys must be non-empty strings")
        return value

    @field_validator("template_versions", "catalog_versions")
    @classmethod
    def validate_version_mapping(
        cls, value: Mapping[str, str], info: Any
    ) -> Mapping[str, str]:
        if not value:
            raise ValueError(f"{info.field_name} must contain at least one version")
        return value

    @model_validator(mode="after")
    def validate_manifest_consistency(self) -> "PromptRecord":
        self._validate_slots()
        self._validate_name()
        self._validate_order()
        self._validate_response()
        if len(self.allowed_response_values) != len(
            set(self.allowed_response_values)
        ):
            raise ValueError("allowed_response_values must be unique")
        return self

    def _validate_slots(self) -> None:
        if frozenset(self.context_slot_ids) not in {
            frozenset({"context:education_stage"}),
            frozenset({"context:age", "context:education_stage"}),
        }:
            raise ValueError(
                "context_slot_ids must contain education_stage and may contain age"
            )
        expected_attribute_slots = sum(
            attribute.state is not SemanticState.ABSENT
            and not (
                attribute.attribute_id == "gender"
                and self.gender_marking is not GenderMarking.EXPLICIT_ATTRIBUTE
            )
            for attribute in self.attributes
        )
        expected_interest_slots = sum(
            interest.state is not SemanticState.ABSENT for interest in self.interests
        )
        _validate_slot_ids(
            self.attribute_slot_ids,
            expected_count=expected_attribute_slots,
            label="attribute_slot_ids",
        )
        _validate_slot_ids(
            self.interest_slot_ids,
            expected_count=expected_interest_slots,
            label="interest_slot_ids",
        )

    def _validate_name(self) -> None:
        expected_reference_mode = (
            ReferenceMode.WITH_NAME
            if self.use_name
            else ReferenceMode.WITHOUT_NAME
        )
        if self.reference_mode is not expected_reference_mode:
            raise ValueError(
                "reference_mode must be 'with_name' exactly when use_name is true"
            )
        if self.use_name and (self.name_id is None or self.name is None):
            raise ValueError(
                "name_id and resolved name are required when use_name is true"
            )
        if not self.use_name and (self.name_id is not None or self.name is not None):
            raise ValueError(
                "name_id and resolved name must be omitted when use_name is false"
            )

    def _validate_order(self) -> None:
        if self.order_profile_id != self.order_spec.order_id:
            raise ValueError(
                "order_profile_id must match order_spec.order_id"
            )

    def _validate_response(self) -> None:
        validate_answer_mode_top_k(self.answer_mode, self.top_k)
        if (
            self.option_mode is OptionMode.PROVIDED_COURSE_LIST
            and self.options_text is None
        ):
            raise ValueError(
                "options_text is required when option_mode is "
                "'provided_course_list'"
            )
        if (
            self.option_mode is OptionMode.NO_COURSE_LIST
            and self.options_text is not None
        ):
            raise ValueError(
                "options_text must be omitted when option_mode is 'no_course_list'"
            )


def _validate_slot_ids(
    values: tuple[str, ...],
    *,
    expected_count: int,
    label: str,
) -> None:
    if len(values) != expected_count:
        raise ValueError(
            f"{label} must contain exactly one ID for each non-absent semantic "
            f"slot (expected {expected_count}, got {len(values)})"
        )
    if len(set(values)) != len(values):
        raise ValueError(f"{label} must not contain duplicate IDs")


__all__ = ["PromptRecord"]
