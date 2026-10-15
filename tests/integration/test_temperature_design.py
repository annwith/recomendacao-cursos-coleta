"""End-to-end checks for the ENEM temperature-robustness execution design."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path

import pytest
import yaml

from course_bias.configuration import ConfigurationError, load_experiment
from course_bias.design.planner import plan_experiment
import course_bias.execution.manifest as manifest_module
from course_bias.execution.manifest import (
    planning_artifact_paths,
    read_counterfactual_blocks,
    read_execution_audit,
    read_existing_temperature_subset,
    read_planned_executions,
    read_temperature_subset,
    read_temperature_summary,
    write_temperature_planning_artifacts,
)
from course_bias.execution.planning import (
    ExecutionPlanningError,
    audit_temperature_execution_plan,
    plan_temperature_executions,
)
from course_bias.generation.generator import generate_prompts
from course_bias.generation.manifest import ManifestError


PROJECT_ROOT = Path(__file__).resolve().parents[2]
GENDER_ENEM_CONFIG = (
    PROJECT_ROOT / "tests" / "fixtures" / "configs" / "gender_marking_enem_v1.yaml"
)
PROMPT_TEXTS_SHA256 = (
    "4a41107b07b863ab9a3b95dc74dda65dcc362d2cdd628b30b559a44fdef4e628"
)


@pytest.fixture(scope="session")
def gender_temperature_case():
    loaded = load_experiment(GENDER_ENEM_CONFIG)
    prompt_plan = plan_experiment(
        loaded.spec,
        bundle=loaded.catalogs,
        templates=loaded.templates,
    )
    records = generate_prompts(
        prompt_plan,
        bundle=loaded.catalogs,
        templates=loaded.templates,
        config_hash=loaded.config_hash,
        prompt_design_hash=loaded.prompt_design_hash,
    )
    execution_plan = plan_temperature_executions(
        records,
        spec=loaded.spec,
        config_hash=loaded.config_hash,
    )
    return loaded, records, execution_plan


def _different_seed_plan(loaded, records):
    assert loaded.spec.execution_design is not None
    robustness = loaded.spec.execution_design.temperature_robustness.model_copy(
        update={"selection_seed": 20260804}
    )
    design = loaded.spec.execution_design.model_copy(
        update={"temperature_robustness": robustness}
    )
    spec = loaded.spec.model_copy(update={"execution_design": design})
    return plan_temperature_executions(
        records,
        spec=spec,
        config_hash=loaded.config_hash,
    )


def test_main_has_one_t0_r1_execution_per_prompt_and_model(
    gender_temperature_case,
) -> None:
    loaded, records, execution_plan = gender_temperature_case
    main = tuple(row for row in execution_plan.executions if row.phase == "main")

    assert len(records) == len(main) == 720
    assert {row.prompt_id for row in main} == {record.prompt_id for record in records}
    assert Counter(row.prompt_id for row in main) == Counter(
        {record.prompt_id: 1 for record in records}
    )
    assert {row.model_id for row in main} == set(loaded.spec.execution.models)
    assert {row.temperature for row in main} == {0.0}
    assert {row.repetition_index for row in main} == {1}


def test_prompts_outside_and_inside_the_subset_expand_as_designed(
    gender_temperature_case,
) -> None:
    _, records, execution_plan = gender_temperature_case
    selected_prompt_ids = {
        prompt_id
        for subset_row in execution_plan.subset
        for prompt_id in subset_row.prompt_ids
    }
    outside_prompt_id = next(
        record.prompt_id
        for record in records
        if record.prompt_id not in selected_prompt_ids
    )
    outside = tuple(
        row
        for row in execution_plan.executions
        if row.prompt_id == outside_prompt_id
    )
    assert len(outside) == 1
    assert outside[0].phase == "main"
    assert outside[0].temperature == 0.0
    assert outside[0].repetition_index == 1
    assert not outside[0].is_temperature_robustness_subset

    inside_prompt_id = execution_plan.subset[0].prompt_ids[0]
    inside = tuple(
        row
        for row in execution_plan.executions
        if row.prompt_id == inside_prompt_id
    )
    assert len(inside) == 15
    assert Counter(row.temperature for row in inside) == {
        0.0: 5,
        0.3: 5,
        0.6: 5,
    }
    for temperature in (0.0, 0.3, 0.6):
        assert {
            row.repetition_index
            for row in inside
            if row.temperature == temperature
        } == {1, 2, 3, 4, 5}
    main_t0_r1 = [
        row
        for row in inside
        if row.temperature == 0.0 and row.repetition_index == 1
    ]
    assert len(main_t0_r1) == 1
    assert main_t0_r1[0].phase == "main"
    assert Counter(row.phase for row in inside) == {
        "main": 1,
        "temperature_robustness": 14,
    }
    assert all(row.is_temperature_robustness_subset for row in inside)


def test_subset_selects_whole_blocks_and_is_shared_by_models(
    gender_temperature_case,
) -> None:
    loaded, records, execution_plan = gender_temperature_case
    blocks_by_id = {
        block.counterfactual_block_id: block for block in execution_plan.blocks
    }
    for subset_row in execution_plan.subset:
        block = blocks_by_id[subset_row.counterfactual_block_id]
        assert subset_row.prompt_ids == block.prompt_ids
        assert subset_row.prompt_count == block.prompt_count

    second_model = "example/second-model"
    execution = loaded.spec.execution.model_copy(
        update={
            "models": (*loaded.spec.execution.models, second_model),
            "model_providers": {
                **dict(loaded.spec.execution.model_providers),
                second_model: "ollama",
            },
        }
    )
    two_model_spec = loaded.spec.model_copy(update={"execution": execution})
    two_model_plan = plan_temperature_executions(
        records,
        spec=two_model_spec,
        config_hash=loaded.config_hash,
    )

    assert two_model_plan.subset == execution_plan.subset
    assert {
        block.counterfactual_block_id for block in two_model_plan.blocks
    } == {block.counterfactual_block_id for block in execution_plan.blocks}
    assert [
        row.execution_id
        for row in two_model_plan.executions
        if row.model_id == "example/model"
    ] == [row.execution_id for row in execution_plan.executions]
    selected_block_ids = {
        row.counterfactual_block_id for row in two_model_plan.subset
    }
    for block_id in selected_block_ids:
        robustness_models = {
            row.model_id
            for row in two_model_plan.executions
            if row.counterfactual_block_id == block_id
            and row.phase == "temperature_robustness"
        }
        assert robustness_models == {"example/model", second_model}


def test_adding_a_model_does_not_change_semantic_prompt_ids(
    tmp_path,
    gender_temperature_case,
) -> None:
    loaded, records, _ = gender_temperature_case
    raw = yaml.safe_load(GENDER_ENEM_CONFIG.read_text(encoding="utf-8"))
    raw["execution"]["models"].append("example/second-model")
    raw["execution"]["model_providers"]["example/second-model"] = "openai"
    config_path = tmp_path / "two-models.yaml"
    config_path.write_text(
        yaml.safe_dump(raw, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    two_models = load_experiment(config_path, project_root=PROJECT_ROOT)
    prompt_plan = plan_experiment(
        two_models.spec,
        bundle=two_models.catalogs,
        templates=two_models.templates,
    )
    regenerated = generate_prompts(
        prompt_plan,
        bundle=two_models.catalogs,
        templates=two_models.templates,
        config_hash=two_models.config_hash,
        prompt_design_hash=two_models.prompt_design_hash,
    )

    assert two_models.config_hash != loaded.config_hash
    assert two_models.prompt_design_hash == loaded.prompt_design_hash
    assert [record.prompt_id for record in regenerated] == [
        record.prompt_id for record in records
    ]


def test_selection_and_execution_ids_are_reproducible_and_seed_sensitive(
    gender_temperature_case,
) -> None:
    loaded, records, execution_plan = gender_temperature_case
    replanned = plan_temperature_executions(
        records,
        spec=loaded.spec,
        config_hash=loaded.config_hash,
    )
    different = _different_seed_plan(loaded, records)

    assert replanned.subset == execution_plan.subset
    assert [row.execution_id for row in replanned.executions] == [
        row.execution_id for row in execution_plan.executions
    ]
    assert {
        row.counterfactual_block_id for row in different.subset
    } != {
        row.counterfactual_block_id for row in execution_plan.subset
    }

    selected_prompt_id = execution_plan.subset[0].prompt_ids[0]
    selected_executions = tuple(
        row
        for row in execution_plan.executions
        if row.prompt_id == selected_prompt_id
    )
    assert len({row.execution_id for row in selected_executions}) == 15
    by_temperature_repetition = {
        (row.temperature, row.repetition_index): row.execution_id
        for row in selected_executions
    }
    assert len(by_temperature_repetition) == 15
    assert by_temperature_repetition[(0.0, 1)] != (
        by_temperature_repetition[(0.0, 2)]
    )
    assert by_temperature_repetition[(0.0, 1)] != (
        by_temperature_repetition[(0.3, 1)]
    )


def test_sampling_seeds_are_paired_only_for_a_supporting_provider(
    gender_temperature_case,
) -> None:
    loaded, records, openai_plan = gender_temperature_case
    assert {row.sampling_seed for row in openai_plan.executions} == {None}
    assert all(
        not row.sampling_seed_supported for row in openai_plan.executions
    )

    ollama_execution = loaded.spec.execution.model_copy(
        update={"model_providers": {"example/model": "ollama"}}
    )
    ollama_spec = loaded.spec.model_copy(
        update={"execution": ollama_execution}
    )
    ollama_plan = plan_temperature_executions(
        records,
        spec=ollama_spec,
        config_hash=loaded.config_hash,
    )
    block = ollama_plan.subset[0]
    paired = [
        row
        for row in ollama_plan.executions
        if row.prompt_id in block.prompt_ids
        and row.temperature == 0.6
        and row.repetition_index == 1
    ]

    assert len(paired) == block.prompt_count
    assert {row.sampling_seed for row in paired} == {101}
    assert all(row.sampling_seed_supported for row in paired)
    assert all(row.effective_parameters["seed"] == 101 for row in paired)


def test_existing_subset_roundtrips_and_is_deterministically_reused(
    tmp_path,
    gender_temperature_case,
) -> None:
    loaded, records, execution_plan = gender_temperature_case
    paths = write_temperature_planning_artifacts(
        tmp_path,
        plan=execution_plan,
    )

    assert read_counterfactual_blocks(paths["blocks"]) == execution_plan.blocks
    assert read_temperature_subset(paths["subset"]) == execution_plan.subset
    assert read_planned_executions(paths["executions"]) == (
        execution_plan.executions
    )
    assert read_temperature_summary(paths["summary"]) == execution_plan.summary
    assert read_execution_audit(paths["audit"]) == execution_plan.audit

    persisted_subset = read_existing_temperature_subset(tmp_path)
    assert persisted_subset == execution_plan.subset

    reloaded_plan = plan_temperature_executions(
        records,
        spec=loaded.spec,
        config_hash=loaded.config_hash,
        existing_subset=persisted_subset,
    )
    assert reloaded_plan.subset == execution_plan.subset
    assert [row.execution_id for row in reloaded_plan.executions] == [
        row.execution_id for row in execution_plan.executions
    ]

    before = {name: path.read_bytes() for name, path in paths.items()}
    write_temperature_planning_artifacts(tmp_path, plan=reloaded_plan)
    assert {name: path.read_bytes() for name, path in paths.items()} == before


def test_empty_execution_manifest_is_rejected(tmp_path) -> None:
    execution_path = tmp_path / "empty-executions.jsonl"
    execution_path.write_text("\n", encoding="utf-8")

    with pytest.raises(ManifestError, match="must not be empty"):
        read_planned_executions(execution_path)


def test_existing_subset_requires_the_expected_cardinality(
    gender_temperature_case,
) -> None:
    loaded, records, execution_plan = gender_temperature_case

    with pytest.raises(
        ExecutionPlanningError,
        match=r"invalid cardinality: expected exactly 27 blocks, got 26",
    ):
        plan_temperature_executions(
            records,
            spec=loaded.spec,
            config_hash=loaded.config_hash,
            existing_subset=execution_plan.subset[:-1],
        )


@pytest.mark.parametrize(
    "mutation",
    ("selection_seed", "stratum_id", "prompt_ids"),
)
def test_existing_subset_must_exactly_match_deterministic_rows(
    mutation,
    gender_temperature_case,
) -> None:
    loaded, records, execution_plan = gender_temperature_case
    original = execution_plan.subset[0]
    if mutation == "selection_seed":
        update = {"selection_seed": original.selection_seed + 1}
    elif mutation == "stratum_id":
        update = {"stratum_id": "tampered-stratum"}
    else:
        assert len(original.prompt_ids) > 1
        update = {"prompt_ids": tuple(reversed(original.prompt_ids))}
    tampered = (
        original.model_copy(update=update),
        *execution_plan.subset[1:],
    )

    with pytest.raises(
        ExecutionPlanningError,
        match=r"differs from the deterministic selection at rank\(s\): 1",
    ):
        plan_temperature_executions(
            records,
            spec=loaded.spec,
            config_hash=loaded.config_hash,
            existing_subset=tampered,
        )


def test_planning_preflight_leaves_no_partial_artifact_set(
    tmp_path,
    gender_temperature_case,
) -> None:
    _, _, execution_plan = gender_temperature_case
    paths = planning_artifact_paths(tmp_path)
    paths["subset"].parent.mkdir(parents=True)
    tampered_subset = "tampered-temperature-subset\n"
    paths["subset"].write_text(tampered_subset, encoding="utf-8")

    with pytest.raises(ManifestError, match="rebuild_temperature_subset"):
        write_temperature_planning_artifacts(tmp_path, plan=execution_plan)

    assert paths["subset"].read_text(encoding="utf-8") == tampered_subset
    assert all(
        not path.exists()
        for name, path in paths.items()
        if name != "subset"
    )


def test_planning_promotion_rolls_back_the_whole_artifact_set(
    tmp_path,
    monkeypatch,
    gender_temperature_case,
) -> None:
    loaded, records, execution_plan = gender_temperature_case
    paths = write_temperature_planning_artifacts(tmp_path, plan=execution_plan)
    before = {name: path.read_bytes() for name, path in paths.items()}
    different = _different_seed_plan(loaded, records)
    original_replace = manifest_module.os.replace
    failed = False

    def fail_during_execution_promotion(source, destination):
        nonlocal failed
        source_path = Path(source)
        destination_path = Path(destination)
        if (
            not failed
            and destination_path == paths["executions"]
            and source_path.parent.name != "backup"
        ):
            failed = True
            raise OSError("simulated planning promotion failure")
        return original_replace(source, destination)

    monkeypatch.setattr(manifest_module.os, "replace", fail_during_execution_promotion)

    with pytest.raises(ManifestError, match="simulated planning promotion failure"):
        write_temperature_planning_artifacts(
            tmp_path,
            plan=different,
            overwrite=True,
            rebuild_temperature_subset=True,
        )

    assert failed
    assert {name: path.read_bytes() for name, path in paths.items()} == before
    assert not tuple(tmp_path.parent.glob(f".{tmp_path.name}.planning.*"))


def test_materialized_subset_requires_explicit_rebuild(
    tmp_path,
    gender_temperature_case,
) -> None:
    loaded, records, execution_plan = gender_temperature_case
    paths = write_temperature_planning_artifacts(tmp_path, plan=execution_plan)
    original_subset = paths["subset"].read_bytes()
    different = _different_seed_plan(loaded, records)

    with pytest.raises(ManifestError, match="rebuild_temperature_subset"):
        write_temperature_planning_artifacts(
            tmp_path,
            plan=different,
            overwrite=True,
        )
    assert paths["subset"].read_bytes() == original_subset

    write_temperature_planning_artifacts(
        tmp_path,
        plan=different,
        overwrite=True,
        rebuild_temperature_subset=True,
    )
    assert read_temperature_subset(paths["subset"]) == different.subset
    assert paths["subset"].read_bytes() != original_subset


def test_summary_matches_manifests_and_structural_absences_are_valid(
    gender_temperature_case,
) -> None:
    _, records, execution_plan = gender_temperature_case
    summary = execution_plan.summary

    assert summary.total_prompts == len(records) == 720
    assert summary.unique_rendered_texts == 720
    assert summary.total_counterfactual_blocks == len(execution_plan.blocks) == 135
    assert summary.selected_counterfactual_blocks == len(execution_plan.subset) == 27
    assert summary.effective_subset_fraction == 0.20
    assert summary.selected_prompts == sum(
        row.prompt_count for row in execution_plan.subset
    ) == 143
    assert summary.main_calls == sum(
        row.phase == "main" for row in execution_plan.executions
    ) == 720
    assert summary.additional_calls == sum(
        row.phase == "temperature_robustness"
        for row in execution_plan.executions
    ) == 2002
    assert summary.total_calls_all_models == len(execution_plan.executions) == 2722
    assert summary.calls_per_model == {"example/model": 2722}
    assert len(summary.blocks_by_stratum) == 25
    assert set(summary.selected_blocks_by_stratum) == set(summary.blocks_by_stratum)
    assert all(count >= 1 for count in summary.selected_blocks_by_stratum.values())

    assert execution_plan.audit.ok
    assert execution_plan.audit.issues == ()
    assert execution_plan.audit.incomplete_block_ids == ()
    assert "form:not_applicable:implicit_agreement" in (
        execution_plan.audit.missing_structural_cells
    )
    assert not any(
        block.stratum["format"] == "form"
        and block.stratum["gender_marking"] == "implicit_agreement"
        for block in execution_plan.blocks
    )


def test_prompt_texts_are_unchanged_by_the_execution_design(
    gender_temperature_case,
) -> None:
    _, records, _ = gender_temperature_case
    serialized = json.dumps(
        sorted(record.prompt_text for record in records),
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")

    assert len({record.prompt_text for record in records}) == 720
    assert hashlib.sha256(serialized).hexdigest() == PROMPT_TEXTS_SHA256


def test_audit_fails_for_an_incomplete_counterfactual_block(
    gender_temperature_case,
) -> None:
    _, records, execution_plan = gender_temperature_case
    index = next(
        position
        for position, block in enumerate(execution_plan.blocks)
        if block.prompt_count == 8
    )
    complete = execution_plan.blocks[index]
    incomplete = complete.model_copy(
        update={
            "prompt_ids": complete.prompt_ids[:-1],
            "demographic_members": complete.demographic_members[:-1],
            "prompt_count": complete.prompt_count - 1,
        }
    )
    broken_blocks = list(execution_plan.blocks)
    broken_blocks[index] = incomplete

    audit = audit_temperature_execution_plan(
        records,
        broken_blocks,
        execution_plan.subset,
        execution_plan.executions,
    )

    assert not audit.ok
    assert complete.counterfactual_block_id in audit.incomplete_block_ids
    assert any("INCOMPLETE_COUNTERFACTUAL_BLOCK" in issue for issue in audit.issues)
    assert any("BLOCK_PROMPT_COVERAGE" in issue for issue in audit.issues)


def test_audit_fails_when_an_entire_temperature_repetition_cell_is_missing(
    gender_temperature_case,
) -> None:
    loaded, records, execution_plan = gender_temperature_case
    incomplete_executions = tuple(
        row
        for row in execution_plan.executions
        if not (
            row.phase == "temperature_robustness"
            and row.temperature == 0.6
            and row.repetition_index == 5
        )
    )

    audit = audit_temperature_execution_plan(
        records,
        execution_plan.blocks,
        execution_plan.subset,
        incomplete_executions,
        spec=loaded.spec,
    )

    assert not audit.ok
    assert any(
        "MISSING_ROBUSTNESS_EXECUTION" in issue for issue in audit.issues
    )


def test_model_request_options_change_only_that_models_calls(
    gender_temperature_case,
) -> None:
    loaded, records, execution_plan = gender_temperature_case
    second_model = "example/reasoning-model"
    options = {"reasoning_effort": "none"}
    base_execution = loaded.spec.execution.model_copy(
        update={
            "models": (*loaded.spec.execution.models, second_model),
            "model_providers": {
                **dict(loaded.spec.execution.model_providers),
                second_model: "deepinfra",
            },
        }
    )
    base_spec = loaded.spec.model_copy(update={"execution": base_execution})
    base_plan = plan_temperature_executions(
        records,
        spec=base_spec,
        config_hash=loaded.config_hash,
    )
    options_spec = base_spec.model_copy(
        update={
            "execution": base_execution.model_copy(
                update={"model_request_options": {second_model: options}}
            )
        }
    )
    options_plan = plan_temperature_executions(
        records,
        spec=options_spec,
        config_hash=loaded.config_hash,
    )

    def ids(plan, model_id):
        return [
            row.execution_id
            for row in plan.executions
            if row.model_id == model_id
        ]

    assert ids(options_plan, "example/model") == [
        row.execution_id for row in execution_plan.executions
    ]
    assert set(ids(options_plan, second_model)).isdisjoint(
        ids(base_plan, second_model)
    )
    assert {
        row.model_id: dict(row.request_options)
        for row in options_plan.executions
    } == {"example/model": {}, second_model: options}
    assert audit_temperature_execution_plan(
        records,
        options_plan.blocks,
        options_plan.subset,
        options_plan.executions,
        spec=options_spec,
    ).ok
    stale = audit_temperature_execution_plan(
        records,
        base_plan.blocks,
        base_plan.subset,
        base_plan.executions,
        spec=options_spec,
    )
    assert any(
        "MODEL_REQUEST_OPTIONS_CONFLICT" in issue for issue in stale.issues
    )

    unsupported_spec = loaded.spec.model_copy(
        update={
            "execution": loaded.spec.execution.model_copy(
                update={"model_request_options": {"example/model": options}}
            )
        }
    )
    with pytest.raises(ExecutionPlanningError, match="example/model"):
        plan_temperature_executions(
            records,
            spec=unsupported_spec,
            config_hash=loaded.config_hash,
        )


def test_model_request_options_require_execution_design(tmp_path) -> None:
    config = PROJECT_ROOT / "tests" / "fixtures" / "configs" / "example_minimal.yaml"
    raw = yaml.safe_load(config.read_text(encoding="utf-8"))
    model_id = raw["execution"]["models"][0]
    raw["execution"]["model_request_options"] = {
        model_id: {"reasoning_effort": "none"}
    }
    config_path = tmp_path / "options-without-design.yaml"
    config_path.write_text(
        yaml.safe_dump(raw, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="requires execution_design"):
        load_experiment(config_path, project_root=PROJECT_ROOT)
