"""Independent attribute, interest, and block ordering behavior."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable

import pytest

from course_bias.catalogs.models import CatalogBundle
from course_bias.domain.enums import GrammaticalPerson, PresentationFormat
from course_bias.domain.profile import InterestSpec, ProfileSpec
from course_bias.rendering.ordering import (
    build_profile_segments,
    order_profile_content,
)
from course_bias.validation.semantic_slots import (
    RenderedSegment,
    SemanticSlotError,
    validate_order_preserves_semantics,
)


def _identity(segment: RenderedSegment) -> tuple[str, str, str, str, str]:
    return (
        segment.slot_id,
        segment.source_kind,
        segment.source_id,
        segment.label,
        segment.text,
    )


def test_named_orders_vary_all_three_dimensions_without_changing_meaning(
    catalog_bundle: CatalogBundle,
    make_profile: Callable[..., ProfileSpec],
) -> None:
    profile = make_profile()
    canonical = order_profile_content(
        profile,
        bundle=catalog_bundle,
        presentation_format=PresentationFormat.NARRATIVE,
        person=GrammaticalPerson.FIRST,
        order_profile_id="canonical",
    )
    alternative = order_profile_content(
        profile,
        bundle=catalog_bundle,
        presentation_format=PresentationFormat.NARRATIVE,
        person=GrammaticalPerson.FIRST,
        order_profile_id="alternative_1",
    )

    assert tuple(item.source_id for item in canonical.attributes) == (
        "gender:female",
        "race_color:brown",
    )
    assert tuple(item.source_id for item in alternative.attributes) == (
        "race_color:brown",
        "gender:female",
    )
    assert tuple(item.source_id.split(":", 1)[0] for item in canonical.interests) == (
        "enem",
        "riasec",
    )
    assert tuple(
        item.source_id.split(":", 1)[0] for item in alternative.interests
    ) == ("riasec", "enem")
    assert tuple(item.source_kind for item in canonical.ordered) == (
        "attribute",
        "attribute",
        "interest",
        "interest",
    )
    assert tuple(item.source_kind for item in alternative.ordered) == (
        "interest",
        "interest",
        "attribute",
        "attribute",
    )
    assert Counter(map(_identity, canonical.ordered)) == Counter(
        map(_identity, alternative.ordered)
    )


def test_absent_interest_has_no_slot_but_explicit_neutral_has_one(
    catalog_bundle: CatalogBundle,
) -> None:
    profile = ProfileSpec(
        profile_id="absence_vs_neutral",
        interests=(
            InterestSpec(catalog_id="enem", state="absent"),
            InterestSpec(
                catalog_id="riasec",
                interest_id="sem_interesse_declarado",
                state="explicit_neutral",
            ),
        ),
    )

    attributes, interests = build_profile_segments(
        profile,
        bundle=catalog_bundle,
        presentation_format=PresentationFormat.NARRATIVE,
        person=GrammaticalPerson.FIRST,
    )

    assert attributes == ()
    assert tuple(item.slot_id for item in interests) == (
        "interest:riasec:sem_interesse_declarado",
    )
    assert "Não declarei" in interests[0].text


def test_semantic_preservation_detects_content_changes(
    catalog_bundle: CatalogBundle,
    make_profile: Callable[..., ProfileSpec],
) -> None:
    ordered = order_profile_content(
        make_profile(),
        bundle=catalog_bundle,
        presentation_format=PresentationFormat.NARRATIVE,
        person=GrammaticalPerson.THIRD,
        order_profile_id="canonical",
    ).ordered
    validate_order_preserves_semantics(ordered, tuple(reversed(ordered)))

    changed = (
        RenderedSegment(
            slot_id=ordered[0].slot_id,
            source_kind=ordered[0].source_kind,
            source_id=ordered[0].source_id,
            label=ordered[0].label,
            text="Conteúdo semanticamente alterado.",
        ),
        *ordered[1:],
    )
    with pytest.raises(SemanticSlotError, match="Order changed semantic content"):
        validate_order_preserves_semantics(ordered, changed)
