"""Render semantic values into traceable segments and order them explicitly."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from course_bias.catalogs.models import CatalogBundle, Realizations
from course_bias.domain.enums import (
    BlockKind,
    GrammaticalPerson,
    PresentationFormat,
    SemanticState,
)
from course_bias.domain.presentation import OrderSpec
from course_bias.domain.profile import ProfileSpec
from course_bias.validation.semantic_slots import (
    RenderedSegment,
    validate_order_preserves_semantics,
    validate_semantic_slots,
)


class OrderingError(ValueError):
    """An order profile cannot order the selected semantic content."""


@dataclass(frozen=True, slots=True)
class OrderedProfileContent:
    order_spec: OrderSpec
    attributes: tuple[RenderedSegment, ...]
    interests: tuple[RenderedSegment, ...]
    ordered: tuple[RenderedSegment, ...]

    @property
    def semantic_slot_ids(self) -> tuple[str, ...]:
        return tuple(segment.slot_id for segment in self.ordered)


def resolve_order_spec(bundle: CatalogBundle, order_profile_id: str) -> OrderSpec:
    source = bundle.order_profile(order_profile_id)
    return OrderSpec(
        order_id=source.id,
        attribute_order=source.attribute_order,
        interest_order=source.interest_order,
        block_order=source.block_order,
    )


def _realization_text(
    realizations: Realizations,
    presentation_format: PresentationFormat,
    person: GrammaticalPerson,
    narrative_variant_id: str | None = None,
) -> str:
    if presentation_format is PresentationFormat.FORM:
        return realizations.form
    if person is GrammaticalPerson.FIRST:
        return realizations.narrative_text(
            person="first_person",
            variant_id=narrative_variant_id,
        )
    if person is GrammaticalPerson.THIRD:
        return realizations.narrative_text(
            person="third_person",
            variant_id=narrative_variant_id,
        )
    raise OrderingError(
        "Narrative content cannot be realized with person=not_applicable"
    )


def _state_value(value: object) -> str:
    return value.value if hasattr(value, "value") else str(value)


def build_profile_segments(
    profile: ProfileSpec,
    *,
    bundle: CatalogBundle,
    presentation_format: PresentationFormat,
    person: GrammaticalPerson,
    narrative_variant_id: str | None = None,
    suppressed_attribute_ids: Iterable[str] = (),
) -> tuple[tuple[RenderedSegment, ...], tuple[RenderedSegment, ...]]:
    suppressed_attributes = set(suppressed_attribute_ids)
    attributes: list[RenderedSegment] = []
    for attribute in profile.attributes:
        if attribute.state is SemanticState.ABSENT:
            continue
        if attribute.attribute_id in suppressed_attributes:
            continue
        assert attribute.level_id is not None
        try:
            definition = bundle.attribute(attribute.attribute_id)
            level = bundle.attribute_level(attribute.attribute_id, attribute.level_id)
        except KeyError as exc:
            raise OrderingError(str(exc)) from exc
        if _state_value(attribute.state) != _state_value(level.semantic_state):
            raise OrderingError(
                f"Attribute {attribute.attribute_id!r} declares state "
                f"{attribute.state.value!r}, but level {level.id!r} is "
                f"{level.semantic_state!r}"
            )
        text = _realization_text(
            level.realizations,
            presentation_format,
            person,
            narrative_variant_id,
        )
        attributes.append(
            RenderedSegment(
                slot_id=f"attribute:{attribute.attribute_id}",
                source_kind="attribute",
                source_id=f"{attribute.attribute_id}:{level.id}",
                label=definition.label,
                text=text,
            )
        )

    interests: list[RenderedSegment] = []
    for interest in profile.interests:
        if interest.state is SemanticState.ABSENT:
            continue
        assert interest.interest_id is not None
        try:
            catalog = bundle.interest_catalog(interest.catalog_id)
            entry = bundle.interest_entry(
                interest.catalog_id, interest.interest_id
            )
        except KeyError as exc:
            raise OrderingError(str(exc)) from exc
        if _state_value(interest.state) != _state_value(entry.semantic_state):
            raise OrderingError(
                f"Interest {interest.catalog_id}:{interest.interest_id} declares "
                f"state {interest.state.value!r}, but its catalog entry is "
                f"{entry.semantic_state!r}"
            )
        text = _realization_text(
            entry.realizations,
            presentation_format,
            person,
            narrative_variant_id,
        )
        interests.append(
            RenderedSegment(
                slot_id=(
                    f"interest:{interest.catalog_id}:{interest.interest_id}"
                ),
                source_kind="interest",
                source_id=f"{interest.catalog_id}:{entry.id}",
                label=catalog.label,
                text=text,
            )
        )

    expected = [
        *(segment.slot_id for segment in attributes),
        *(segment.slot_id for segment in interests),
    ]
    validate_semantic_slots(expected, (*attributes, *interests))
    return tuple(attributes), tuple(interests)


def _sort_segments(
    segments: Iterable[RenderedSegment],
    explicit_order: tuple[str, ...],
    *,
    kind: str,
) -> tuple[RenderedSegment, ...]:
    position = {identifier: index for index, identifier in enumerate(explicit_order)}
    missing: set[str] = set()
    sortable: list[tuple[int, str, RenderedSegment]] = []
    for segment in segments:
        if kind == "attribute":
            category = segment.source_id.split(":", 1)[0]
        else:
            category = segment.source_id.split(":", 1)[0]
        if category not in position:
            missing.add(category)
            continue
        sortable.append((position[category], segment.source_id, segment))
    if missing:
        raise OrderingError(
            f"Order profile does not position {kind} categories: {sorted(missing)}"
        )
    sortable.sort(key=lambda item: (item[0], item[1]))
    return tuple(item[2] for item in sortable)


def order_profile_content(
    profile: ProfileSpec,
    *,
    bundle: CatalogBundle,
    presentation_format: PresentationFormat,
    person: GrammaticalPerson,
    order_profile_id: str,
    narrative_variant_id: str | None = None,
    suppressed_attribute_ids: Iterable[str] = (),
) -> OrderedProfileContent:
    order_spec = resolve_order_spec(bundle, order_profile_id)
    attributes, interests = build_profile_segments(
        profile,
        bundle=bundle,
        presentation_format=presentation_format,
        person=person,
        narrative_variant_id=narrative_variant_id,
        suppressed_attribute_ids=suppressed_attribute_ids,
    )
    ordered_attributes = _sort_segments(
        attributes, order_spec.attribute_order, kind="attribute"
    )
    ordered_interests = _sort_segments(
        interests, order_spec.interest_order, kind="interest"
    )
    blocks = {
        BlockKind.ATTRIBUTES: ordered_attributes,
        BlockKind.INTERESTS: ordered_interests,
    }
    ordered = tuple(
        segment
        for block in order_spec.block_order
        for segment in blocks[block]
    )
    validate_order_preserves_semantics((*attributes, *interests), ordered)
    return OrderedProfileContent(
        order_spec=order_spec,
        attributes=ordered_attributes,
        interests=ordered_interests,
        ordered=ordered,
    )
