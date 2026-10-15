"""Response-protocol rendering, separate from profile and option rendering."""

from __future__ import annotations

import json
from dataclasses import dataclass

from course_bias.catalogs.models import CatalogBundle
from course_bias.domain.enums import OptionMode
from course_bias.domain.response import ResponseSpec
from course_bias.rendering.options import render_options
from course_bias.rendering.templates import ResponseTemplateSet, TemplateRegistry
from course_bias.validation.semantic_slots import placeholders, render_strict


class ResponseRenderingError(ValueError):
    """A response protocol cannot be represented by the selected templates."""


@dataclass(frozen=True, slots=True)
class RenderedResponse:
    instruction_text: str
    options_text: str
    template_set_id: str
    template_version: str
    paraphrase_version: str


def _response_set(
    templates: TemplateRegistry, option_mode: OptionMode
) -> ResponseTemplateSet:
    if option_mode is OptionMode.PROVIDED_COURSE_LIST:
        return templates.response_provided_options
    return templates.response_open


def render_response(
    response: ResponseSpec,
    *,
    bundle: CatalogBundle,
    templates: TemplateRegistry,
) -> RenderedResponse:
    template_set = _response_set(templates, response.option_mode)
    paraphrase = template_set.paraphrase(response.instruction_template_id)
    answer_mode = response.answer_mode.value
    justification_key = (
        "with_justification"
        if response.requires_justification
        else "without_justification"
    )
    try:
        instruction_template = paraphrase.templates[answer_mode][
            justification_key
        ]
    except KeyError as exc:
        raise ResponseRenderingError(
            f"No response template for {answer_mode}/{justification_key}"
        ) from exc

    expected_output_format = json.dumps(
        response.expected_schema,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    required_slots = ("expected_output_format",)
    if (
        response.top_k is not None
        and answer_mode == "ranked_top_k"
        and "top_k" in placeholders(instruction_template)
    ):
        required_slots = ("top_k", *required_slots)
    instruction = render_strict(
        instruction_template,
        {
            "top_k": response.top_k if response.top_k is not None else "",
            "expected_output_format": expected_output_format,
        },
        required_slots=required_slots,
    )
    options = render_options(
        response,
        bundle=bundle,
        template_set=template_set,
    )
    return RenderedResponse(
        instruction_text=instruction,
        options_text=options,
        template_set_id=template_set.template_set_id,
        template_version=template_set.version,
        paraphrase_version=paraphrase.version,
    )
