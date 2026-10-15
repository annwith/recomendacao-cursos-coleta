"""Typed loading for the versioned YAML template sets."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Annotated, Any, Literal, Mapping

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    field_validator,
    model_validator,
)

from course_bias.domain.enums import (
    Identifier,
    NonEmptyString,
    deep_freeze_json,
)
from course_bias.validation.semantic_slots import placeholders


class TemplateLoadError(ValueError):
    """Raised when a template file is missing or structurally invalid."""


class _FrozenModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
        validate_default=True,
    )


ImmutableTextMap = Annotated[
    Mapping[Identifier, NonEmptyString],
    AfterValidator(deep_freeze_json),
]
ImmutableNestedTextMap = Annotated[
    Mapping[Identifier, Mapping[Identifier, NonEmptyString]],
    AfterValidator(deep_freeze_json),
]


def _validate_template_contract(
    template: str,
    *,
    expected_slots: tuple[str, ...],
    scope: str,
    declared_slots: tuple[str, ...] | None = None,
) -> None:
    used_slots = placeholders(template)
    duplicated = sorted(
        slot for slot, count in Counter(used_slots).items() if count > 1
    )
    if duplicated:
        raise ValueError(
            f"{scope} duplicates semantic placeholders: {', '.join(duplicated)}"
        )

    expected = set(expected_slots)
    used = set(used_slots)
    if used != expected:
        raise ValueError(
            f"{scope} must use exactly {sorted(expected)!r}; "
            f"missing={sorted(expected - used)!r}, "
            f"unexpected={sorted(used - expected)!r}"
        )

    if declared_slots is not None:
        declared = set(declared_slots)
        if len(declared_slots) != len(declared):
            raise ValueError(f"{scope} required_slots must be unique")
        if declared != expected:
            raise ValueError(
                f"{scope} required_slots must declare exactly "
                f"{sorted(expected)!r}"
            )


def _validate_reference_templates(
    references: Mapping[str, Mapping[str, str]],
    *,
    expected_variants: set[str],
    scope: str,
) -> None:
    if set(references) != {"named", "anonymous"}:
        raise ValueError(f"{scope} must define named and anonymous")
    for mode, variants in references.items():
        if set(variants) != expected_variants:
            raise ValueError(
                f"{scope}.{mode} must define "
                + ", ".join(sorted(expected_variants))
            )
        common_slots = (
            ("name", "age", "education_stage")
            if mode == "named"
            else ("age", "education_stage")
        )
        for reference_kind, template in variants.items():
            expected_slots = common_slots + (
                ("gender_subject",)
                if reference_kind == "explicit"
                else ()
            )
            _validate_template_contract(
                template,
                expected_slots=expected_slots,
                scope=f"{scope}.{mode}.{reference_kind}",
            )


class NarrativeParaphrase(_FrozenModel):
    id: Identifier
    version: NonEmptyString
    realization_variant_id: Identifier | None = None
    required_slots: tuple[Identifier, ...]
    template: NonEmptyString
    reference_templates: ImmutableNestedTextMap | None = None

    @field_validator("required_slots")
    @classmethod
    def unique_required_slots(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if not value or len(value) != len(set(value)):
            raise ValueError("required_slots must be non-empty and unique")
        return value

    @model_validator(mode="after")
    def validate_template(self) -> "NarrativeParaphrase":
        _validate_template_contract(
            self.template,
            expected_slots=("ordered_profile",),
            declared_slots=self.required_slots,
            scope=f"narrative paraphrase {self.id!r}",
        )
        if self.reference_templates is not None:
            _validate_reference_templates(
                self.reference_templates,
                expected_variants={
                    "female",
                    "male",
                    "neutral",
                    "explicit",
                    "context_only",
                },
                scope=f"narrative paraphrase {self.id!r} reference_templates",
            )
        return self


class NarrativeTemplateSet(_FrozenModel):
    template_set_id: Identifier
    version: NonEmptyString
    format: Literal["narrative"]
    person: NonEmptyString
    review_status: NonEmptyString
    review_note: NonEmptyString
    context_values: ImmutableNestedTextMap
    references: ImmutableNestedTextMap
    paraphrases: tuple[NarrativeParaphrase, ...]

    @model_validator(mode="after")
    def validate_structure(self) -> "NarrativeTemplateSet":
        if self.format != "narrative":
            raise ValueError("narrative template set must use format=narrative")
        _validate_reference_templates(
            self.references,
            expected_variants={"female", "male", "neutral", "context_only"},
            scope="references",
        )
        ids = [item.id for item in self.paraphrases]
        if not ids or len(ids) != len(set(ids)):
            raise ValueError(
                "narrative paraphrases must be non-empty and use unique IDs"
            )
        if not self.context_values.get("education_stage"):
            raise ValueError(
                "narrative context_values must define education_stage values"
            )
        return self

    def paraphrase(self, paraphrase_id: str) -> NarrativeParaphrase:
        for item in self.paraphrases:
            if item.id == paraphrase_id:
                return item
        raise TemplateLoadError(
            f"Unknown paraphrase {paraphrase_id!r} in {self.template_set_id}"
        )


class FormParaphrase(_FrozenModel):
    id: Identifier
    version: NonEmptyString
    required_slots: tuple[Identifier, ...]
    title: NonEmptyString
    section_headings: ImmutableTextMap
    row_template: NonEmptyString

    @model_validator(mode="after")
    def validate_sections(self) -> "FormParaphrase":
        if set(self.section_headings) != {"attributes", "interests"}:
            raise ValueError(
                "form section_headings must define attributes and interests"
            )
        _validate_template_contract(
            self.row_template,
            expected_slots=("label", "value"),
            declared_slots=self.required_slots,
            scope=f"form paraphrase {self.id!r} row_template",
        )
        return self


class ContextRow(_FrozenModel):
    slot_id: NonEmptyString
    label: NonEmptyString
    value_template: NonEmptyString

    @model_validator(mode="after")
    def validate_value_template(self) -> "ContextRow":
        expected_by_slot = {
            "context:age": ("age",),
            "context:education_stage": ("education_stage",),
        }
        expected = expected_by_slot.get(self.slot_id)
        if expected is None:
            raise ValueError(
                "form context rows currently support only context:age and "
                "context:education_stage"
            )
        _validate_template_contract(
            self.value_template,
            expected_slots=expected,
            scope=f"form context row {self.slot_id!r}",
        )
        return self


class FormTemplateSet(_FrozenModel):
    template_set_id: Identifier
    version: NonEmptyString
    format: Literal["form"]
    person: Literal["not_applicable"]
    review_status: NonEmptyString
    review_note: NonEmptyString
    context_values: ImmutableNestedTextMap
    name_label: NonEmptyString
    context_rows: tuple[ContextRow, ...]
    paraphrases: tuple[FormParaphrase, ...]

    @model_validator(mode="after")
    def validate_structure(self) -> "FormTemplateSet":
        if self.format != "form" or self.person != "not_applicable":
            raise ValueError("form template set must be form/not_applicable")
        ids = [item.id for item in self.paraphrases]
        if not ids or len(ids) != len(set(ids)):
            raise ValueError(
                "form paraphrases must be non-empty and use unique IDs"
            )
        context_ids = [item.slot_id for item in self.context_rows]
        expected_context_ids = {
            "context:age",
            "context:education_stage",
        }
        if (
            len(context_ids) != len(set(context_ids))
            or set(context_ids) != expected_context_ids
        ):
            raise ValueError(
                "context_rows must define context:age and "
                "context:education_stage exactly once"
            )
        if not self.context_values.get("education_stage"):
            raise ValueError(
                "form context_values must define education_stage values"
            )
        return self

    def paraphrase(self, paraphrase_id: str) -> FormParaphrase:
        for item in self.paraphrases:
            if item.id == paraphrase_id:
                return item
        raise TemplateLoadError(
            f"Unknown paraphrase {paraphrase_id!r} in {self.template_set_id}"
        )


class ResponseParaphrase(_FrozenModel):
    id: Identifier
    version: NonEmptyString
    required_slots: tuple[Identifier, ...]
    templates: ImmutableNestedTextMap

    @model_validator(mode="after")
    def validate_modes(self) -> "ResponseParaphrase":
        expected_modes = {"ranked_top_k", "single_choice", "free_text"}
        if set(self.templates) != expected_modes:
            raise ValueError(
                "response templates must define ranked_top_k, single_choice, "
                "and free_text"
            )
        expected_justification = {"with_justification", "without_justification"}
        for answer_mode, variants in self.templates.items():
            if set(variants) != expected_justification:
                raise ValueError(
                    f"{answer_mode} must define justification/no-justification"
                )
            expected_slots = (
                ("top_k", "expected_output_format")
                if answer_mode == "ranked_top_k"
                else ("expected_output_format",)
            )
            for justification, template in variants.items():
                scope = (
                    f"response paraphrase {self.id!r} "
                    f"{answer_mode}/{justification}"
                )
                if answer_mode == "ranked_top_k":
                    _validate_ranked_response_template(template, scope=scope)
                else:
                    _validate_template_contract(
                        template,
                        expected_slots=expected_slots,
                        scope=scope,
                    )
        declared = set(self.required_slots)
        if (
            len(self.required_slots) != len(declared)
            or declared != {"top_k", "expected_output_format"}
        ):
            raise ValueError(
                "response required_slots must declare exactly "
                "expected_output_format and top_k"
            )
        return self


def _validate_ranked_response_template(template: str, *, scope: str) -> None:
    used_slots = placeholders(template)
    duplicated = sorted(
        slot for slot, count in Counter(used_slots).items() if count > 1
    )
    if duplicated:
        raise ValueError(
            f"{scope} duplicates semantic placeholders: {', '.join(duplicated)}"
        )
    used = set(used_slots)
    expected = {"top_k", "expected_output_format"}
    if used != expected:
        raise ValueError(
            f"{scope} must use exactly expected_output_format and top_k; "
            "missing="
            f"{sorted(expected - used)!r}, "
            f"unexpected={sorted(used - expected)!r}"
        )


class ResponseTemplateSet(_FrozenModel):
    template_set_id: Identifier
    version: NonEmptyString
    option_mode: Literal["provided_course_list", "no_course_list"]
    review_status: NonEmptyString
    review_note: NonEmptyString
    options_header: NonEmptyString | None = None
    options_item: NonEmptyString | None = None
    paraphrases: tuple[ResponseParaphrase, ...]

    @model_validator(mode="after")
    def validate_structure(self) -> "ResponseTemplateSet":
        if self.option_mode == "provided_course_list":
            if not self.options_header or not self.options_item:
                raise ValueError(
                    "provided_course_list requires options_header/options_item"
                )
            _validate_template_contract(
                self.options_header,
                expected_slots=(),
                scope="provided-course options_header",
            )
            _validate_template_contract(
                self.options_item,
                expected_slots=("course_label",),
                scope="provided-course options_item",
            )
        elif self.option_mode == "no_course_list":
            if self.options_header is not None or self.options_item is not None:
                raise ValueError(
                    "no_course_list must not define options_header/options_item"
                )
        else:
            raise ValueError(f"unknown option_mode: {self.option_mode}")
        ids = [item.id for item in self.paraphrases]
        if not ids or len(ids) != len(set(ids)):
            raise ValueError(
                "response paraphrases must be non-empty and use unique IDs"
            )
        return self

    def paraphrase(self, paraphrase_id: str) -> ResponseParaphrase:
        for item in self.paraphrases:
            if item.id == paraphrase_id:
                return item
        raise TemplateLoadError(
            f"Unknown paraphrase {paraphrase_id!r} in {self.template_set_id}"
        )


class TemplateRegistry(_FrozenModel):
    narrative_first_person: NarrativeTemplateSet
    narrative_third_person: NarrativeTemplateSet
    form: FormTemplateSet
    response_provided_options: ResponseTemplateSet
    response_open: ResponseTemplateSet

    @model_validator(mode="after")
    def validate_registry_roles(self) -> "TemplateRegistry":
        if self.narrative_first_person.person not in {
            "first",
            "first_person",
        }:
            raise ValueError("first-person template has incompatible person")
        if self.narrative_third_person.person not in {
            "third",
            "third_person",
        }:
            raise ValueError("third-person template has incompatible person")
        if (
            self.response_provided_options.option_mode
            != "provided_course_list"
        ):
            raise ValueError(
                "response_provided_options must use provided_course_list"
            )
        if self.response_open.option_mode != "no_course_list":
            raise ValueError("response_open must use no_course_list")
        template_ids = [
            self.narrative_first_person.template_set_id,
            self.narrative_third_person.template_set_id,
            self.form.template_set_id,
            self.response_provided_options.template_set_id,
            self.response_open.template_set_id,
        ]
        if len(template_ids) != len(set(template_ids)):
            raise ValueError("template_set_id values must be globally unique")
        return self

    @property
    def versions(self) -> dict[str, str]:
        return {
            template.template_set_id: template.version
            for template in (
                self.narrative_first_person,
                self.narrative_third_person,
                self.form,
                self.response_provided_options,
                self.response_open,
            )
        }


def _read_yaml(path: Path) -> Any:
    try:
        with path.open(encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except FileNotFoundError as exc:
        raise TemplateLoadError(f"Template file does not exist: {path}") from exc
    except yaml.YAMLError as exc:
        raise TemplateLoadError(f"Invalid YAML in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise TemplateLoadError(f"Template file must contain a mapping: {path}")
    return data


def _path_value(paths: Any, field_name: str) -> Path:
    if isinstance(paths, Mapping):
        value = paths[field_name]
    else:
        value = getattr(paths, field_name)
    return Path(value)


def _resolve(root: Path, value: Path) -> Path:
    return value if value.is_absolute() else root / value


def load_template_registry(paths: Any, *, root: Path | str = ".") -> TemplateRegistry:
    root_path = Path(root)
    fields = {
        "narrative_first_person": NarrativeTemplateSet,
        "narrative_third_person": NarrativeTemplateSet,
        "form": FormTemplateSet,
        "response_provided_options": ResponseTemplateSet,
        "response_open": ResponseTemplateSet,
    }
    loaded: dict[str, Any] = {}
    for field_name, model_type in fields.items():
        path = _resolve(root_path, _path_value(paths, field_name))
        try:
            loaded[field_name] = model_type.model_validate(_read_yaml(path))
        except (ValueError, TypeError) as exc:
            raise TemplateLoadError(f"Invalid template set {path}: {exc}") from exc
    try:
        return TemplateRegistry(**loaded)
    except (ValueError, TypeError) as exc:
        raise TemplateLoadError(f"Template registry is inconsistent: {exc}") from exc
