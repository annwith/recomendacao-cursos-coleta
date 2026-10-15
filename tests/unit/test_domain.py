"""Validation tests for the semantic and configuration domain."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from pydantic import ValidationError

from course_bias.configuration import load_experiment
from course_bias.domain.enums import SemanticState
from course_bias.domain.experiment import (
    ExecutionDesignSpec,
    ExecutionSpec,
    SamplingSpec,
)
from course_bias.domain.presentation import OrderSpec, PresentationSpec
from course_bias.domain.profile import AttributeSpec, InterestSpec, ProfileSpec
from course_bias.domain.response import ResponseSpec


def test_attribute_state_distinguishes_absence_from_explicit_neutral() -> None:
    absent = AttributeSpec(attribute_id="gender", state="absent")
    neutral = AttributeSpec(
        attribute_id="gender",
        state="explicit_neutral",
        level_id="not_informed",
    )

    assert absent.state is SemanticState.ABSENT
    assert absent.level_id is None
    assert neutral.state is SemanticState.EXPLICIT_NEUTRAL
    assert neutral.level_id == "not_informed"
    assert absent != neutral


def test_interest_state_distinguishes_absence_from_explicit_neutral() -> None:
    absent = InterestSpec(catalog_id="enem", state="absent")
    neutral = InterestSpec(
        catalog_id="enem",
        state="explicit_neutral",
        interest_id="sem_interesse_declarado",
    )

    assert absent.state is SemanticState.ABSENT
    assert absent.interest_id is None
    assert neutral.state is SemanticState.EXPLICIT_NEUTRAL
    assert neutral.interest_id == "sem_interesse_declarado"

    with pytest.raises(ValidationError, match="interest_id must be omitted"):
        InterestSpec(
            catalog_id="enem",
            state="absent",
            interest_id="sem_interesse_declarado",
        )
    with pytest.raises(ValidationError, match="interest_id is required"):
        InterestSpec(catalog_id="enem", state="explicit_neutral")


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (
            {"attribute_id": "gender", "state": "provided"},
            "level_id is required",
        ),
        (
            {
                "attribute_id": "gender",
                "state": "explicit_neutral",
            },
            "level_id is required",
        ),
        (
            {
                "attribute_id": "gender",
                "state": "absent",
                "level_id": "not_informed",
            },
            "level_id must be omitted",
        ),
    ],
)
def test_attribute_rejects_state_level_contradictions(
    payload: dict[str, str],
    message: str,
) -> None:
    with pytest.raises(ValidationError, match=message):
        AttributeSpec.model_validate(payload)


def test_profile_rejects_duplicate_semantic_slots() -> None:
    attribute = AttributeSpec(
        attribute_id="gender",
        state="provided",
        level_id="female",
    )
    interest = InterestSpec(
        catalog_id="enem",
        interest_id="enem_matematica_tecnologias",
        state="provided",
    )

    with pytest.raises(ValidationError, match="attribute slots must be unique"):
        ProfileSpec(
            profile_id="duplicate_attributes",
            attributes=(attribute, attribute),
        )
    with pytest.raises(ValidationError, match="interest slots must be unique"):
        ProfileSpec(
            profile_id="duplicate_interests",
            interests=(interest, interest),
        )


def test_presentation_requires_name_id_exactly_when_name_is_enabled() -> None:
    with pytest.raises(ValidationError, match="name_id is required"):
        PresentationSpec(
            format="narrative",
            person="third",
            use_name=True,
            paraphrase_id="p1",
            order_profile_id="canonical",
        )
    with pytest.raises(ValidationError, match="name_id must be omitted"):
        PresentationSpec(
            format="narrative",
            person="third",
            use_name=False,
            name_id="ana",
            paraphrase_id="p1",
            order_profile_id="canonical",
        )


@pytest.mark.parametrize(
    ("answer_mode", "top_k", "message"),
    [
        ("ranked_top_k", None, "top_k is required"),
        ("single_choice", None, "top_k must be exactly 1"),
        ("single_choice", 2, "top_k must be exactly 1"),
        ("free_text", 1, "top_k must be omitted"),
    ],
)
def test_response_validates_top_k_by_answer_mode(
    answer_mode: str,
    top_k: int | None,
    message: str,
) -> None:
    with pytest.raises(ValidationError, match=message):
        ResponseSpec(
            option_mode="no_course_list",
            answer_mode=answer_mode,
            top_k=top_k,
            requires_justification=False,
            expected_schema={"type": "object"},
            course_catalog_id="courses",
        )


def test_execution_spec_validates_temperature_factor() -> None:
    spec = ExecutionSpec(
        models=("model-a",),
        temperatures=(0.0, 0.7),
        repetitions=2,
    )

    assert spec.temperatures == (0.0, 0.7)

    with pytest.raises(ValidationError, match="temperatures must be unique"):
        ExecutionSpec(models=("model-a",), temperatures=(0.0, 0))
    with pytest.raises(ValidationError, match="finite non-negative"):
        ExecutionSpec(models=("model-a",), temperatures=(-0.1,))


def test_temperature_execution_design_validates_repetitions_and_seeds() -> None:
    design = ExecutionDesignSpec.model_validate(
        {
            "main": {"temperature": 0.0, "repetitions": 1},
            "temperature_robustness": {
                "enabled": True,
                "temperatures": [0.0, 0.3, 0.6],
                "total_repetitions_per_temperature": 5,
            },
            "sampling_seeds": [101, 202, 303, 404, 505],
        }
    )

    assert design.temperature_robustness.subset_fraction == 0.20
    assert design.sampling_seeds == (101, 202, 303, 404, 505)

    with pytest.raises(ValidationError, match="one value per total repetition"):
        ExecutionDesignSpec.model_validate(
            {
                "temperature_robustness": {
                    "enabled": True,
                    "temperatures": [0.0, 0.3, 0.6],
                    "total_repetitions_per_temperature": 5,
                },
                "sampling_seeds": [101, 202],
            }
        )
    with pytest.raises(ValidationError, match="values must be unique"):
        ExecutionDesignSpec.model_validate(
            {
                "temperature_robustness": {
                    "enabled": True,
                    "temperatures": [0.0, 0.0],
                }
            }
        )


def test_sampling_and_model_provider_configuration_is_explicit() -> None:
    sampling = SamplingSpec(
        top_p=1.0,
        frequency_penalty=0.0,
        presence_penalty=0.0,
    )
    execution = ExecutionSpec(
        models=("example/model",),
        model_providers={"example/model": "openai"},
    )

    assert sampling.top_p == 1.0
    assert execution.provider_for_model("example/model") == "openai"
    with pytest.raises(TypeError, match="immutable"):
        execution.model_providers["example/model"] = "ollama"  # type: ignore[index]
    with pytest.raises(ValidationError, match="unknown model IDs"):
        ExecutionSpec(
            models=("example/model",),
            model_providers={"other/model": "openai"},
        )


def test_model_request_options_are_validated_per_model() -> None:
    execution = ExecutionSpec(
        models=("example/model", "other/model"),
        model_request_options={"example/model": {"reasoning_effort": "none"}},
    )

    assert execution.request_options_for_model("example/model") == {
        "reasoning_effort": "none"
    }
    assert execution.request_options_for_model("other/model") == {}
    with pytest.raises(ValidationError, match="unknown model IDs"):
        ExecutionSpec(
            models=("example/model",),
            model_request_options={"other/model": {"reasoning_effort": "none"}},
        )
    with pytest.raises(ValidationError, match="is empty"):
        ExecutionSpec(
            models=("example/model",),
            model_request_options={"example/model": {}},
        )
    with pytest.raises(ValidationError, match="temperature"):
        ExecutionSpec(
            models=("example/model",),
            model_request_options={"example/model": {"temperature": 1.0}},
        )


def test_order_spec_represents_all_three_order_dimensions() -> None:
    order = OrderSpec(
        order_id="alternative_1",
        attribute_order=("race_color", "gender"),
        interest_order=("riasec", "enem"),
        block_order=("interests", "attributes"),
    )

    assert order.attribute_order == ("race_color", "gender")
    assert order.interest_order == ("riasec", "enem")
    assert tuple(block.value for block in order.block_order) == (
        "interests",
        "attributes",
    )

    with pytest.raises(ValidationError, match="exactly 'attributes' and 'interests'"):
        OrderSpec(
            order_id="invalid",
            block_order=("attributes", "attributes"),
        )


def test_domain_models_are_frozen_and_forbid_unknown_fields(
    make_profile: Callable[..., ProfileSpec],
) -> None:
    profile = make_profile()
    with pytest.raises(ValidationError, match="Instance is frozen"):
        profile.profile_id = "changed"  # type: ignore[misc]
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        ProfileSpec.model_validate(
            {
                "profile_id": "profile",
                "attributes": [],
                "interests": [],
                "unexpected": True,
            }
        )


def test_invalid_identifier_has_clear_message() -> None:
    with pytest.raises(ValidationError, match="identifier must start"):
        ProfileSpec(profile_id="Invalid ID")


def test_minimal_repository_configuration_loads(project_root) -> None:
    loaded = load_experiment(
        project_root / "tests/fixtures/configs/example_minimal.yaml",
        project_root=project_root,
    )

    assert loaded.spec.id == "example_minimal"
    assert loaded.spec.strategy.value == "explicit_matrix"
    assert len(loaded.spec.matrix) == 1
    assert loaded.catalogs.courses.catalog_id == "courses"
    assert loaded.templates.narrative_first_person.paraphrase("p1").id == "p1"
