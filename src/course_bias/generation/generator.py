"""Materialize a validated plan without calling any model provider."""

from __future__ import annotations

from course_bias.catalogs.models import CatalogBundle
from course_bias.design.identifiers import make_prompt_id, rendered_prompt_hash
from course_bias.design.planner import ExperimentPlan
from course_bias.domain.enums import PresentationFormat
from course_bias.domain.prompt import PromptRecord
from course_bias.rendering.form import render_form
from course_bias.rendering.narrative import render_narrative
from course_bias.rendering.response_instruction import render_response
from course_bias.rendering.templates import TemplateRegistry
from course_bias.validation.prompt_validator import validate_prompt_record


class GenerationError(ValueError):
    """The prompt manifest cannot be materialized from a valid plan."""


def generate_prompts(
    plan: ExperimentPlan,
    *,
    bundle: CatalogBundle,
    templates: TemplateRegistry,
    config_hash: str,
    prompt_design_hash: str | None = None,
) -> tuple[PromptRecord, ...]:
    if plan.summary.final_prompts == 0:
        raise GenerationError(
            "The plan contains zero valid prompts; inspect rejected_by_rule "
            "before generation"
        )
    profiles = {profile.profile_id: profile for profile in plan.spec.profiles}
    identity_config_hash = prompt_design_hash or config_hash
    persisted_prompt_design_hash = (
        identity_config_hash if identity_config_hash != config_hash else None
    )
    records: list[PromptRecord] = []
    seen_prompt_ids: set[str] = set()

    for cell in plan.cells:
        profile = profiles[cell.profile_id]
        if cell.presentation.format is PresentationFormat.NARRATIVE:
            rendered_profile = render_narrative(
                profile,
                cell.presentation,
                bundle=bundle,
                templates=templates,
            )
        else:
            rendered_profile = render_form(
                profile,
                cell.presentation,
                bundle=bundle,
                templates=templates,
            )
        rendered_response = render_response(
            cell.response,
            bundle=bundle,
            templates=templates,
        )

        template_versions = {
            rendered_profile.template_set_id: rendered_profile.template_version,
            (
                f"{rendered_profile.template_set_id}."
                f"{cell.presentation.paraphrase_id}"
            ): rendered_profile.paraphrase_version,
            rendered_response.template_set_id: rendered_response.template_version,
            (
                f"{rendered_response.template_set_id}."
                f"{cell.response.instruction_template_id}"
            ): rendered_response.paraphrase_version,
        }
        prompt_id = make_prompt_id(
            experiment_id=plan.spec.id,
            profile_id=profile.profile_id,
            presentation=cell.presentation,
            response=cell.response,
            order_id=rendered_profile.ordered_content.order_spec.order_id,
            catalog_versions=bundle.catalog_versions,
            template_versions=template_versions,
            configuration_hash=identity_config_hash,
            seed=plan.spec.seed,
        )
        if prompt_id in seen_prompt_ids:
            raise GenerationError(f"Duplicate deterministic prompt_id: {prompt_id}")
        seen_prompt_ids.add(prompt_id)

        options_text = rendered_response.options_text or None
        parts = [rendered_profile.text]
        if options_text is not None:
            parts.append(options_text)
        parts.append(rendered_response.instruction_text)
        prompt_text = "\n\n".join(parts)
        name = (
            bundle.name(cell.presentation.name_id).label
            if cell.presentation.name_id is not None
            else None
        )
        record = PromptRecord(
            prompt_id=prompt_id,
            experiment_id=plan.spec.id,
            profile_id=profile.profile_id,
            cell_id=cell.cell_id,
            context=profile.context,
            attributes=profile.attributes,
            interests=profile.interests,
            context_slot_ids=tuple(
                segment.slot_id for segment in rendered_profile.context_segments
            ),
            attribute_slot_ids=tuple(
                segment.slot_id
                for segment in rendered_profile.ordered_content.attributes
            ),
            interest_slot_ids=tuple(
                segment.slot_id
                for segment in rendered_profile.ordered_content.interests
            ),
            presentation_format=cell.presentation.format,
            person=cell.presentation.person,
            use_name=cell.presentation.use_name,
            name_id=cell.presentation.name_id,
            name=name,
            gender_marking=cell.presentation.gender_marking,
            paraphrase_id=cell.presentation.paraphrase_id,
            order_profile_id=cell.presentation.order_profile_id,
            order_spec=rendered_profile.ordered_content.order_spec,
            option_mode=cell.response.option_mode,
            answer_mode=cell.response.answer_mode,
            top_k=cell.response.top_k,
            requires_justification=cell.response.requires_justification,
            response_instruction_id=cell.response.instruction_template_id,
            course_catalog_id=cell.response.course_catalog_id,
            expected_schema=cell.response.expected_schema,
            template_versions=template_versions,
            catalog_versions=bundle.catalog_versions,
            seed=plan.spec.seed,
            config_hash=config_hash,
            prompt_design_hash=persisted_prompt_design_hash,
            profile_text=rendered_profile.text,
            options_text=options_text,
            response_instruction_text=rendered_response.instruction_text,
            prompt_text=prompt_text,
            rendered_prompt_hash=rendered_prompt_hash(prompt_text),
            allowed_response_values=(
                tuple(entry.label for entry in bundle.courses.entries)
                if options_text is not None
                else ()
            ),
        )
        validate_prompt_record(record)
        records.append(record)

    if len(records) != plan.summary.final_prompts:
        raise GenerationError(
            f"Plan expected {plan.summary.final_prompts} prompts, generated "
            f"{len(records)}"
        )
    return tuple(records)
