"""Linguistic realization and deterministic ordering specifications."""

from __future__ import annotations

from pydantic import model_validator

from .enums import (
    BlockKind,
    FrozenModel,
    GenderMarking,
    GrammaticalPerson,
    Identifier,
    PresentationFormat,
)


class NameCondition(FrozenModel):
    """Whether and which catalogued name should be used."""

    use_name: bool = False
    name_id: Identifier | None = None

    @model_validator(mode="after")
    def validate_name_selection(self) -> "NameCondition":
        _validate_name_fields(self.use_name, self.name_id)
        return self


class OrderSpec(FrozenModel):
    """Explicit order for both semantic blocks and their contents."""

    order_id: Identifier
    attribute_order: tuple[Identifier, ...] = ()
    interest_order: tuple[Identifier, ...] = ()
    block_order: tuple[BlockKind, BlockKind] = (
        BlockKind.ATTRIBUTES,
        BlockKind.INTERESTS,
    )

    @model_validator(mode="after")
    def validate_orders(self) -> "OrderSpec":
        duplicate_attributes = _duplicates(self.attribute_order)
        if duplicate_attributes:
            raise ValueError(
                "attribute_order must not contain duplicate slot IDs: "
                + ", ".join(duplicate_attributes)
            )

        duplicate_interests = _duplicates(self.interest_order)
        if duplicate_interests:
            raise ValueError(
                "interest_order must not contain duplicate slot IDs: "
                + ", ".join(duplicate_interests)
            )

        expected_blocks = {BlockKind.ATTRIBUTES, BlockKind.INTERESTS}
        if len(self.block_order) != 2 or set(self.block_order) != expected_blocks:
            raise ValueError(
                "block_order must contain exactly 'attributes' and 'interests', "
                "once each"
            )
        return self


class PresentationSpec(FrozenModel):
    """Factors that control how one semantic profile is rendered."""

    format: PresentationFormat
    person: GrammaticalPerson
    use_name: bool = False
    name_id: Identifier | None = None
    gender_marking: GenderMarking = GenderMarking.EXPLICIT_ATTRIBUTE
    paraphrase_id: Identifier
    order_profile_id: Identifier

    @model_validator(mode="after")
    def validate_name_selection(self) -> "PresentationSpec":
        _validate_name_fields(self.use_name, self.name_id)
        return self

    @property
    def suppresses_explicit_gender(self) -> bool:
        """Return whether gender is latent rather than rendered as an attribute."""

        return self.gender_marking is not GenderMarking.EXPLICIT_ATTRIBUTE

    @property
    def name_condition(self) -> NameCondition:
        """Return the normalized name factor without duplicating configuration."""

        return NameCondition(use_name=self.use_name, name_id=self.name_id)


def _validate_name_fields(use_name: bool, name_id: str | None) -> None:
    if use_name and name_id is None:
        raise ValueError("name_id is required when use_name is true")
    if not use_name and name_id is not None:
        raise ValueError("name_id must be omitted when use_name is false")


def _duplicates(values: tuple[str, ...]) -> list[str]:
    seen: set[str] = set()
    duplicates: list[str] = []
    for value in values:
        if value in seen and value not in duplicates:
            duplicates.append(value)
        seen.add(value)
    return duplicates


__all__ = [
    "NameCondition",
    "OrderSpec",
    "PresentationSpec",
]
