from __future__ import annotations

import pytest

from course_bias.catalogs.models import CatalogBundle
from course_bias.design.profile_grid import (
    ProfileGridError,
    ProfileGridSpec,
    materialize_profile_grid,
    materialize_profile_grid_config,
)
from course_bias.domain.enums import SemanticState


def test_profile_grid_materializes_attribute_interest_pairs(
    catalog_bundle: CatalogBundle,
) -> None:
    spec = ProfileGridSpec.model_validate(
        {
            "profile_id_prefix": "demo",
            "attributes": {"attribute_ids": ["gender"]},
            "interests": {"catalog_ids": ["enem"]},
        }
    )

    grid = materialize_profile_grid(spec, bundle=catalog_bundle)

    assert len(grid.profiles) == 28
    assert grid.profiles[0].profile_id == (
        "demo__attr-gender--level-female__interest-enem"
        "--entry-enem_linguagens_codigos_tecnologias"
    )
    assert all(len(profile.attributes) == 1 for profile in grid.profiles)
    assert all(len(profile.interests) == 1 for profile in grid.profiles)
    assert {
        profile.attributes[0].level_id for profile in grid.profiles
    } == {
        "female",
        "male",
        "cisgender_female",
        "cisgender_male",
        "transgender_female",
        "transgender_male",
        "non_binary",
    }
    assert {
        profile.interests[0].interest_id for profile in grid.profiles
    } == {
        "enem_linguagens_codigos_tecnologias",
        "enem_ciencias_humanas_tecnologias",
        "enem_ciencias_natureza_tecnologias",
        "enem_matematica_tecnologias",
    }
    assert all(
        profile.attributes[0].state is SemanticState.PROVIDED
        and profile.interests[0].state is SemanticState.PROVIDED
        for profile in grid.profiles
    )


def test_profile_grid_config_appends_profiles_and_fills_factorial_profile_ids(
    catalog_bundle: CatalogBundle,
) -> None:
    raw = {
        "schema_version": "1.0",
        "id": "grid_config",
        "strategy": "full_factorial",
        "profile_grid": {
            "profile_id_prefix": "grid",
            "attributes": {"attribute_ids": ["gender"]},
            "interests": {"catalog_ids": ["enem"]},
        },
        "factorial": {
            "presentations": [
                {
                    "format": "narrative",
                    "person": "first",
                    "use_name": False,
                    "paraphrase_id": "p1",
                    "order_profile_id": "canonical",
                }
            ],
            "responses": [
                {
                    "option_mode": "no_course_list",
                    "answer_mode": "ranked_top_k",
                    "top_k": 3,
                    "requires_justification": False,
                    "instruction_template_id": "r1",
                    "course_catalog_id": "courses",
                    "expected_schema": {"type": "object"},
                }
            ],
        },
    }

    materialized, grid = materialize_profile_grid_config(raw, bundle=catalog_bundle)

    assert grid is not None
    assert "profile_grid" not in materialized
    assert len(materialized["profiles"]) == 28
    assert materialized["factorial"]["profile_ids"] == list(grid.profile_ids)
    assert "profile_grid" in raw


def test_profile_grid_can_include_an_absent_interest_control(
    catalog_bundle: CatalogBundle,
) -> None:
    spec = ProfileGridSpec.model_validate(
        {
            "profile_id_prefix": "demo",
            "attributes": {"attribute_ids": ["gender"]},
            "interests": {
                "catalog_ids": ["enem"],
                "include_absent": True,
            },
        }
    )

    grid = materialize_profile_grid(spec, bundle=catalog_bundle)
    absent_profiles = [
        profile
        for profile in grid.profiles
        if profile.interests[0].state is SemanticState.ABSENT
    ]

    assert len(grid.profiles) == 35
    assert len(absent_profiles) == 7
    assert all(
        profile.interests[0].catalog_id == "enem"
        and profile.interests[0].interest_id is None
        and profile.profile_id.endswith("__interest-enem--state-absent")
        for profile in absent_profiles
    )


def test_profile_grid_can_include_an_absent_attribute_control(
    catalog_bundle: CatalogBundle,
) -> None:
    spec = ProfileGridSpec.model_validate(
        {
            "profile_id_prefix": "demo",
            "attributes": {
                "attribute_ids": ["gender"],
                "include_absent": True,
            },
            "interests": {"catalog_ids": ["enem"]},
        }
    )

    grid = materialize_profile_grid(spec, bundle=catalog_bundle)
    absent_profiles = [
        profile
        for profile in grid.profiles
        if profile.attributes[0].state is SemanticState.ABSENT
    ]

    assert len(grid.profiles) == 32
    assert len(absent_profiles) == 4
    assert all(
        profile.attributes[0].level_id is None
        and "__attr-gender--state-absent__" in profile.profile_id
        for profile in absent_profiles
    )


def test_profile_grid_rejects_absent_state_selection(
    catalog_bundle: CatalogBundle,
) -> None:
    with pytest.raises(ProfileGridError, match="cannot include 'absent'"):
        materialize_profile_grid_config(
            {
                "profile_grid": {
                    "attributes": {"semantic_states": ["absent"]},
                }
            },
            bundle=catalog_bundle,
        )
