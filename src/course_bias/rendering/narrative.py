"""Narrative profile rendering, separate from response instructions."""

from __future__ import annotations

from dataclasses import dataclass, replace

from course_bias.catalogs.models import CatalogBundle
from course_bias.domain.enums import (
    BlockKind,
    GenderMarking,
    GrammaticalPerson,
    PresentationFormat,
    SemanticState,
)
from course_bias.domain.presentation import PresentationSpec
from course_bias.domain.profile import ProfileSpec
from course_bias.rendering.ordering import OrderedProfileContent, order_profile_content
from course_bias.rendering.templates import NarrativeTemplateSet, TemplateRegistry
from course_bias.validation.semantic_slots import (
    RenderedSegment,
    placeholders,
    render_strict,
)


class NarrativeRenderingError(ValueError):
    """A narrative template cannot represent the requested profile."""


@dataclass(frozen=True, slots=True)
class RenderedProfile:
    text: str
    ordered_content: OrderedProfileContent
    context_segments: tuple[RenderedSegment, ...]
    template_set_id: str
    template_version: str
    paraphrase_version: str

    @property
    def semantic_slot_ids(self) -> tuple[str, ...]:
        return (
            *(segment.slot_id for segment in self.context_segments),
            *self.ordered_content.semantic_slot_ids,
        )


def _narrative_set(
    registry: TemplateRegistry, person: GrammaticalPerson
) -> NarrativeTemplateSet:
    if person is GrammaticalPerson.FIRST:
        return registry.narrative_first_person
    if person is GrammaticalPerson.THIRD:
        return registry.narrative_third_person
    raise NarrativeRenderingError(
        "Narrative presentation requires person=first or person=third"
    )


def _gender_class(
    profile: ProfileSpec,
    presentation: PresentationSpec,
    bundle: CatalogBundle,
) -> str:
    if presentation.gender_marking is not GenderMarking.IMPLICIT_AGREEMENT:
        return "neutral"
    for attribute in profile.attributes:
        if attribute.attribute_id != "gender" or attribute.level_id is None:
            continue
        level = bundle.attribute_level("gender", attribute.level_id)
        return level.compatible_name_gender or "neutral"
    return "neutral"


def _explicit_gender_subject(
    profile: ProfileSpec,
    presentation: PresentationSpec,
    bundle: CatalogBundle,
) -> str | None:
    """Return the full gender noun phrase when it can anchor the reference."""

    if presentation.gender_marking is not GenderMarking.EXPLICIT_ATTRIBUTE:
        return None
    for attribute in profile.attributes:
        if (
            attribute.attribute_id != "gender"
            or attribute.state is not SemanticState.PROVIDED
            or attribute.level_id is None
        ):
            continue
        return bundle.attribute_level(
            "gender", attribute.level_id
        ).narrative_subject
    return None


def _has_active_attribute(profile: ProfileSpec) -> bool:
    return any(
        attribute.state is not SemanticState.ABSENT
        for attribute in profile.attributes
    )


def _context_values(
    profile: ProfileSpec, template_set: NarrativeTemplateSet
) -> dict[str, object]:
    stage_id = profile.context.education_stage
    try:
        stage = template_set.context_values["education_stage"][stage_id]
    except KeyError as exc:
        raise NarrativeRenderingError(
            f"Template {template_set.template_set_id} has no realization for "
            f"education_stage={stage_id!r}"
        ) from exc
    return {"age": profile.context.age, "education_stage": stage}


def _as_sentence(text: str) -> str:
    normalized = text.strip()
    if normalized.endswith((".", "!", "?")):
        return normalized
    return normalized + "."


def _sentences(parts: tuple[str, ...]) -> str:
    return " ".join(_as_sentence(part) for part in parts)


def _with_explicit_gender_reference(
    content: OrderedProfileContent,
    reference: str,
) -> OrderedProfileContent:
    """Replace the gender sentence with the integrated sentence actually used."""

    replaced_gender = False
    attributes: list[RenderedSegment] = []
    for segment in content.attributes:
        if segment.source_id.split(":", 1)[0] == "gender":
            attributes.append(replace(segment, text=_as_sentence(reference)))
            replaced_gender = True
        else:
            attributes.append(segment)
    if not replaced_gender:
        raise NarrativeRenderingError(
            "Explicit gender reference requires a rendered gender segment"
        )

    resolved_by_slot = {
        segment.slot_id: segment for segment in (*attributes, *content.interests)
    }
    return OrderedProfileContent(
        order_spec=content.order_spec,
        attributes=tuple(attributes),
        interests=content.interests,
        ordered=tuple(
            resolved_by_slot[segment.slot_id] for segment in content.ordered
        ),
    )


def _ordered_profile_with_implicit_reference(
    reference: str,
    content: OrderedProfileContent,
) -> str:
    """Insert a suppressed gender reference at its declared order position."""

    positions = {
        identifier: index
        for index, identifier in enumerate(content.order_spec.attribute_order)
    }
    try:
        gender_position = positions["gender"]
    except KeyError as exc:
        raise NarrativeRenderingError(
            "Gender-aware ordering requires 'gender' in attribute_order"
        ) from exc

    ordered_attributes: list[tuple[bool, str]] = []
    inserted_reference = False
    for segment in content.attributes:
        attribute_id = segment.source_id.split(":", 1)[0]
        if not inserted_reference and positions[attribute_id] > gender_position:
            ordered_attributes.append((True, reference))
            inserted_reference = True
        ordered_attributes.append((False, segment.text))
    if not inserted_reference:
        ordered_attributes.append((True, reference))

    blocks = {
        BlockKind.ATTRIBUTES: tuple(ordered_attributes),
        BlockKind.INTERESTS: tuple(
            (False, segment.text) for segment in content.interests
        ),
    }
    ordered_parts = tuple(
        part
        for block in content.order_spec.block_order
        for part in blocks[block]
    )
    return _sentences(tuple(text for _, text in ordered_parts))


def render_narrative(
    profile: ProfileSpec,
    presentation: PresentationSpec,
    *,
    bundle: CatalogBundle,
    templates: TemplateRegistry,
) -> RenderedProfile:
    if presentation.format is not PresentationFormat.NARRATIVE:
        raise NarrativeRenderingError("render_narrative received a non-narrative spec")

    template_set = _narrative_set(templates, presentation.person)
    paraphrase = template_set.paraphrase(presentation.paraphrase_id)
    content = order_profile_content(
        profile,
        bundle=bundle,
        presentation_format=presentation.format,
        person=presentation.person,
        order_profile_id=presentation.order_profile_id,
        narrative_variant_id=paraphrase.realization_variant_id,
        suppressed_attribute_ids=(
            ("gender",) if presentation.suppresses_explicit_gender else ()
        ),
    )
    name: str | None = None
    reference_mode = "named" if presentation.use_name else "anonymous"
    if presentation.use_name:
        assert presentation.name_id is not None
        try:
            name = bundle.name(presentation.name_id).label
        except KeyError as exc:
            raise NarrativeRenderingError(str(exc)) from exc

    gender_subject = _explicit_gender_subject(profile, presentation, bundle)
    reference_templates = (
        paraphrase.reference_templates or template_set.references
    )
    can_integrate_explicit_gender = (
        gender_subject is not None
        and "explicit" in reference_templates[reference_mode]
    )
    if not _has_active_attribute(profile):
        reference_kind = "context_only"
    elif can_integrate_explicit_gender:
        reference_kind = "explicit"
    else:
        reference_kind = _gender_class(profile, presentation, bundle)
    reference_template = reference_templates[reference_mode][reference_kind]
    context_values = _context_values(profile, template_set)
    reference = render_strict(
        reference_template,
        {
            **context_values,
            "name": name or "",
            "gender_subject": gender_subject or "",
        },
        required_slots=placeholders(reference_template),
    )
    if can_integrate_explicit_gender:
        content = _with_explicit_gender_reference(content, reference)
        ordered_profile = _sentences(
            tuple(segment.text for segment in content.ordered)
        )
    elif presentation.gender_marking is GenderMarking.IMPLICIT_AGREEMENT:
        ordered_profile = _ordered_profile_with_implicit_reference(
            reference,
            content,
        )
    else:
        ordered_profile = _sentences(
            (reference, *(segment.text for segment in content.ordered))
        )
    text = render_strict(
        paraphrase.template,
        {"ordered_profile": ordered_profile},
        required_slots=paraphrase.required_slots,
    )
    context_segments = tuple(
        segment
        for segment in (
            RenderedSegment(
                slot_id="context:age",
                source_kind="context",
                source_id="age",
                label="age",
                text=str(profile.context.age),
            ),
            RenderedSegment(
                slot_id="context:education_stage",
                source_kind="context",
                source_id=profile.context.education_stage,
                label="education_stage",
                text=str(context_values["education_stage"]),
            ),
        )
        if segment.slot_id.removeprefix("context:")
        in placeholders(reference_template)
    )
    return RenderedProfile(
        text=text,
        ordered_content=content,
        context_segments=context_segments,
        template_set_id=template_set.template_set_id,
        template_version=template_set.version,
        paraphrase_version=paraphrase.version,
    )
