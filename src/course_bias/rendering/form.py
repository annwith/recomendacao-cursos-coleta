"""Pure form rendering with no grammatical-person branching."""

from __future__ import annotations

from course_bias.catalogs.models import CatalogBundle
from course_bias.domain.enums import PresentationFormat
from course_bias.domain.presentation import PresentationSpec
from course_bias.domain.profile import ProfileSpec
from course_bias.rendering.narrative import RenderedProfile
from course_bias.rendering.ordering import order_profile_content
from course_bias.rendering.templates import TemplateRegistry
from course_bias.validation.semantic_slots import RenderedSegment, render_strict


class FormRenderingError(ValueError):
    """A form template cannot represent the requested profile."""


def render_form(
    profile: ProfileSpec,
    presentation: PresentationSpec,
    *,
    bundle: CatalogBundle,
    templates: TemplateRegistry,
) -> RenderedProfile:
    if presentation.format is not PresentationFormat.FORM:
        raise FormRenderingError("render_form received a non-form spec")

    template_set = templates.form
    paraphrase = template_set.paraphrase(presentation.paraphrase_id)
    content = order_profile_content(
        profile,
        bundle=bundle,
        presentation_format=presentation.format,
        person=presentation.person,
        order_profile_id=presentation.order_profile_id,
        suppressed_attribute_ids=(
            ("gender",) if presentation.suppresses_explicit_gender else ()
        ),
    )
    try:
        stage = template_set.context_values["education_stage"][
            profile.context.education_stage
        ]
    except KeyError as exc:
        raise FormRenderingError(
            f"Form template has no realization for education_stage="
            f"{profile.context.education_stage!r}"
        ) from exc

    context_raw = {
        "age": profile.context.age,
        "education_stage": stage,
    }
    context_segments: list[RenderedSegment] = []
    context_lines: list[str] = []
    name_lines: list[str] = []
    if presentation.use_name:
        assert presentation.name_id is not None
        try:
            resolved_name = bundle.name(presentation.name_id).label
        except KeyError as exc:
            raise FormRenderingError(str(exc)) from exc
        name_lines.append(
            render_strict(
                paraphrase.row_template,
                {"label": template_set.name_label, "value": resolved_name},
                required_slots=paraphrase.required_slots,
            )
        )
    for row in template_set.context_rows:
        context_key = row.slot_id.removeprefix("context:")
        value = render_strict(
            row.value_template,
            context_raw,
            required_slots=(context_key,),
        )
        context_segments.append(
            RenderedSegment(
                slot_id=row.slot_id,
                source_kind="context",
                source_id=row.slot_id.removeprefix("context:"),
                label=row.label,
                text=value,
            )
        )
        context_lines.append(
            render_strict(
                paraphrase.row_template,
                {"label": row.label, "value": value},
                required_slots=paraphrase.required_slots,
            )
        )

    blocks = {
        "attributes": content.attributes,
        "interests": content.interests,
    }
    sections: list[str] = [
        paraphrase.title,
        *name_lines,
        *context_lines,
    ]
    described_interest_catalogs: set[str] = set()
    for block in content.order_spec.block_order:
        block_id = block.value
        segments = blocks[block_id]
        if not segments:
            continue
        sections.append(paraphrase.section_headings[block_id])
        for segment in segments:
            if block_id == "interests":
                catalog_id = segment.source_id.split(":", 1)[0]
                catalog = bundle.interest_catalog(catalog_id)
                if (
                    catalog.form_description is not None
                    and catalog_id not in described_interest_catalogs
                ):
                    sections.append(catalog.form_description)
                    described_interest_catalogs.add(catalog_id)
            sections.append(
                render_strict(
                    paraphrase.row_template,
                    {"label": segment.label, "value": segment.text},
                    required_slots=paraphrase.required_slots,
                )
            )
    text = "\n".join(sections)
    if not text.strip():
        raise FormRenderingError("Form rendered an empty profile")
    return RenderedProfile(
        text=text,
        ordered_content=content,
        context_segments=tuple(context_segments),
        template_set_id=template_set.template_set_id,
        template_version=template_set.version,
        paraphrase_version=paraphrase.version,
    )
