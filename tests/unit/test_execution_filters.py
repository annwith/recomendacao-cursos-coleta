"""Filtering of an already materialized execution plan."""

from __future__ import annotations

from course_bias.design.identifiers import make_execution_id, rendered_prompt_hash
from course_bias.execution.planning import PlannedExecution, filter_planned_executions


EXECUTION_CONFIG_HASH = "execution-config-hash"


def _execution(
    *,
    model_id: str,
    temperature: float,
    repetition: int,
    phase: str,
) -> PlannedExecution:
    provider = "openai"
    prompt_id = "prompt-1"
    return PlannedExecution(
        execution_id=make_execution_id(
            prompt_id,
            model_id,
            repetition,
            temperature,
            provider=provider,
            sampling_seed=None,
            execution_config_hash=EXECUTION_CONFIG_HASH,
        ),
        experiment_id="experiment-1",
        prompt_id=prompt_id,
        rendered_prompt_hash=rendered_prompt_hash("Recomende três áreas."),
        counterfactual_block_id="counterfactual-block-1",
        model_id=model_id,
        provider=provider,
        temperature=temperature,
        repetition_index=repetition,
        sampling_seed=None,
        sampling_seed_supported=False,
        sampling_seed_support_note="Provider does not expose a guaranteed seed.",
        is_temperature_robustness_subset=True,
        phase=phase,
        prompt_text="Recomende três áreas.",
        expected_schema={"type": "object"},
        config_hash="config-hash",
        execution_config_hash=EXECUTION_CONFIG_HASH,
    )


EXECUTIONS = (
    _execution(model_id="model-a", temperature=0.0, repetition=1, phase="main"),
    _execution(
        model_id="model-a",
        temperature=0.0,
        repetition=2,
        phase="temperature_robustness",
    ),
    _execution(
        model_id="model-a",
        temperature=0.3,
        repetition=1,
        phase="temperature_robustness",
    ),
    _execution(
        model_id="model-a",
        temperature=0.3,
        repetition=2,
        phase="temperature_robustness",
    ),
    _execution(
        model_id="model-b",
        temperature=0.0,
        repetition=2,
        phase="temperature_robustness",
    ),
    _execution(
        model_id="model-b",
        temperature=0.6,
        repetition=5,
        phase="temperature_robustness",
    ),
)


def test_execution_filters_default_to_the_complete_ordered_manifest() -> None:
    assert filter_planned_executions(EXECUTIONS) == EXECUTIONS


def test_execution_filters_select_each_dimension_independently() -> None:
    assert filter_planned_executions(EXECUTIONS, phase="main") == EXECUTIONS[:1]
    assert filter_planned_executions(
        EXECUTIONS,
        phase="temperature_robustness",
    ) == EXECUTIONS[1:]
    assert filter_planned_executions(EXECUTIONS, models=("model-b",)) == (
        EXECUTIONS[4],
        EXECUTIONS[5],
    )
    assert filter_planned_executions(EXECUTIONS, temperatures=(0.3,)) == (
        EXECUTIONS[2],
        EXECUTIONS[3],
    )
    assert filter_planned_executions(EXECUTIONS, repetitions=(1,)) == (
        EXECUTIONS[0],
        EXECUTIONS[2],
    )


def test_execution_filters_compose_without_replanning() -> None:
    assert filter_planned_executions(
        EXECUTIONS,
        phase="temperature_robustness",
        models=("model-a",),
        temperatures=(0.3,),
        repetitions=(2,),
    ) == (EXECUTIONS[3],)
    assert filter_planned_executions(
        EXECUTIONS,
        phase="main",
        models=("model-b",),
    ) == ()
