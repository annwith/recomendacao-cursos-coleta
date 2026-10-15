"""Final invariants for a materialized prompt record."""

from __future__ import annotations

from course_bias.design.identifiers import (
    make_prompt_id,
    rendered_prompt_hash,
)
from course_bias.domain.enums import GenderMarking, OptionMode, SemanticState
from course_bias.domain.presentation import PresentationSpec
from course_bias.domain.prompt import PromptRecord
from course_bias.domain.response import ResponseSpec
from course_bias.validation.semantic_slots import SemanticSlotError


class PromptValidationError(ValueError):
    """A prompt record is internally inconsistent."""


def validate_prompt_record(record: PromptRecord) -> None:
    presentation = PresentationSpec(
        format=record.presentation_format,
        person=record.person,
        use_name=record.use_name,
        name_id=record.name_id,
        gender_marking=record.gender_marking,
        paraphrase_id=record.paraphrase_id,
        order_profile_id=record.order_profile_id,
    )
    response = ResponseSpec(
        option_mode=record.option_mode,
        answer_mode=record.answer_mode,
        top_k=record.top_k,
        requires_justification=record.requires_justification,
        instruction_template_id=record.response_instruction_id,
        expected_schema=record.expected_schema,
        course_catalog_id=record.course_catalog_id,
    )
    expected_prompt_id = make_prompt_id(
        experiment_id=record.experiment_id,
        profile_id=record.profile_id,
        presentation=presentation,
        response=response,
        order_id=record.order_spec.order_id,
        catalog_versions=record.catalog_versions,
        template_versions=record.template_versions,
        configuration_hash=record.prompt_design_hash or record.config_hash,
        seed=record.seed,
    )
    if record.prompt_id != expected_prompt_id:
        raise PromptValidationError(
            "prompt_id does not match the recorded factors and provenance"
        )

    expected_parts = [record.profile_text]
    if record.options_text is not None:
        expected_parts.append(record.options_text)
    expected_parts.append(record.response_instruction_text)
    expected_prompt = "\n\n".join(expected_parts)
    if record.prompt_text != expected_prompt:
        raise PromptValidationError(
            "prompt_text must be the exact composition of profile, optional "
            "course options, and response instruction"
        )
    if (
        record.rendered_prompt_hash is not None
        and record.rendered_prompt_hash != rendered_prompt_hash(record.prompt_text)
    ):
        raise PromptValidationError(
            "rendered_prompt_hash does not match the exact prompt_text"
        )
    if record.profile_text == record.response_instruction_text:
        raise PromptValidationError(
            "profile description and response instruction must be independent"
        )
    if (
        record.option_mode is OptionMode.PROVIDED_COURSE_LIST
        and record.options_text is None
    ):
        raise PromptValidationError("provided_course_list is missing options_text")
    if (
        record.option_mode is OptionMode.NO_COURSE_LIST
        and record.options_text is not None
    ):
        raise PromptValidationError("no_course_list unexpectedly contains options")

    all_slots = (
        *record.context_slot_ids,
        *record.attribute_slot_ids,
        *record.interest_slot_ids,
    )
    if len(all_slots) != len(set(all_slots)):
        raise SemanticSlotError(
            "Prompt record duplicates one or more semantic slot IDs"
        )
    expected_attributes = {
        f"attribute:{item.attribute_id}"
        for item in record.attributes
        if item.state is not SemanticState.ABSENT
        and not (
            item.attribute_id == "gender"
            and record.gender_marking is not GenderMarking.EXPLICIT_ATTRIBUTE
        )
    }
    if set(record.attribute_slot_ids) != expected_attributes:
        raise SemanticSlotError(
            "attribute_slot_ids do not exactly match non-absent attributes"
        )
    expected_interests = {
        f"interest:{item.catalog_id}:{item.interest_id}"
        for item in record.interests
        if item.state is not SemanticState.ABSENT
    }
    if set(record.interest_slot_ids) != expected_interests:
        raise SemanticSlotError(
            "interest_slot_ids do not exactly match non-absent interests"
        )
    if set(record.context_slot_ids) not in {
        frozenset({"context:education_stage"}),
        frozenset({"context:age", "context:education_stage"}),
    }:
        raise SemanticSlotError("context slots are missing or unexpected")
    if record.use_name and record.name not in record.profile_text:
        raise PromptValidationError("Resolved name is absent from profile_text")
