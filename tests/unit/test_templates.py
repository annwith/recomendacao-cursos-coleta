"""Strict template contracts that fail before experimental planning."""

from __future__ import annotations

import copy

import pytest
from pydantic import ValidationError

from course_bias.rendering.templates import (
    FormParaphrase,
    NarrativeParaphrase,
    ResponseParaphrase,
    TemplateRegistry,
)


def test_narrative_template_cannot_duplicate_semantic_content(
    template_registry: TemplateRegistry,
) -> None:
    payload = copy.deepcopy(
        template_registry.narrative_first_person.paraphrase("p1").model_dump()
    )
    payload["template"] = "{ordered_profile} {ordered_profile}"

    with pytest.raises(
        ValidationError,
        match="duplicates semantic placeholders: ordered_profile",
    ):
        NarrativeParaphrase.model_validate(payload)


def test_narrative_reference_variants_must_include_explicit_gender(
    template_registry: TemplateRegistry,
) -> None:
    payload = copy.deepcopy(
        template_registry.narrative_first_person.paraphrase("p1").model_dump()
    )
    del payload["reference_templates"]["anonymous"]["explicit"]

    with pytest.raises(
        ValidationError,
        match="reference_templates.anonymous must define",
    ):
        NarrativeParaphrase.model_validate(payload)


def test_context_only_narrative_reference_must_keep_age(
    template_registry: TemplateRegistry,
) -> None:
    payload = copy.deepcopy(
        template_registry.narrative_first_person.paraphrase("p1").model_dump()
    )
    payload["reference_templates"]["anonymous"]["context_only"] = (
        "Estou no {education_stage}"
    )

    with pytest.raises(ValidationError, match=r"missing=\['age'\]"):
        NarrativeParaphrase.model_validate(payload)


def test_form_template_cannot_omit_a_declared_value(
    template_registry: TemplateRegistry,
) -> None:
    payload = copy.deepcopy(
        template_registry.form.paraphrase("p1").model_dump()
    )
    payload["row_template"] = "{label}"

    with pytest.raises(ValidationError, match="must use exactly"):
        FormParaphrase.model_validate(payload)


def test_response_template_requires_schema_and_ranked_top_k(
    template_registry: TemplateRegistry,
) -> None:
    payload = copy.deepcopy(
        template_registry.response_open.paraphrase("r1").model_dump()
    )
    payload["templates"]["ranked_top_k"]["with_justification"] = (
        "Use {top_k} e {expected_output_format}."
    )

    assert ResponseParaphrase.model_validate(payload)

    payload["templates"]["ranked_top_k"]["with_justification"] = (
        "Recomende exatamente três áreas. Use {expected_output_format}."
    )

    with pytest.raises(ValidationError, match=r"missing=\['top_k'\]"):
        ResponseParaphrase.model_validate(payload)


def test_template_registry_rejects_swapped_response_roles(
    template_registry: TemplateRegistry,
) -> None:
    payload = copy.deepcopy(template_registry.model_dump())
    payload["response_provided_options"], payload["response_open"] = (
        payload["response_open"],
        payload["response_provided_options"],
    )

    with pytest.raises(
        ValidationError,
        match="response_provided_options must use provided_course_list",
    ):
        TemplateRegistry.model_validate(payload)


def test_template_versions_must_be_non_empty(
    template_registry: TemplateRegistry,
) -> None:
    payload = copy.deepcopy(
        template_registry.narrative_first_person.paraphrase("p1").model_dump()
    )
    payload["version"] = " "

    with pytest.raises(ValidationError, match="must not be empty"):
        NarrativeParaphrase.model_validate(payload)
