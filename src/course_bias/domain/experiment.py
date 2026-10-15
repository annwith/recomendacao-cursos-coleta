"""Top-level, configuration-driven experimental design models."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Hashable, Literal, Mapping

from pydantic import Field, field_validator, model_validator

from .enums import (
    FrozenModel,
    Identifier,
    ImmutableJsonObject,
    IncompatibilityPolicy,
    NonEmptyString,
    PlanningStrategy,
    deep_freeze_json,
)
from .presentation import PresentationSpec
from .profile import ProfileSpec
from .response import ResponseSpec


class CatalogPaths(FrozenModel):
    """Locations of all catalogs required to resolve an experiment."""

    attributes: Path
    interests: tuple[Path, ...] = Field(min_length=1)
    names: Path
    courses: Path
    orders: Path


class TemplatePaths(FrozenModel):
    """Locations of independently rendered prompt components."""

    narrative_first_person: Path
    narrative_third_person: Path
    form: Path
    response_provided_options: Path
    response_open: Path


class ConstraintPolicySpec(FrozenModel):
    """Central switches for intentionally permitted compatibility exceptions."""

    incompatibility_policy: IncompatibilityPolicy = IncompatibilityPolicy.ERROR
    allow_form_person: bool = False
    allow_gendered_name_without_gender: bool = False
    implicit_gender_level_ids: tuple[Identifier, ...] | None = None


# Request fields the adapter builds itself, or that the sampling design and
# ``execution_design`` control; per-model request options must not override
# them.
RESERVED_REQUEST_OPTION_KEYS = frozenset(
    {
        "model",
        "messages",
        "response_format",
        "stream",
        "n",
        "temperature",
        "top_p",
        "frequency_penalty",
        "presence_penalty",
        "seed",
    }
)


class ExecutionSpec(FrozenModel):
    """Model execution cardinality, kept separate from prompt generation."""

    models: tuple[NonEmptyString, ...] = Field(min_length=1)
    temperatures: tuple[float, ...] = Field(default=(0.0,), min_length=1)
    repetitions: int = Field(default=1, ge=1)
    model_providers: Mapping[str, Identifier] = Field(default_factory=dict)
    # Provider request fields sent verbatim with every call of one model, e.g.
    # ``reasoning_effort: none`` to disable a model's reasoning.
    model_request_options: Mapping[str, ImmutableJsonObject] = Field(
        default_factory=dict
    )

    @field_validator("models")
    @classmethod
    def validate_unique_models(
        cls, value: tuple[str, ...]
    ) -> tuple[str, ...]:
        duplicates = _duplicates(value)
        if duplicates:
            raise ValueError(
                "execution model IDs must be unique; duplicates: "
                + ", ".join(duplicates)
            )
        return value

    @field_validator("temperatures")
    @classmethod
    def validate_temperatures(
        cls, value: tuple[float, ...]
    ) -> tuple[float, ...]:
        invalid = [
            str(temperature)
            for temperature in value
            if not math.isfinite(temperature) or temperature < 0
        ]
        if invalid:
            raise ValueError(
                "execution temperatures must be finite non-negative values; "
                "invalid: " + ", ".join(invalid)
            )
        duplicates = _duplicates(value)
        if duplicates:
            raise ValueError(
                "execution temperatures must be unique; duplicates: "
                + ", ".join(str(temperature) for temperature in duplicates)
            )
        return value

    @field_validator("model_providers")
    @classmethod
    def validate_model_providers(
        cls,
        value: Mapping[str, str],
    ) -> Mapping[str, str]:
        normalized: dict[str, str] = {}
        for model_id, provider in value.items():
            if not isinstance(model_id, str) or not model_id.strip():
                raise ValueError("execution model provider keys must be model IDs")
            normalized[model_id.strip()] = provider
        frozen = deep_freeze_json(normalized)
        assert isinstance(frozen, Mapping)
        return frozen

    @field_validator("model_request_options")
    @classmethod
    def validate_model_request_options(
        cls,
        value: Mapping[str, Mapping[str, Any]],
    ) -> Mapping[str, Mapping[str, Any]]:
        normalized: dict[str, Mapping[str, Any]] = {}
        for model_id, options in value.items():
            if not isinstance(model_id, str) or not model_id.strip():
                raise ValueError(
                    "execution model request option keys must be model IDs"
                )
            if not options:
                raise ValueError(
                    f"execution.model_request_options[{model_id!r}] is empty"
                )
            reserved = sorted(set(options) & RESERVED_REQUEST_OPTION_KEYS)
            if reserved:
                raise ValueError(
                    f"execution.model_request_options[{model_id!r}] cannot "
                    "set fields owned by the runner or by the sampling "
                    "design: " + ", ".join(reserved)
                )
            normalized[model_id.strip()] = options
        frozen = deep_freeze_json(normalized)
        assert isinstance(frozen, Mapping)
        return frozen

    @model_validator(mode="after")
    def validate_provider_models(self) -> "ExecutionSpec":
        unknown = sorted(set(self.model_providers) - set(self.models))
        if unknown:
            raise ValueError(
                "execution.model_providers contains unknown model IDs: "
                + ", ".join(unknown)
            )
        unknown = sorted(set(self.model_request_options) - set(self.models))
        if unknown:
            raise ValueError(
                "execution.model_request_options contains unknown model IDs: "
                + ", ".join(unknown)
            )
        return self

    def provider_for_model(self, model_id: str) -> str | None:
        """Return the configured provider, if this config declares one."""

        return self.model_providers.get(model_id)

    def request_options_for_model(self, model_id: str) -> Mapping[str, Any]:
        """Return the extra provider request fields for one model."""

        return self.model_request_options.get(model_id, {})


class SamplingSpec(FrozenModel):
    """Provider-neutral requested sampling parameters.

    Adapters still decide which fields are actually supported and sent.
    """

    top_p: float = Field(default=1.0, gt=0, le=1)
    frequency_penalty: float = Field(default=0.0, ge=-2, le=2)
    presence_penalty: float = Field(default=0.0, ge=-2, le=2)

    @field_validator("top_p", "frequency_penalty", "presence_penalty")
    @classmethod
    def validate_finite_sampling_value(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("sampling parameters must be finite")
        return value


class MainExecutionDesignSpec(FrozenModel):
    """The complete main observation for every unique prompt."""

    temperature: float = Field(default=0.0, ge=0)
    repetitions: Literal[1] = 1

    @field_validator("temperature")
    @classmethod
    def validate_temperature(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("main temperature must be finite")
        return value


class TemperatureRobustnessSpec(FrozenModel):
    """Reproducible block-level sampling for repeated temperatures."""

    enabled: bool = False
    selection_unit: Literal["counterfactual_block"] = "counterfactual_block"
    selection_strategy: Literal["stratified"] = "stratified"
    subset_fraction: float = Field(default=0.20, gt=0, le=1)
    selection_seed: int = Field(default=20260803, ge=0)
    same_subset_across_models: Literal[True] = True
    temperatures: tuple[float, ...] = Field(
        default=(0.0, 0.3, 0.6),
        min_length=1,
    )
    total_repetitions_per_temperature: int = Field(default=5, ge=1)
    count_main_t0_as_first_repetition: Literal[True] = True

    @field_validator("temperatures")
    @classmethod
    def validate_temperatures(
        cls,
        value: tuple[float, ...],
    ) -> tuple[float, ...]:
        invalid = [
            temperature
            for temperature in value
            if not math.isfinite(temperature) or temperature < 0
        ]
        if invalid:
            raise ValueError(
                "temperature robustness values must be finite and non-negative"
            )
        if len(value) != len(set(value)):
            raise ValueError("temperature robustness values must be unique")
        return value


class ExecutionDesignSpec(FrozenModel):
    """Opt-in asymmetric main plus temperature-robustness design."""

    main: MainExecutionDesignSpec = Field(default_factory=MainExecutionDesignSpec)
    temperature_robustness: TemperatureRobustnessSpec = Field(
        default_factory=TemperatureRobustnessSpec
    )
    sampling_seeds: tuple[int, ...] = (101, 202, 303, 404, 505)
    demographic_attribute_ids: tuple[Identifier, ...] = ("gender",)

    @field_validator("sampling_seeds")
    @classmethod
    def validate_sampling_seeds(cls, value: tuple[int, ...]) -> tuple[int, ...]:
        if not value:
            raise ValueError("execution_design.sampling_seeds must not be empty")
        if any(seed < 0 for seed in value):
            raise ValueError("sampling seeds must be non-negative")
        if len(value) != len(set(value)):
            raise ValueError("sampling seeds must be unique")
        return value

    @field_validator("demographic_attribute_ids")
    @classmethod
    def validate_demographic_attribute_ids(
        cls,
        value: tuple[str, ...],
    ) -> tuple[str, ...]:
        if not value:
            raise ValueError("at least one demographic attribute ID is required")
        if len(value) != len(set(value)):
            raise ValueError("demographic attribute IDs must be unique")
        return value

    @model_validator(mode="after")
    def validate_robustness_against_main(self) -> "ExecutionDesignSpec":
        robustness = self.temperature_robustness
        if not robustness.enabled:
            return self
        if self.main.repetitions != 1:
            raise ValueError(
                "the main execution must have exactly one repetition when it "
                "counts as robustness repetition 1"
            )
        if self.main.temperature not in robustness.temperatures:
            raise ValueError(
                "temperature_robustness.temperatures must include the main "
                "temperature"
            )
        if len(self.sampling_seeds) != (
            robustness.total_repetitions_per_temperature
        ):
            raise ValueError(
                "sampling_seeds must contain exactly one value per total "
                "repetition"
            )
        return self


class DesignCell(FrozenModel):
    """One explicitly selected combination of experimental factors."""

    profile_id: Identifier
    presentation: PresentationSpec
    response: ResponseSpec
    cell_id: Identifier | None = None


class FactorGrid(FrozenModel):
    """Levels available to strategies that derive combinations."""

    profile_ids: tuple[Identifier, ...] = Field(min_length=1)
    presentations: tuple[PresentationSpec, ...] = Field(min_length=1)
    responses: tuple[ResponseSpec, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_levels(self) -> "FactorGrid":
        duplicate_profiles = _duplicates(self.profile_ids)
        if duplicate_profiles:
            raise ValueError(
                "factorial profile_ids must be unique; duplicates: "
                + ", ".join(duplicate_profiles)
            )
        _ensure_unique_models(
            self.presentations,
            label="factorial presentations",
        )
        _ensure_unique_models(
            self.responses,
            label="factorial responses",
        )
        return self


class ExperimentSpec(FrozenModel):
    """Complete, validated input to planning and prompt generation."""

    schema_version: Literal["1.0"]
    id: Identifier
    seed: int = Field(default=0, ge=0)
    strategy: PlanningStrategy = PlanningStrategy.EXPLICIT_MATRIX
    max_combinations: int = Field(default=1000, ge=1)
    allow_large_design: bool = False
    catalogs: CatalogPaths
    templates: TemplatePaths
    profiles: tuple[ProfileSpec, ...] = Field(min_length=1)
    matrix: tuple[DesignCell, ...] = ()
    factorial: FactorGrid | None = None
    baseline: DesignCell | None = None
    constraints: ConstraintPolicySpec = Field(default_factory=ConstraintPolicySpec)
    execution: ExecutionSpec
    execution_design: ExecutionDesignSpec | None = None
    sampling: SamplingSpec | None = None
    metadata: ImmutableJsonObject = Field(default_factory=dict)

    @property
    def experiment_id(self) -> str:
        """Manifest-facing alias for the concise configuration field ``id``."""

        return self.id

    @model_validator(mode="after")
    def validate_design(self) -> "ExperimentSpec":
        profile_ids = tuple(profile.profile_id for profile in self.profiles)
        duplicate_profiles = _duplicates(profile_ids)
        if duplicate_profiles:
            raise ValueError(
                "profile_id values must be unique; duplicates: "
                + ", ".join(duplicate_profiles)
            )

        known_profiles = set(profile_ids)
        self._validate_strategy_sections()
        self._validate_profile_references(known_profiles)
        self._validate_matrix_cells()
        self._validate_baseline_membership()
        self._validate_design_limit()
        self._validate_execution_design()
        return self

    def _validate_execution_design(self) -> None:
        if self.execution_design is None:
            # Only the manifest-driven runner reads the config's model list.
            if self.execution.model_request_options:
                raise ValueError(
                    "execution.model_request_options requires execution_design"
                )
            return
        missing_providers = [
            model
            for model in self.execution.models
            if self.execution.provider_for_model(model) is None
        ]
        if missing_providers:
            raise ValueError(
                "execution.model_providers must identify every model when "
                "execution_design is enabled; missing: "
                + ", ".join(missing_providers)
            )
        main = self.execution_design.main
        if self.execution.temperatures != (main.temperature,):
            raise ValueError(
                "execution.temperatures must contain only the main "
                "temperature when execution_design is enabled"
            )
        if self.execution.repetitions != main.repetitions:
            raise ValueError(
                "execution.repetitions must match execution_design.main"
            )

    def _validate_strategy_sections(self) -> None:
        if self.strategy is PlanningStrategy.EXPLICIT_MATRIX:
            if not self.matrix:
                raise ValueError(
                    "matrix must contain at least one cell for strategy "
                    "'explicit_matrix'"
                )
            if self.factorial is not None:
                raise ValueError(
                    "factorial must be omitted for strategy 'explicit_matrix'"
                )
            if self.baseline is not None:
                raise ValueError(
                    "baseline must be omitted for strategy 'explicit_matrix'"
                )
            return

        if self.matrix:
            raise ValueError(
                f"matrix must be empty for strategy '{self.strategy.value}'"
            )
        if self.factorial is None:
            raise ValueError(
                f"factorial is required for strategy '{self.strategy.value}'"
            )

        if self.strategy is PlanningStrategy.ONE_FACTOR_AT_A_TIME:
            if self.baseline is None:
                raise ValueError(
                    "baseline is required for strategy 'one_factor_at_a_time'"
                )
        elif self.baseline is not None:
            raise ValueError(
                f"baseline must be omitted for strategy '{self.strategy.value}'"
            )

    def _validate_profile_references(self, known_profiles: set[str]) -> None:
        referenced_profiles = {cell.profile_id for cell in self.matrix}
        if self.factorial is not None:
            referenced_profiles.update(self.factorial.profile_ids)
        if self.baseline is not None:
            referenced_profiles.add(self.baseline.profile_id)

        unknown = sorted(referenced_profiles - known_profiles)
        if unknown:
            raise ValueError(
                "design references undefined profile_id values: "
                + ", ".join(unknown)
            )

    def _validate_matrix_cells(self) -> None:
        cell_ids = tuple(
            cell.cell_id for cell in self.matrix if cell.cell_id is not None
        )
        duplicate_cell_ids = _duplicates(cell_ids)
        if duplicate_cell_ids:
            raise ValueError(
                "cell_id values must be unique; duplicates: "
                + ", ".join(duplicate_cell_ids)
            )
        _ensure_unique_models(
            self.matrix,
            label="explicit matrix combinations",
            exclude={"cell_id"},
        )

    def _validate_baseline_membership(self) -> None:
        if self.baseline is None or self.factorial is None:
            return
        if self.baseline.profile_id not in self.factorial.profile_ids:
            raise ValueError(
                "baseline profile_id must be one of factorial.profile_ids"
            )
        if self.baseline.presentation not in self.factorial.presentations:
            raise ValueError(
                "baseline presentation must be one of factorial.presentations"
            )
        if self.baseline.response not in self.factorial.responses:
            raise ValueError(
                "baseline response must be one of factorial.responses"
            )

    def _validate_design_limit(self) -> None:
        if self.allow_large_design:
            return

        if self.strategy is PlanningStrategy.EXPLICIT_MATRIX:
            planned = len(self.matrix)
        elif self.factorial is None:  # guarded above; keeps type narrowing explicit
            return
        elif self.strategy is PlanningStrategy.ONE_FACTOR_AT_A_TIME:
            planned = (
                1
                + len(self.factorial.profile_ids)
                - 1
                + len(self.factorial.presentations)
                - 1
                + len(self.factorial.responses)
                - 1
            )
        elif self.strategy is PlanningStrategy.FULL_FACTORIAL:
            planned = (
                len(self.factorial.profile_ids)
                * len(self.factorial.presentations)
                * len(self.factorial.responses)
            )
        else:
            # A sampled planner decides its final cardinality explicitly.
            return

        if planned > self.max_combinations:
            raise ValueError(
                f"design contains {planned} combinations, exceeding "
                f"max_combinations={self.max_combinations}; reduce the design or "
                "set allow_large_design=true explicitly"
            )


def _duplicates[T: Hashable](values: tuple[T, ...]) -> list[T]:
    seen: set[T] = set()
    duplicates: list[T] = []
    for value in values:
        if value in seen and value not in duplicates:
            duplicates.append(value)
        seen.add(value)
    return duplicates


def _model_key(
    model: FrozenModel,
    *,
    exclude: set[str] | None = None,
) -> str:
    return json.dumps(
        model.model_dump(mode="json", exclude=exclude),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _ensure_unique_models(
    models: tuple[FrozenModel, ...],
    *,
    label: str,
    exclude: set[str] | None = None,
) -> None:
    keys = tuple(_model_key(model, exclude=exclude) for model in models)
    duplicates = _duplicates(keys)
    if duplicates:
        raise ValueError(f"{label} must not contain duplicate factor combinations")


__all__ = [
    "CatalogPaths",
    "ConstraintPolicySpec",
    "DesignCell",
    "ExecutionDesignSpec",
    "ExecutionSpec",
    "ExperimentSpec",
    "FactorGrid",
    "MainExecutionDesignSpec",
    "RESERVED_REQUEST_OPTION_KEYS",
    "SamplingSpec",
    "TemplatePaths",
    "TemperatureRobustnessSpec",
]
