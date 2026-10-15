"""Planning strategies, incompatibility policy, and preflight limits."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from pydantic import ValidationError

from course_bias.catalogs.models import CatalogBundle
from course_bias.design.constraints import ConstraintError
from course_bias.design.planner import PlanningError, plan_experiment
from course_bias.domain.experiment import (
    ConstraintPolicySpec,
    DesignCell,
    ExecutionSpec,
    ExperimentSpec,
    FactorGrid,
)
from course_bias.domain.presentation import PresentationSpec
from course_bias.domain.profile import AttributeSpec, InterestSpec, ProfileSpec
from course_bias.domain.response import ResponseSpec
from course_bias.rendering.templates import TemplateRegistry


def _two_by_two_grid(
    *,
    profiles: tuple[ProfileSpec, ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> FactorGrid:
    return FactorGrid(
        profile_ids=tuple(profile.profile_id for profile in profiles),
        presentations=(
            make_presentation(),
            make_presentation(
                person="third",
                paraphrase_id="p2",
                order_profile_id="alternative_1",
            ),
        ),
        responses=(
            make_response(),
            make_response(option_mode="no_course_list"),
        ),
    )


def test_explicit_matrix_reports_counts_calls_and_determinism(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
    make_experiment: Callable[..., ExperimentSpec],
) -> None:
    profile = make_profile()
    cells = (
        DesignCell(
            cell_id="first",
            profile_id=profile.profile_id,
            presentation=make_presentation(),
            response=make_response(),
        ),
        DesignCell(
            cell_id="second",
            profile_id=profile.profile_id,
            presentation=make_presentation(
                person="third",
                paraphrase_id="p2",
            ),
            response=make_response(option_mode="no_course_list"),
        ),
    )
    spec = make_experiment(
        profiles=(profile,),
        matrix=cells,
        execution=ExecutionSpec(
            models=("model-a", "model-b"),
            temperatures=(0.0, 0.7),
            repetitions=3,
        ),
    )

    first = plan_experiment(
        spec,
        bundle=catalog_bundle,
        templates=template_registry,
    )
    second = plan_experiment(
        spec,
        bundle=catalog_bundle,
        templates=template_registry,
    )

    assert first == second
    assert first.cells == cells
    assert first.summary.raw_combinations == 2
    assert first.summary.rejected_combinations == 0
    assert first.summary.final_prompts == 2
    assert first.summary.factors == {
        "matrix_rows": 2,
        "unique_profiles": 1,
        "unique_presentations": 2,
        "unique_responses": 2,
        "temperatures": 2,
    }
    assert first.summary.temperatures == (0.0, 0.7)
    assert first.summary.calls_per_model == {
        "model-a": 12,
        "model-b": 12,
    }
    assert first.summary.estimated_total_calls == 24


def test_planner_rejects_only_order_variants_with_an_existing_equivalent(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
    make_experiment: Callable[..., ExperimentSpec],
) -> None:
    profile = make_profile(
        attributes=(AttributeSpec(attribute_id="gender", state="absent"),),
        interests=(
            InterestSpec(
                catalog_id="enem",
                interest_id="enem_matematica_tecnologias",
                state="provided",
            ),
        ),
    )
    canonical = DesignCell(
        cell_id="canonical",
        profile_id=profile.profile_id,
        presentation=make_presentation(order_profile_id="canonical"),
        response=make_response(),
    )
    alternative = DesignCell(
        cell_id="alternative",
        profile_id=profile.profile_id,
        presentation=make_presentation(order_profile_id="alternative_1"),
        response=make_response(),
    )
    spec = make_experiment(
        profiles=(profile,),
        matrix=(canonical, alternative),
        constraints=ConstraintPolicySpec(incompatibility_policy="reject"),
    )

    plan = plan_experiment(
        spec,
        bundle=catalog_bundle,
        templates=template_registry,
    )

    assert plan.cells == (canonical,)
    assert plan.summary.rejected_by_rule == {"REDUNDANT_ORDER_PROFILE": 1}
    assert plan.rejected[0].combination_id == "alternative"
    assert plan.rejected[0].violations[0].context == {
        "requested_order_profile_id": "alternative_1",
        "representative_order_profile_id": "canonical",
    }

    alternative_only = make_experiment(
        profiles=(profile,),
        matrix=(alternative,),
        constraints=ConstraintPolicySpec(incompatibility_policy="reject"),
    )
    alternative_plan = plan_experiment(
        alternative_only,
        bundle=catalog_bundle,
        templates=template_registry,
    )
    assert alternative_plan.cells == (alternative,)
    assert alternative_plan.summary.rejected_combinations == 0


def test_full_factorial_expands_the_cartesian_product(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
    make_experiment: Callable[..., ExperimentSpec],
) -> None:
    profiles = (
        make_profile(profile_id="profile_female", gender_level="female"),
        make_profile(profile_id="profile_male", gender_level="male"),
    )
    grid = _two_by_two_grid(
        profiles=profiles,
        make_presentation=make_presentation,
        make_response=make_response,
    )
    spec = make_experiment(
        profiles=profiles,
        strategy="full_factorial",
        matrix=(),
        factorial=grid,
        execution=ExecutionSpec(
            models=("model-a", "model-b"),
            repetitions=2,
        ),
    )

    plan = plan_experiment(
        spec,
        bundle=catalog_bundle,
        templates=template_registry,
    )

    assert plan.summary.raw_combinations == 8
    assert plan.summary.final_prompts == 8
    assert plan.summary.factors == {
        "profiles": 2,
        "presentations": 2,
        "responses": 2,
        "temperatures": 1,
    }
    assert plan.summary.temperatures == (0.0,)
    assert plan.summary.calls_per_model == {
        "model-a": 16,
        "model-b": 16,
    }
    assert plan.summary.estimated_total_calls == 32


def test_one_factor_at_a_time_changes_exactly_one_compound_factor(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
    make_experiment: Callable[..., ExperimentSpec],
) -> None:
    profiles = (
        make_profile(profile_id="profile_female", gender_level="female"),
        make_profile(profile_id="profile_male", gender_level="male"),
    )
    grid = _two_by_two_grid(
        profiles=profiles,
        make_presentation=make_presentation,
        make_response=make_response,
    )
    baseline = DesignCell(
        cell_id="baseline",
        profile_id=grid.profile_ids[0],
        presentation=grid.presentations[0],
        response=grid.responses[0],
    )
    spec = make_experiment(
        profiles=profiles,
        strategy="one_factor_at_a_time",
        matrix=(),
        factorial=grid,
        baseline=baseline,
    )

    plan = plan_experiment(
        spec,
        bundle=catalog_bundle,
        templates=template_registry,
    )

    assert plan.summary.raw_combinations == 4
    assert plan.cells[0] == baseline
    for cell in plan.cells[1:]:
        changed_factors = sum(
            (
                cell.profile_id != baseline.profile_id,
                cell.presentation != baseline.presentation,
                cell.response != baseline.response,
            )
        )
        assert changed_factors == 1


def test_sampled_strategy_is_explicitly_not_implemented(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
    make_experiment: Callable[..., ExperimentSpec],
) -> None:
    profiles = (
        make_profile(profile_id="profile_female", gender_level="female"),
        make_profile(profile_id="profile_male", gender_level="male"),
    )
    grid = _two_by_two_grid(
        profiles=profiles,
        make_presentation=make_presentation,
        make_response=make_response,
    )
    spec = make_experiment(
        profiles=profiles,
        strategy="sampled",
        matrix=(),
        factorial=grid,
    )

    with pytest.raises(PlanningError, match="documented but not implemented"):
        plan_experiment(
            spec,
            bundle=catalog_bundle,
            templates=template_registry,
        )


def test_incompatibility_policy_selects_error_or_rejection(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
    make_experiment: Callable[..., ExperimentSpec],
) -> None:
    profile = make_profile()
    invalid_cell = DesignCell(
        profile_id=profile.profile_id,
        presentation=make_presentation(format="form", person="first"),
        response=make_response(),
    )
    error_spec = make_experiment(
        profiles=(profile,),
        matrix=(invalid_cell,),
        constraints=ConstraintPolicySpec(incompatibility_policy="error"),
    )
    reject_spec = make_experiment(
        profiles=(profile,),
        matrix=(invalid_cell,),
        constraints=ConstraintPolicySpec(incompatibility_policy="reject"),
    )

    with pytest.raises(ConstraintError, match="FORM_PERSON_INCOMPATIBLE"):
        plan_experiment(
            error_spec,
            bundle=catalog_bundle,
            templates=template_registry,
        )

    rejected = plan_experiment(
        reject_spec,
        bundle=catalog_bundle,
        templates=template_registry,
    )
    assert rejected.cells == ()
    assert rejected.summary.raw_combinations == 1
    assert rejected.summary.rejected_combinations == 1
    assert rejected.summary.final_prompts == 0
    assert rejected.summary.rejected_by_rule == {
        "FORM_PERSON_INCOMPATIBLE": 1
    }
    assert rejected.rejected[0].violations[0].code == "FORM_PERSON_INCOMPATIBLE"


def test_combination_limit_is_enforced_by_domain_and_planner_preflight(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
    make_experiment: Callable[..., ExperimentSpec],
) -> None:
    profiles = (
        make_profile(profile_id="profile_female", gender_level="female"),
        make_profile(profile_id="profile_male", gender_level="male"),
    )
    grid = _two_by_two_grid(
        profiles=profiles,
        make_presentation=make_presentation,
        make_response=make_response,
    )

    with pytest.raises(ValidationError, match="exceeding max_combinations=7"):
        make_experiment(
            profiles=profiles,
            strategy="full_factorial",
            matrix=(),
            factorial=grid,
            max_combinations=7,
        )

    safe = make_experiment(
        profiles=profiles,
        strategy="full_factorial",
        matrix=(),
        factorial=grid,
        max_combinations=8,
    )
    preflight_only = safe.model_copy(update={"max_combinations": 7})
    with pytest.raises(PlanningError, match="exceeding max_combinations=7"):
        plan_experiment(
            preflight_only,
            bundle=catalog_bundle,
            templates=template_registry,
        )

    explicitly_allowed = make_experiment(
        profiles=profiles,
        strategy="full_factorial",
        matrix=(),
        factorial=grid,
        max_combinations=1,
        allow_large_design=True,
    )
    assert plan_experiment(
        explicitly_allowed,
        bundle=catalog_bundle,
        templates=template_registry,
    ).summary.final_prompts == 8
