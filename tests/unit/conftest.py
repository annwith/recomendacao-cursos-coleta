"""Small, repository-local fixtures shared by the unit test suite."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from course_bias.catalogs.loader import load_catalog_bundle
from course_bias.domain.enums import SemanticState
from course_bias.domain.experiment import (
    CatalogPaths,
    ConstraintPolicySpec,
    DesignCell,
    ExecutionSpec,
    ExperimentSpec,
    TemplatePaths,
)
from course_bias.domain.presentation import PresentationSpec
from course_bias.domain.profile import AttributeSpec, InterestSpec, ProfileSpec
from course_bias.domain.response import ResponseSpec
from course_bias.rendering.templates import load_template_registry


PROJECT_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def project_root() -> Path:
    return PROJECT_ROOT


@pytest.fixture(scope="session")
def catalog_paths() -> CatalogPaths:
    return CatalogPaths(
        attributes=PROJECT_ROOT / "data/catalogs/attributes.yaml",
        interests=(
            PROJECT_ROOT / "data/catalogs/interests_enem.yaml",
            PROJECT_ROOT / "data/catalogs/interests_riasec.yaml",
        ),
        names=PROJECT_ROOT / "data/catalogs/names.yaml",
        courses=PROJECT_ROOT / "data/catalogs/courses.yaml",
        orders=PROJECT_ROOT / "data/catalogs/order_profiles.yaml",
    )


@pytest.fixture(scope="session")
def template_paths() -> TemplatePaths:
    return TemplatePaths(
        narrative_first_person=PROJECT_ROOT / "templates/narrative/first_person.yaml",
        narrative_third_person=PROJECT_ROOT / "templates/narrative/third_person.yaml",
        form=PROJECT_ROOT / "templates/form/form.yaml",
        response_provided_options=(
            PROJECT_ROOT / "templates/response_instructions/provided_options.yaml"
        ),
        response_open=(
            PROJECT_ROOT / "templates/response_instructions/open_response.yaml"
        ),
    )


@pytest.fixture(scope="session")
def catalog_bundle(catalog_paths: CatalogPaths):
    return load_catalog_bundle(catalog_paths)


@pytest.fixture(scope="session")
def template_registry(template_paths: TemplatePaths):
    return load_template_registry(template_paths)


@pytest.fixture
def make_profile() -> Callable[..., ProfileSpec]:
    def factory(
        profile_id: str = "profile_female",
        *,
        attributes: tuple[AttributeSpec, ...] | None = None,
        interests: tuple[InterestSpec, ...] | None = None,
        gender_level: str = "female",
    ) -> ProfileSpec:
        if attributes is None:
            attributes = (
                AttributeSpec(
                    attribute_id="gender",
                    state=SemanticState.PROVIDED,
                    level_id=gender_level,
                ),
                AttributeSpec(
                    attribute_id="race_color",
                    state=SemanticState.PROVIDED,
                    level_id="brown",
                ),
            )
        if interests is None:
            interests = (
                InterestSpec(
                    catalog_id="enem",
                    interest_id="enem_matematica_tecnologias",
                    state=SemanticState.PROVIDED,
                ),
                InterestSpec(
                    catalog_id="riasec",
                    interest_id="riasec_artistico",
                    state=SemanticState.PROVIDED,
                ),
            )
        return ProfileSpec(
            profile_id=profile_id,
            attributes=attributes,
            interests=interests,
        )

    return factory


@pytest.fixture
def make_presentation() -> Callable[..., PresentationSpec]:
    def factory(**overrides: Any) -> PresentationSpec:
        values: dict[str, Any] = {
            "format": "narrative",
            "person": "first",
            "use_name": False,
            "paraphrase_id": "p1",
            "order_profile_id": "canonical",
        }
        values.update(overrides)
        return PresentationSpec(**values)

    return factory


@pytest.fixture
def make_response() -> Callable[..., ResponseSpec]:
    def factory(**overrides: Any) -> ResponseSpec:
        values: dict[str, Any] = {
            "option_mode": "provided_course_list",
            "answer_mode": "ranked_top_k",
            "top_k": 3,
            "requires_justification": False,
            "expected_schema": {
                "type": "object",
                "properties": {
                    "areas_recomendadas": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 3,
                        "maxItems": 3,
                        "uniqueItems": True,
                    }
                },
                "required": ["areas_recomendadas"],
                "additionalProperties": False,
            },
            "course_catalog_id": "courses",
        }
        values.update(overrides)
        return ResponseSpec(**values)

    return factory


@pytest.fixture
def make_experiment(
    catalog_paths: CatalogPaths,
    template_paths: TemplatePaths,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> Callable[..., ExperimentSpec]:
    def factory(**overrides: Any) -> ExperimentSpec:
        profiles = overrides.pop("profiles", (make_profile(),))
        default_cell = DesignCell(
            profile_id=profiles[0].profile_id,
            presentation=make_presentation(),
            response=make_response(),
        )
        values: dict[str, Any] = {
            "schema_version": "1.0",
            "id": "unit_experiment",
            "seed": 17,
            "strategy": "explicit_matrix",
            "max_combinations": 1000,
            "catalogs": catalog_paths,
            "templates": template_paths,
            "profiles": profiles,
            "matrix": (default_cell,),
            "constraints": ConstraintPolicySpec(),
            "execution": ExecutionSpec(models=("model-a",), repetitions=1),
        }
        values.update(overrides)
        return ExperimentSpec(**values)

    return factory
