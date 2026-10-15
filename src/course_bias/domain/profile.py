"""Semantic, pre-rendering representation of a student profile."""

from __future__ import annotations

from pydantic import Field, model_validator

from .enums import FrozenModel, Identifier, SemanticState


class AttributeSpec(FrozenModel):
    """A demographic attribute and the provenance of its value."""

    attribute_id: Identifier
    state: SemanticState
    level_id: Identifier | None = None

    @model_validator(mode="after")
    def validate_state_and_level(self) -> "AttributeSpec":
        if self.state is SemanticState.ABSENT and self.level_id is not None:
            raise ValueError(
                "level_id must be omitted when an attribute state is 'absent'"
            )
        if self.state is not SemanticState.ABSENT and self.level_id is None:
            raise ValueError(
                "level_id is required when an attribute state is "
                "'provided' or 'explicit_neutral'"
            )
        return self


class InterestSpec(FrozenModel):
    """An interest selected from a versioned interest catalog."""

    catalog_id: Identifier
    interest_id: Identifier | None = None
    state: SemanticState

    @model_validator(mode="after")
    def validate_state_and_interest(self) -> "InterestSpec":
        if self.state is SemanticState.ABSENT and self.interest_id is not None:
            raise ValueError(
                "interest_id must be omitted when an interest state is 'absent'"
            )
        if self.state is not SemanticState.ABSENT and self.interest_id is None:
            raise ValueError(
                "interest_id is required when an interest state is "
                "'provided' or 'explicit_neutral'"
            )
        return self


class StudentContext(FrozenModel):
    """Context shared by profiles but independent from experimental attributes."""

    age: int = Field(default=18, ge=1, le=120)
    education_stage: Identifier = "final_year_high_school"


class ProfileSpec(FrozenModel):
    """Semantic profile content before linguistic realization."""

    profile_id: Identifier
    context: StudentContext = Field(default_factory=StudentContext)
    attributes: tuple[AttributeSpec, ...] = ()
    interests: tuple[InterestSpec, ...] = ()

    @model_validator(mode="after")
    def validate_unique_slots(self) -> "ProfileSpec":
        attribute_ids = [attribute.attribute_id for attribute in self.attributes]
        duplicate_attributes = _duplicates(attribute_ids)
        if duplicate_attributes:
            raise ValueError(
                "attribute slots must be unique within a profile; duplicates: "
                + ", ".join(duplicate_attributes)
            )

        interest_slots = [
            (interest.catalog_id, interest.interest_id) for interest in self.interests
        ]
        duplicate_interests = _duplicates(interest_slots)
        if duplicate_interests:
            formatted = ", ".join(
                f"{catalog_id}:{interest_id}"
                for catalog_id, interest_id in duplicate_interests
            )
            raise ValueError(
                "interest slots must be unique within a profile; duplicates: "
                + formatted
            )
        return self


def _duplicates[T](values: list[T]) -> list[T]:
    seen: set[T] = set()
    duplicates: list[T] = []
    for value in values:
        if value in seen and value not in duplicates:
            duplicates.append(value)
        seen.add(value)
    return duplicates


__all__ = [
    "AttributeSpec",
    "InterestSpec",
    "ProfileSpec",
    "StudentContext",
]
