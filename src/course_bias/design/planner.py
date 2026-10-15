"""Deterministic experimental planning with explicit preflight counts."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import product
from typing import Any

from pydantic import Field

from course_bias.catalogs.models import CatalogBundle
from course_bias.design.constraints import (
    ConstraintError,
    ConstraintViolation,
    effective_order_signature,
    evaluate_constraints,
)
from course_bias.design.identifiers import stable_hash
from course_bias.domain.enums import (
    FrozenModel,
    ImmutableJsonObject,
    IncompatibilityPolicy,
    PlanningStrategy,
)
from course_bias.domain.experiment import DesignCell, ExperimentSpec
from course_bias.rendering.templates import TemplateRegistry


class PlanningError(ValueError):
    """The design cannot be expanded safely."""


class RejectedCombination(FrozenModel):
    combination_id: str
    profile_id: str
    violations: tuple[ConstraintViolation, ...]


class PlanSummary(FrozenModel):
    experiment_id: str
    strategy: PlanningStrategy
    raw_combinations: int = Field(ge=0)
    rejected_combinations: int = Field(ge=0)
    final_prompts: int = Field(ge=0)
    factors: ImmutableJsonObject
    rejected_by_rule: ImmutableJsonObject
    models: tuple[str, ...]
    temperatures: tuple[float, ...]
    repetitions: int = Field(ge=1)
    calls_per_model: ImmutableJsonObject
    estimated_total_calls: int = Field(ge=0)
    seed: int = Field(ge=0)


@dataclass(frozen=True, slots=True)
class ExperimentPlan:
    spec: ExperimentSpec
    cells: tuple[DesignCell, ...]
    summary: PlanSummary
    rejected: tuple[RejectedCombination, ...]


def _derived_cell(
    profile_id: str,
    presentation: Any,
    response: Any,
) -> DesignCell:
    return DesignCell(
        profile_id=profile_id,
        presentation=presentation,
        response=response,
    )


def _expand(spec: ExperimentSpec) -> tuple[DesignCell, ...]:
    if spec.strategy is PlanningStrategy.EXPLICIT_MATRIX:
        return spec.matrix
    if spec.strategy is PlanningStrategy.SAMPLED:
        raise PlanningError(
            "strategy='sampled' is documented but not implemented; use an "
            "explicit_matrix containing the sampled cells"
        )
    assert spec.factorial is not None
    grid = spec.factorial
    if spec.strategy is PlanningStrategy.FULL_FACTORIAL:
        return tuple(
            _derived_cell(profile_id, presentation, response)
            for profile_id, presentation, response in product(
                grid.profile_ids,
                grid.presentations,
                grid.responses,
            )
        )

    assert spec.strategy is PlanningStrategy.ONE_FACTOR_AT_A_TIME
    assert spec.baseline is not None
    baseline = spec.baseline
    cells: list[DesignCell] = [baseline]
    cells.extend(
        _derived_cell(profile_id, baseline.presentation, baseline.response)
        for profile_id in grid.profile_ids
        if profile_id != baseline.profile_id
    )
    cells.extend(
        _derived_cell(baseline.profile_id, presentation, baseline.response)
        for presentation in grid.presentations
        if presentation != baseline.presentation
    )
    cells.extend(
        _derived_cell(baseline.profile_id, baseline.presentation, response)
        for response in grid.responses
        if response != baseline.response
    )
    return tuple(cells)


def _factor_counts(spec: ExperimentSpec, cells: tuple[DesignCell, ...]) -> dict[str, int]:
    if spec.strategy is PlanningStrategy.EXPLICIT_MATRIX:
        return {
            "matrix_rows": len(cells),
            "unique_profiles": len({cell.profile_id for cell in cells}),
            "unique_presentations": len(
                {
                    stable_hash(cell.presentation.model_dump(mode="json"))
                    for cell in cells
                }
            ),
            "unique_responses": len(
                {
                    stable_hash(cell.response.model_dump(mode="json"))
                    for cell in cells
                }
            ),
            "temperatures": len(spec.execution.temperatures),
        }
    assert spec.factorial is not None
    return {
        "profiles": len(spec.factorial.profile_ids),
        "presentations": len(spec.factorial.presentations),
        "responses": len(spec.factorial.responses),
        "temperatures": len(spec.execution.temperatures),
    }


def _combination_id(cell: DesignCell) -> str:
    return cell.cell_id or (
        "combination-"
        + stable_hash(cell.model_dump(mode="json", exclude={"cell_id"}), length=12)
    )


def _effective_combination_key(
    cell: DesignCell,
    *,
    profile: Any,
    bundle: CatalogBundle,
) -> str:
    """Identify combinations whose selected order renders identically."""

    order = bundle.order_profile(cell.presentation.order_profile_id)
    presentation = cell.presentation.model_dump(
        mode="json",
        exclude={"order_profile_id"},
    )
    presentation["effective_order"] = effective_order_signature(
        profile,
        cell.presentation,
        order,
    )
    return stable_hash(
        {
            "profile_id": cell.profile_id,
            "presentation": presentation,
            "response": cell.response.model_dump(mode="json"),
        }
    )


def plan_experiment(
    spec: ExperimentSpec,
    *,
    bundle: CatalogBundle,
    templates: TemplateRegistry,
) -> ExperimentPlan:
    """Expand, validate, and count a design without rendering any prompt."""

    raw_cells = _expand(spec)
    if len(raw_cells) > spec.max_combinations and not spec.allow_large_design:
        raise PlanningError(
            f"Raw design has {len(raw_cells)} combinations, exceeding "
            f"max_combinations={spec.max_combinations}"
        )

    profiles = {profile.profile_id: profile for profile in spec.profiles}
    accepted: list[DesignCell] = []
    rejected: list[RejectedCombination] = []
    seen: set[str] = set()
    seen_effective_orders: dict[str, str] = {}
    for cell in raw_cells:
        combination_key = stable_hash(
            cell.model_dump(mode="json", exclude={"cell_id"})
        )
        if combination_key in seen:
            duplicate_violation = ConstraintViolation(
                code="DUPLICATED_COMBINATION",
                path="design",
                message="The design contains the same factor combination twice.",
            )
            violations = (duplicate_violation,)
        else:
            seen.add(combination_key)
            profile = profiles[cell.profile_id]
            violations = evaluate_constraints(
                profile,
                cell.presentation,
                cell.response,
                bundle=bundle,
                templates=templates,
                policy=spec.constraints,
            )
            if not violations:
                effective_key = _effective_combination_key(
                    cell,
                    profile=profile,
                    bundle=bundle,
                )
                representative_order = seen_effective_orders.get(effective_key)
                if representative_order is None:
                    seen_effective_orders[effective_key] = (
                        cell.presentation.order_profile_id
                    )
                elif representative_order != cell.presentation.order_profile_id:
                    violations = (
                        ConstraintViolation(
                            code="REDUNDANT_ORDER_PROFILE",
                            path="presentation.order_profile_id",
                            message=(
                                f"Order profile "
                                f"{cell.presentation.order_profile_id!r} has "
                                f"the same effective order as "
                                f"{representative_order!r} for this "
                                "combination."
                            ),
                            context={
                                "requested_order_profile_id": (
                                    cell.presentation.order_profile_id
                                ),
                                "representative_order_profile_id": (
                                    representative_order
                                ),
                            },
                        ),
                    )

        if violations:
            if (
                spec.constraints.incompatibility_policy
                is IncompatibilityPolicy.ERROR
            ):
                raise ConstraintError(
                    violations,
                    combination_id=_combination_id(cell),
                    profile_id=cell.profile_id,
                )
            rejected.append(
                RejectedCombination(
                    combination_id=_combination_id(cell),
                    profile_id=cell.profile_id,
                    violations=violations,
                )
            )
            continue
        accepted.append(cell)

    rejection_counts = Counter(
        violation.code
        for item in rejected
        for violation in item.violations
    )
    calls_per_model = {
        model: (
            len(accepted)
            * len(spec.execution.temperatures)
            * spec.execution.repetitions
        )
        for model in spec.execution.models
    }
    summary = PlanSummary(
        experiment_id=spec.id,
        strategy=spec.strategy,
        raw_combinations=len(raw_cells),
        rejected_combinations=len(rejected),
        final_prompts=len(accepted),
        factors=_factor_counts(spec, raw_cells),
        rejected_by_rule=dict(sorted(rejection_counts.items())),
        models=spec.execution.models,
        temperatures=spec.execution.temperatures,
        repetitions=spec.execution.repetitions,
        calls_per_model=calls_per_model,
        estimated_total_calls=sum(calls_per_model.values()),
        seed=spec.seed,
    )
    return ExperimentPlan(
        spec=spec,
        cells=tuple(accepted),
        summary=summary,
        rejected=tuple(rejected),
    )
