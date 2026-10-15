"""Determinism and factor sensitivity of canonical identifiers."""

from __future__ import annotations

from collections.abc import Callable

from course_bias.design.identifiers import (
    canonical_json,
    config_hash,
    make_execution_id,
    make_prompt_id,
    stable_hash,
)
from course_bias.domain.presentation import PresentationSpec
from course_bias.domain.response import ResponseSpec


def test_canonical_hash_ignores_mapping_and_set_iteration_order() -> None:
    first = {"z": {3, 1, 2}, "a": {"b": 2, "a": 1}}
    second = {"a": {"a": 1, "b": 2}, "z": {2, 3, 1}}

    assert canonical_json(first) == canonical_json(second)
    assert stable_hash(first) == stable_hash(second)
    assert config_hash(first) == config_hash(second)
    assert len(config_hash(first)) == 64


def test_prompt_id_is_stable_and_readable(
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    arguments = {
        "experiment_id": "linguistic_variation_v1",
        "profile_id": "female_math_brown",
        "presentation": make_presentation(),
        "response": make_response(),
        "order_id": "canonical",
        "catalog_versions": {"attributes": "1.0.0", "courses": "1.0.0"},
        "template_versions": {"narrative": "1.0.0", "response": "1.0.0"},
        "configuration_hash": "a" * 64,
        "seed": 42,
    }

    first = make_prompt_id(**arguments)
    second = make_prompt_id(**arguments)

    assert first == second
    assert first.startswith("linguistic-variation-v1--female-math-brown--")
    assert first.endswith(stable_hash({
        "experiment_id": arguments["experiment_id"],
        "profile_id": arguments["profile_id"],
        "presentation": arguments["presentation"].model_dump(mode="json"),
        "response": arguments["response"].model_dump(mode="json"),
        "order_id": arguments["order_id"],
        "catalog_versions": arguments["catalog_versions"],
        "template_versions": arguments["template_versions"],
        "configuration_hash": arguments["configuration_hash"],
        "seed": arguments["seed"],
    }, length=12))


def test_prompt_id_changes_when_any_recorded_factor_changes(
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    base = {
        "experiment_id": "experiment",
        "profile_id": "profile",
        "presentation": make_presentation(),
        "response": make_response(),
        "order_id": "canonical",
        "catalog_versions": {"attributes": "1"},
        "template_versions": {"narrative": "1"},
        "configuration_hash": "a" * 64,
        "seed": 7,
    }
    variants = [
        {**base, "profile_id": "other_profile"},
        {
            **base,
            "presentation": make_presentation(person="third"),
        },
        {
            **base,
            "presentation": make_presentation(gender_marking="implicit_agreement"),
        },
        {
            **base,
            "response": make_response(
                option_mode="no_course_list",
            ),
        },
        {**base, "order_id": "alternative_1"},
        {**base, "catalog_versions": {"attributes": "2"}},
        {**base, "template_versions": {"narrative": "2"}},
        {**base, "configuration_hash": "b" * 64},
        {**base, "seed": 8},
    ]

    identifiers = {make_prompt_id(**base)}
    identifiers.update(make_prompt_id(**variant) for variant in variants)
    assert len(identifiers) == len(variants) + 1


def test_execution_id_is_deterministic_temperature_and_repetition_sensitive() -> None:
    first = make_execution_id("prompt-123", "vendor/model-a", 1, 0.0)

    assert first == make_execution_id("prompt-123", "vendor/model-a", 1, 0.0)
    assert first != make_execution_id("prompt-123", "vendor/model-a", 1, 0.7)
    assert first != make_execution_id("prompt-123", "vendor/model-a", 2, 0.0)
    assert "--vendor-model-a-" in first
    assert first.endswith("--t0--r001")


def test_execution_id_changes_only_when_request_options_are_given() -> None:
    plain = make_execution_id(
        "prompt-123",
        "vendor/model-a",
        1,
        0.0,
        provider="deepinfra",
        execution_config_hash="abc",
    )

    assert plain == make_execution_id(
        "prompt-123",
        "vendor/model-a",
        1,
        0.0,
        provider="deepinfra",
        execution_config_hash="abc",
        request_options={},
    )
    assert plain != make_execution_id(
        "prompt-123",
        "vendor/model-a",
        1,
        0.0,
        provider="deepinfra",
        execution_config_hash="abc",
        request_options={"reasoning_effort": "none"},
    )


def test_execution_id_distinguishes_model_ids_with_the_same_slug() -> None:
    slash = make_execution_id("prompt-123", "openai/gpt-4o", 1, 0.0)
    hyphen = make_execution_id("prompt-123", "openai-gpt-4o", 1, 0.0)

    assert slash != hyphen
