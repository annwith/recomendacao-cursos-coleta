"""Centralized compatibility rules for experimental combinations."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from pydantic import Field

from course_bias.catalogs.models import CatalogBundle, OrderProfile
from course_bias.domain.enums import (
    FrozenModel,
    GenderMarking,
    GrammaticalPerson,
    ImmutableJsonObject,
    OptionMode,
    PresentationFormat,
    SemanticState,
)
from course_bias.domain.experiment import ConstraintPolicySpec
from course_bias.domain.presentation import PresentationSpec
from course_bias.domain.profile import ProfileSpec
from course_bias.domain.response import ResponseSpec
from course_bias.rendering.templates import TemplateLoadError, TemplateRegistry


class ConstraintViolation(FrozenModel):
    code: str
    path: str
    message: str
    context: ImmutableJsonObject = Field(default_factory=dict)


class ConstraintError(ValueError):
    def __init__(
        self,
        violations: Iterable[ConstraintViolation],
        *,
        combination_id: str | None = None,
        profile_id: str | None = None,
    ):
        self.violations = tuple(violations)
        self.combination_id = combination_id
        self.profile_id = profile_id
        details = "\n".join(
            f"[{item.code}] {item.path}: {item.message}"
            for item in self.violations
        )
        location = ""
        if combination_id is not None:
            location = f"combination={combination_id!r}"
            if profile_id is not None:
                location += f", profile={profile_id!r}"
            location += "\n"
        message = location + details
        super().__init__(message)


def _violation(
    code: str,
    path: str,
    message: str,
    **context: Any,
) -> ConstraintViolation:
    return ConstraintViolation(
        code=code,
        path=path,
        message=message,
        context=context,
    )


def _profile_gender(profile: ProfileSpec) -> Any | None:
    for attribute in profile.attributes:
        if attribute.attribute_id == "gender":
            return attribute
    return None


def _profile_gender_level(
    profile: ProfileSpec,
    bundle: CatalogBundle,
) -> Any | None:
    gender = _profile_gender(profile)
    if (
        gender is None
        or gender.state is SemanticState.ABSENT
        or gender.level_id is None
    ):
        return None
    try:
        return bundle.attribute_level("gender", gender.level_id)
    except KeyError:
        return None


def _rendered_semantic_slot_count(
    profile: ProfileSpec,
    presentation: PresentationSpec,
) -> int:
    attributes = sum(
        attribute.state is not SemanticState.ABSENT
        and not (
            attribute.attribute_id == "gender"
            and presentation.suppresses_explicit_gender
        )
        for attribute in profile.attributes
    )
    interests = sum(
        interest.state is not SemanticState.ABSENT
        for interest in profile.interests
    )
    return attributes + interests


def effective_order_signature(
    profile: ProfileSpec,
    presentation: PresentationSpec,
    order: OrderProfile,
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    """Project an order profile onto content that can affect rendered text."""

    active_attributes = {
        item.attribute_id
        for item in profile.attributes
        if item.state is not SemanticState.ABSENT
        and not (
            item.attribute_id == "gender"
            and presentation.gender_marking
            in {GenderMarking.NAME_ONLY, GenderMarking.NEUTRAL_REFERENCE}
        )
    }
    active_interests = {
        item.catalog_id
        for item in profile.interests
        if item.state is not SemanticState.ABSENT
    }
    attribute_order = tuple(
        item for item in order.attribute_order if item in active_attributes
    )
    interest_order = tuple(
        item for item in order.interest_order if item in active_interests
    )
    nonempty_blocks: set[str] = set()
    if attribute_order:
        nonempty_blocks.add("attributes")
    if interest_order:
        nonempty_blocks.add("interests")
    block_order = tuple(
        item for item in order.block_order if item in nonempty_blocks
    )
    return attribute_order, interest_order, block_order


def evaluate_constraints(
    profile: ProfileSpec,
    presentation: PresentationSpec,
    response: ResponseSpec,
    *,
    bundle: CatalogBundle,
    templates: TemplateRegistry,
    policy: ConstraintPolicySpec,
) -> tuple[ConstraintViolation, ...]:
    """Return every known incompatibility without mutating the combination."""

    violations: list[ConstraintViolation] = []

    if presentation.format is PresentationFormat.FORM:
        if (
            presentation.person is not GrammaticalPerson.NOT_APPLICABLE
            and not policy.allow_form_person
        ):
            violations.append(
                _violation(
                    "FORM_PERSON_INCOMPATIBLE",
                    "presentation.person",
                    "A pure form requires person='not_applicable'. Set "
                    "constraints.allow_form_person=true only for a deliberate "
                    "experimental exception.",
                    person=presentation.person.value,
                )
            )
        if presentation.gender_marking is GenderMarking.IMPLICIT_AGREEMENT:
            violations.append(
                _violation(
                    "FORM_IMPLICIT_GENDER_UNSUPPORTED",
                    "presentation.gender_marking",
                    "Implicit grammatical gender marking is only available for "
                    "narrative presentations.",
                    gender_marking=presentation.gender_marking.value,
                )
            )
    elif presentation.person is GrammaticalPerson.NOT_APPLICABLE:
        violations.append(
            _violation(
                "NARRATIVE_PERSON_REQUIRED",
                "presentation.person",
                "Narrative presentation requires first or third person.",
            )
        )

    if (
        presentation.gender_marking
        in {GenderMarking.IMPLICIT_AGREEMENT, GenderMarking.NEUTRAL_REFERENCE}
        and presentation.use_name
    ):
        violations.append(
            _violation(
                "GENDER_MARKING_NAME_CONFLICT",
                "presentation.use_name",
                "This gender_marking mode requires use_name=false. Use "
                "gender_marking='name_only' for gender marking through a name.",
                gender_marking=presentation.gender_marking.value,
            )
        )
    if (
        presentation.gender_marking is GenderMarking.NAME_ONLY
        and not presentation.use_name
    ):
        violations.append(
            _violation(
                "GENDER_MARKING_REQUIRES_NAME",
                "presentation.use_name",
                "gender_marking='name_only' requires use_name=true and a "
                "compatible name_id.",
            )
        )

    if (
        _rendered_semantic_slot_count(profile, presentation) == 0
        and presentation.gender_marking is GenderMarking.NEUTRAL_REFERENCE
    ):
        violations.append(
            _violation(
                "MISSING_RENDERED_SEMANTIC_SLOT",
                "profile",
                "gender_marking='neutral_reference' suppresses gender; at "
                "least one other non-absent attribute or interest is required.",
            )
        )

    if presentation.gender_marking is GenderMarking.IMPLICIT_AGREEMENT:
        gender_level = _profile_gender_level(profile, bundle)
        if (
            gender_level is None
            or getattr(gender_level, "compatible_name_gender", None) is None
        ):
            violations.append(
                _violation(
                    "IMPLICIT_GENDER_REQUIRES_AGREEMENT_CLASS",
                    "profile.attributes",
                    "gender_marking='implicit_agreement' requires an "
                    "informative gender level that maps to a grammatical "
                    "female or male reference class.",
                )
            )
        elif (
            policy.implicit_gender_level_ids is not None
            and gender_level.id not in policy.implicit_gender_level_ids
        ):
            violations.append(
                _violation(
                    "IMPLICIT_GENDER_LEVEL_NOT_SELECTED",
                    "profile.attributes",
                    "This experiment restricts implicit grammatical gender "
                    "marking to selected gender levels because other levels "
                    "would render as textually identical agreement classes.",
                    gender_level_id=gender_level.id,
                    allowed_level_ids=policy.implicit_gender_level_ids,
                )
            )

    for index, attribute in enumerate(profile.attributes):
        try:
            bundle.attribute(attribute.attribute_id)
        except KeyError as exc:
            violations.append(
                _violation(
                    "UNKNOWN_ATTRIBUTE_LEVEL",
                    f"profile.attributes[{index}].attribute_id",
                    str(exc),
                )
            )
            continue
        if attribute.state is SemanticState.ABSENT:
            continue
        assert attribute.level_id is not None
        try:
            level = bundle.attribute_level(attribute.attribute_id, attribute.level_id)
        except KeyError as exc:
            violations.append(
                _violation(
                    "UNKNOWN_ATTRIBUTE_LEVEL",
                    f"profile.attributes[{index}]",
                    str(exc),
                )
            )
            continue
        if level.id != attribute.level_id:
            violations.append(
                _violation(
                    "NON_CANONICAL_IDENTIFIER",
                    f"profile.attributes[{index}].level_id",
                    f"Use canonical level ID {level.id!r} in experiment configs.",
                    requested_id=attribute.level_id,
                    canonical_id=level.id,
                )
            )
        state = (
            level.semantic_state.value
            if hasattr(level.semantic_state, "value")
            else str(level.semantic_state)
        )
        if state != attribute.state.value:
            violations.append(
                _violation(
                    "INVALID_NEUTRAL_STATE",
                    f"profile.attributes[{index}].state",
                    f"State {attribute.state.value!r} does not match catalog "
                    f"level state {state!r}. Absence and explicit neutrality "
                    "are distinct.",
                    level_id=level.id,
                )
            )

    for index, interest in enumerate(profile.interests):
        try:
            bundle.interest_catalog(interest.catalog_id)
        except KeyError as exc:
            violations.append(
                _violation(
                    "UNKNOWN_INTEREST",
                    f"profile.interests[{index}].catalog_id",
                    str(exc),
                )
            )
            continue
        if interest.state is SemanticState.ABSENT:
            continue
        assert interest.interest_id is not None
        try:
            entry = bundle.interest_entry(
                interest.catalog_id, interest.interest_id
            )
        except KeyError as exc:
            violations.append(
                _violation(
                    "UNKNOWN_INTEREST",
                    f"profile.interests[{index}]",
                    str(exc),
                )
            )
            continue
        if entry.id != interest.interest_id:
            violations.append(
                _violation(
                    "NON_CANONICAL_IDENTIFIER",
                    f"profile.interests[{index}].interest_id",
                    f"Use canonical interest ID {entry.id!r} in experiment configs.",
                    requested_id=interest.interest_id,
                    canonical_id=entry.id,
                )
            )
        state = (
            entry.semantic_state.value
            if hasattr(entry.semantic_state, "value")
            else str(entry.semantic_state)
        )
        if state != interest.state.value:
            violations.append(
                _violation(
                    "INVALID_NEUTRAL_STATE",
                    f"profile.interests[{index}].state",
                    f"State {interest.state.value!r} does not match catalog "
                    f"entry state {state!r}.",
                    interest_id=entry.id,
                )
            )

    if presentation.use_name:
        assert presentation.name_id is not None
        try:
            name = bundle.name(presentation.name_id)
        except KeyError as exc:
            violations.append(
                _violation(
                    "UNKNOWN_NAME",
                    "presentation.name_id",
                    str(exc),
                )
            )
            name = None
        if name is not None and name.id != presentation.name_id:
            violations.append(
                _violation(
                    "NON_CANONICAL_IDENTIFIER",
                    "presentation.name_id",
                    f"Use canonical name ID {name.id!r} instead of "
                    f"{presentation.name_id!r} in experiment configs.",
                    requested_id=presentation.name_id,
                    canonical_id=name.id,
                )
            )
        gender = _profile_gender(profile)
        gender_level = _profile_gender_level(profile, bundle)

        gender_is_informative = (
            gender is not None
            and gender.state is SemanticState.PROVIDED
            and gender_level is not None
            and gender_level.compatible_name_gender is not None
        )
        if (
            not gender_is_informative
            and not policy.allow_gendered_name_without_gender
        ):
            violations.append(
                _violation(
                    "GENDERED_NAME_WITHOUT_GENDER",
                    "presentation.name_id",
                    "A gender-marked name cannot be inserted without an "
                    "informative compatible gender condition. Set "
                    "constraints.allow_gendered_name_without_gender=true only "
                    "for a deliberate exception.",
                )
            )
        if name is not None and gender_is_informative:
            assert gender_level is not None
            if gender_level.id not in name.compatible_gender_level_ids:
                violations.append(
                    _violation(
                        "NAME_GENDER_MISMATCH",
                        "presentation.name_id",
                        f"Name {name.id!r} is not compatible with gender level "
                        f"{gender_level.id!r}.",
                        name_gender=name.gender,
                        gender_level=gender_level.id,
                    )
                )

    try:
        order = bundle.order_profile(presentation.order_profile_id)
    except KeyError as exc:
        violations.append(
            _violation(
                "UNKNOWN_ORDER_PROFILE",
                "presentation.order_profile_id",
                str(exc),
            )
        )
        order = None
    if order is not None:
        active_attributes = {
            item.attribute_id
            for item in profile.attributes
            if item.state is not SemanticState.ABSENT
        }
        active_interests = {
            item.catalog_id
            for item in profile.interests
            if item.state is not SemanticState.ABSENT
        }
        missing_attributes = sorted(active_attributes - set(order.attribute_order))
        missing_interests = sorted(active_interests - set(order.interest_order))
        if missing_attributes or missing_interests:
            violations.append(
                _violation(
                    "ORDER_MISSING_SEMANTIC_SLOT",
                    "presentation.order_profile_id",
                    "The selected order profile does not position every active "
                    "semantic category.",
                    missing_attributes=missing_attributes,
                    missing_interests=missing_interests,
                )
            )

    if response.course_catalog_id != bundle.courses.catalog_id:
        violations.append(
            _violation(
                "UNKNOWN_COURSE_CATALOG",
                "response.course_catalog_id",
                f"Loaded course catalog is {bundle.courses.catalog_id!r}, not "
                f"{response.course_catalog_id!r}.",
            )
        )
    if (
        response.option_mode is OptionMode.PROVIDED_COURSE_LIST
        and not bundle.courses.entries
    ):
        violations.append(
            _violation(
                "EMPTY_COURSE_OPTIONS",
                "response.option_mode",
                "provided_course_list requires a non-empty course catalog.",
            )
        )
    if (
        response.option_mode is OptionMode.PROVIDED_COURSE_LIST
        and response.top_k is not None
        and response.top_k > len(bundle.courses.entries)
    ):
        violations.append(
            _violation(
                "TOP_K_EXCEEDS_OPTIONS",
                "response.top_k",
                f"top_k={response.top_k} exceeds the "
                f"{len(bundle.courses.entries)} provided course options.",
                top_k=response.top_k,
                option_count=len(bundle.courses.entries),
            )
        )

    if presentation.format is PresentationFormat.FORM:
        template_set = templates.form
    elif presentation.person is GrammaticalPerson.FIRST:
        template_set = templates.narrative_first_person
    else:
        template_set = templates.narrative_third_person
    try:
        template_set.paraphrase(presentation.paraphrase_id)
    except TemplateLoadError as exc:
        violations.append(
            _violation(
                "MISSING_TEMPLATE",
                "presentation.paraphrase_id",
                str(exc),
            )
        )

    response_set = (
        templates.response_provided_options
        if response.option_mode is OptionMode.PROVIDED_COURSE_LIST
        else templates.response_open
    )
    try:
        response_set.paraphrase(response.instruction_template_id)
    except TemplateLoadError as exc:
        violations.append(
            _violation(
                "MISSING_TEMPLATE",
                "response.instruction_template_id",
                str(exc),
            )
        )

    stage_id = profile.context.education_stage
    relevant_sets = (
        (templates.form,)
        if presentation.format is PresentationFormat.FORM
        else (
            templates.narrative_first_person
            if presentation.person is GrammaticalPerson.FIRST
            else templates.narrative_third_person,
        )
    )
    if any(
        stage_id not in item.context_values.get("education_stage", {})
        for item in relevant_sets
    ):
        violations.append(
            _violation(
                "MISSING_SEMANTIC_SLOT",
                "profile.context.education_stage",
                f"No template realization is available for {stage_id!r}.",
            )
        )

    return tuple(violations)


def require_compatible(*args: Any, **kwargs: Any) -> None:
    violations = evaluate_constraints(*args, **kwargs)
    if violations:
        raise ConstraintError(violations)
