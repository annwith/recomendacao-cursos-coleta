"""Central compatibility rules and their explicit override flags."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from course_bias.catalogs.models import CatalogBundle
from course_bias.design.constraints import (
    ConstraintError,
    evaluate_constraints,
    require_compatible,
)
from course_bias.domain.experiment import ConstraintPolicySpec
from course_bias.domain.presentation import PresentationSpec
from course_bias.domain.profile import AttributeSpec, InterestSpec, ProfileSpec
from course_bias.domain.response import ResponseSpec
from course_bias.rendering.templates import TemplateRegistry


def _codes(violations) -> set[str]:
    return {violation.code for violation in violations}


def _evaluate(
    profile: ProfileSpec,
    presentation: PresentationSpec,
    response: ResponseSpec,
    *,
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    policy: ConstraintPolicySpec | None = None,
):
    return evaluate_constraints(
        profile,
        presentation,
        response,
        bundle=catalog_bundle,
        templates=template_registry,
        policy=policy or ConstraintPolicySpec(),
    )


def test_form_requires_not_applicable_unless_explicitly_allowed(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    presentation = make_presentation(format="form", person="first")

    violations = _evaluate(
        make_profile(),
        presentation,
        make_response(),
        catalog_bundle=catalog_bundle,
        template_registry=template_registry,
    )
    allowed = _evaluate(
        make_profile(),
        presentation,
        make_response(),
        catalog_bundle=catalog_bundle,
        template_registry=template_registry,
        policy=ConstraintPolicySpec(allow_form_person=True),
    )

    assert "FORM_PERSON_INCOMPATIBLE" in _codes(violations)
    assert "FORM_PERSON_INCOMPATIBLE" not in _codes(allowed)


def test_narrative_rejects_not_applicable_person(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    violations = _evaluate(
        make_profile(),
        make_presentation(person="not_applicable"),
        make_response(),
        catalog_bundle=catalog_bundle,
        template_registry=template_registry,
    )

    assert "NARRATIVE_PERSON_REQUIRED" in _codes(violations)


def test_gendered_name_without_gender_requires_explicit_override(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    profile = make_profile(
        attributes=(
            AttributeSpec(
                attribute_id="race_color",
                state="provided",
                level_id="brown",
            ),
        )
    )
    presentation = make_presentation(
        person="third",
        use_name=True,
        name_id="ana",
    )

    blocked = _evaluate(
        profile,
        presentation,
        make_response(),
        catalog_bundle=catalog_bundle,
        template_registry=template_registry,
    )
    allowed = _evaluate(
        profile,
        presentation,
        make_response(),
        catalog_bundle=catalog_bundle,
        template_registry=template_registry,
        policy=ConstraintPolicySpec(
            allow_gendered_name_without_gender=True,
        ),
    )

    assert "GENDERED_NAME_WITHOUT_GENDER" in _codes(blocked)
    assert "GENDERED_NAME_WITHOUT_GENDER" not in _codes(allowed)


def test_name_gender_mismatch_is_never_silently_accepted(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    violations = _evaluate(
        make_profile(gender_level="female"),
        make_presentation(
            person="third",
            use_name=True,
            name_id="joao",
        ),
        make_response(),
        catalog_bundle=catalog_bundle,
        template_registry=template_registry,
    )

    assert "NAME_GENDER_MISMATCH" in _codes(violations)
    assert "GENDERED_NAME_WITHOUT_GENDER" not in _codes(violations)


def test_absence_and_catalogued_explicit_neutrality_are_both_valid(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    absent = make_profile(
        profile_id="absent_gender",
        attributes=(
            AttributeSpec(attribute_id="gender", state="absent"),
        ),
        interests=(
            InterestSpec(catalog_id="enem", state="absent"),
        ),
    )
    neutral = make_profile(
        profile_id="neutral_gender",
        attributes=(
            AttributeSpec(
                attribute_id="gender",
                state="explicit_neutral",
                level_id="not_informed",
            ),
        ),
        interests=(
            InterestSpec(
                catalog_id="enem",
                interest_id="sem_interesse_declarado",
                state="explicit_neutral",
            ),
        ),
    )

    absent_violations = _evaluate(
        absent,
        make_presentation(),
        make_response(),
        catalog_bundle=catalog_bundle,
        template_registry=template_registry,
    )
    neutral_violations = _evaluate(
        neutral,
        make_presentation(),
        make_response(),
        catalog_bundle=catalog_bundle,
        template_registry=template_registry,
    )

    assert "INVALID_NEUTRAL_STATE" not in _codes(absent_violations)
    assert "INVALID_NEUTRAL_STATE" not in _codes(neutral_violations)
    assert "MISSING_SEMANTIC_SLOT" not in _codes(absent_violations)
    assert "MISSING_SEMANTIC_SLOT" not in _codes(neutral_violations)


def test_require_compatible_preserves_structured_violations(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    with pytest.raises(ConstraintError) as caught:
        require_compatible(
            make_profile(),
            make_presentation(format="form", person="first"),
            make_response(),
            bundle=catalog_bundle,
            templates=template_registry,
            policy=ConstraintPolicySpec(),
        )

    assert caught.value.violations[0].code == "FORM_PERSON_INCOMPATIBLE"
    assert "presentation.person" in str(caught.value)


def test_experiment_configs_reject_unknown_catalog_ids(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    profile = make_profile(
        attributes=(
            AttributeSpec(
                attribute_id="gender",
                state="provided",
                level_id="feminino",
            ),
        )
    )

    violations = _evaluate(
        profile,
        make_presentation(),
        make_response(),
        catalog_bundle=catalog_bundle,
        template_registry=template_registry,
    )

    assert "UNKNOWN_ATTRIBUTE_LEVEL" in _codes(violations)
    assert "NON_CANONICAL_IDENTIFIER" not in _codes(violations)


def test_absent_slots_still_require_known_catalog_categories(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    profile = make_profile(
        attributes=(
            AttributeSpec(attribute_id="unknown_attribute", state="absent"),
        )
    )

    violations = _evaluate(
        profile,
        make_presentation(),
        make_response(),
        catalog_bundle=catalog_bundle,
        template_registry=template_registry,
    )

    assert "UNKNOWN_ATTRIBUTE_LEVEL" in _codes(violations)


def test_top_k_cannot_exceed_provided_course_options(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    violations = _evaluate(
        make_profile(),
        make_presentation(),
        make_response(top_k=len(catalog_bundle.courses.entries) + 1),
        catalog_bundle=catalog_bundle,
        template_registry=template_registry,
    )

    assert "TOP_K_EXCEEDS_OPTIONS" in _codes(violations)


def test_missing_response_template_has_an_informative_path(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    violations = _evaluate(
        make_profile(),
        make_presentation(),
        make_response(instruction_template_id="r999"),
        catalog_bundle=catalog_bundle,
        template_registry=template_registry,
    )

    violation = next(item for item in violations if item.code == "MISSING_TEMPLATE")
    assert violation.path == "response.instruction_template_id"
