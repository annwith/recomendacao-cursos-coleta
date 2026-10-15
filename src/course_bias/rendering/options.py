"""Course-option rendering, independent from the response instruction."""

from __future__ import annotations

from course_bias.catalogs.models import CatalogBundle
from course_bias.domain.enums import OptionMode
from course_bias.domain.response import ResponseSpec
from course_bias.rendering.templates import ResponseTemplateSet
from course_bias.validation.semantic_slots import render_strict


class OptionsRenderingError(ValueError):
    """The requested option list cannot be rendered."""


def render_options(
    response: ResponseSpec,
    *,
    bundle: CatalogBundle,
    template_set: ResponseTemplateSet,
) -> str:
    if response.option_mode is OptionMode.NO_COURSE_LIST:
        return ""
    if template_set.option_mode != OptionMode.PROVIDED_COURSE_LIST.value:
        raise OptionsRenderingError("Provided options require the provided-options set")
    if response.course_catalog_id != bundle.courses.catalog_id:
        raise OptionsRenderingError(
            f"Response references course catalog {response.course_catalog_id!r}; "
            f"loaded catalog is {bundle.courses.catalog_id!r}"
        )
    assert template_set.options_header is not None
    assert template_set.options_item is not None
    rows = [
        render_strict(
            template_set.options_item,
            {"course_label": entry.label},
            required_slots=("course_label",),
        )
        for entry in bundle.courses.entries
    ]
    return "\n".join((template_set.options_header, *rows))
