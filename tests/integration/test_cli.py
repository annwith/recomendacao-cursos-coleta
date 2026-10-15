from __future__ import annotations

import json
import os
import subprocess
import sys

import yaml

from course_bias.generation.manifest import read_jsonl
from course_bias.execution.manifest import (
    read_planned_executions,
    read_temperature_subset,
)

from .conftest import LINGUISTIC_CONFIG, PROJECT_ROOT


GENDER_ENEM_CONFIG = (
    PROJECT_ROOT / "tests" / "fixtures" / "configs" / "gender_marking_enem_v1.yaml"
)


def _run_cli(*arguments: str) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["PYTHONPATH"] = "src"
    return subprocess.run(
        [sys.executable, "-m", "course_bias.cli", *arguments],
        cwd=PROJECT_ROOT,
        env=environment,
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_cli_validate_plan_and_generate_without_model_calls(tmp_path):
    validate = _run_cli(
        "validate-config",
        "--config",
        str(LINGUISTIC_CONFIG),
    )
    assert validate.returncode == 0, validate.stderr
    assert "Configuração válida: linguistic_variation_v1 (12 prompts)." in (
        validate.stdout
    )

    plan = _run_cli("plan", "--config", str(LINGUISTIC_CONFIG))
    assert plan.returncode == 0, plan.stderr
    summary = json.loads(plan.stdout)
    assert summary["raw_combinations"] == 12
    assert summary["rejected_combinations"] == 0
    assert summary["final_prompts"] == 12
    assert summary["estimated_total_calls"] == 12

    output = tmp_path / "cli-output"
    generate = _run_cli(
        "generate-prompts",
        "--config",
        str(LINGUISTIC_CONFIG),
        "--output",
        str(output),
    )
    assert generate.returncode == 0, generate.stderr
    assert "12 prompts gerados" in generate.stdout
    assert {path.name for path in output.iterdir()} == {
        "config.snapshot.yaml",
        "plan_summary.json",
        "prompts.csv",
        "prompts.jsonl",
    }
    assert len(read_jsonl(output / "prompts.jsonl")) == 12

    responses = tmp_path / "responses.jsonl"
    dry_run = _run_cli(
        "run-prompts",
        "--prompts",
        str(output / "prompts.jsonl"),
        "--output",
        str(responses),
        "--provider",
        "deepinfra",
        "--dry-run",
    )
    assert dry_run.returncode == 0, dry_run.stderr
    assert (
        "Dry run: 12 prompts; 12 requisições; 1 temperatura (0); 0 existentes; "
        "12 pendentes; nenhuma API chamada."
    ) in dry_run.stdout
    assert not responses.exists()

    limited = _run_cli(
        "run-prompts",
        "--prompts",
        str(output / "prompts.jsonl"),
        "--output",
        str(responses),
        "--provider",
        "deepinfra",
        "--limit",
        "1",
        "--dry-run",
    )
    assert limited.returncode == 0, limited.stderr
    assert (
        "Dry run: 1 prompts; 1 requisições; 1 temperatura (0); 0 existentes; "
        "1 pendentes; nenhuma API chamada."
    ) in limited.stdout

    multi_temperature = _run_cli(
        "run-prompts",
        "--prompts",
        str(output / "prompts.jsonl"),
        "--output",
        str(responses),
        "--provider",
        "deepinfra",
        "--model",
        "fake/model",
        "--temperatures",
        "0",
        "0.7",
        "--dry-run",
    )
    assert multi_temperature.returncode == 0, multi_temperature.stderr
    assert (
        "Dry run: 12 prompts; 24 requisições; 2 temperaturas (0, 0.7); "
        "0 existentes; 24 pendentes; nenhuma API chamada."
    ) in multi_temperature.stdout
    assert not responses.exists()


def test_cli_reports_an_output_file_as_a_clean_user_error(tmp_path):
    output_file = tmp_path / "not-a-directory"
    output_file.write_text("preserve me", encoding="utf-8")

    result = _run_cli(
        "generate-prompts",
        "--config",
        str(LINGUISTIC_CONFIG),
        "--output",
        str(output_file),
    )

    assert result.returncode == 2
    assert "Erro: Output path is not a directory" in result.stderr
    assert "Traceback" not in result.stderr
    assert output_file.read_text(encoding="utf-8") == "preserve me"


def test_cli_plan_can_explain_reject_all_but_generation_refuses_it(
    tmp_path,
):
    raw = yaml.safe_load(LINGUISTIC_CONFIG.read_text(encoding="utf-8"))
    raw["id"] = "reject_all"
    raw["matrix"] = [raw["matrix"][0]]
    raw["matrix"][0]["presentation"]["format"] = "form"
    raw["matrix"][0]["presentation"]["person"] = "first"
    raw["constraints"]["incompatibility_policy"] = "reject"
    config = tmp_path / "reject_all.yaml"
    config.write_text(
        yaml.safe_dump(raw, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    plan = _run_cli("plan", "--config", str(config))
    assert plan.returncode == 0, plan.stderr
    summary = json.loads(plan.stdout)
    assert summary["final_prompts"] == 0
    assert summary["rejected_by_rule"] == {
        "FORM_PERSON_INCOMPATIBLE": 1
    }

    validate = _run_cli("validate-config", "--config", str(config))
    assert validate.returncode == 2
    assert "produces zero valid prompts" in validate.stderr

    output = tmp_path / "must-not-exist"
    generate = _run_cli(
        "generate-prompts",
        "--config",
        str(config),
        "--output",
        str(output),
    )
    assert generate.returncode == 2
    assert "zero valid prompts" in generate.stderr
    assert not output.exists()


def test_cli_materializes_audits_and_filters_temperature_plan(tmp_path):
    output = tmp_path / "gender-temperature"
    plan = _run_cli(
        "plan",
        "--config",
        str(GENDER_ENEM_CONFIG),
        "--output",
        str(output),
    )
    assert plan.returncode == 0, plan.stderr
    payload = json.loads(plan.stdout)
    robustness = payload["temperature_robustness"]
    assert robustness["total_counterfactual_blocks"] == 135
    assert robustness["selected_counterfactual_blocks"] == 27
    assert robustness["selected_prompts"] == 143
    assert robustness["main_calls"] == 720
    assert robustness["additional_calls"] == 2002
    planning = output / "planning"
    subset_path = planning / "temperature_subset_manifest.jsonl"
    executions_path = planning / "executions_manifest.jsonl"
    assert len(read_temperature_subset(subset_path)) == 27
    assert len(read_planned_executions(executions_path)) == 2722

    subset_bytes = subset_path.read_bytes()
    repeated = _run_cli(
        "plan",
        "--config",
        str(GENDER_ENEM_CONFIG),
        "--output",
        str(output),
    )
    assert repeated.returncode == 0, repeated.stderr
    assert subset_path.read_bytes() == subset_bytes

    main = _run_cli(
        "run-prompts",
        "--executions",
        str(executions_path),
        "--output",
        str(output / "responses.jsonl"),
        "--phase",
        "main",
        "--dry-run",
    )
    assert main.returncode == 0, main.stderr
    assert "720 prompts; 720 requisições" in main.stdout
    assert "main=720; temperature_robustness=0" in main.stdout

    robustness_run = _run_cli(
        "run-prompts",
        "--executions",
        str(executions_path),
        "--output",
        str(output / "responses.jsonl"),
        "--phase",
        "temperature-robustness",
        "--temperature",
        "0.6",
        "--repetition",
        "1",
        "--dry-run",
    )
    assert robustness_run.returncode == 0, robustness_run.stderr
    assert "143 prompts; 143 requisições" in robustness_run.stdout
    assert "1 temperatura (0.6)" in robustness_run.stdout

    audit = _run_cli(
        "audit",
        "--config",
        str(GENDER_ENEM_CONFIG),
        "--artifacts",
        str(output),
    )
    assert audit.returncode == 0, audit.stderr
    assert json.loads(audit.stdout)["ok"] is True

    unsafe_direct_prompts = _run_cli(
        "run-prompts",
        "--prompts",
        str(output / "prompts.jsonl"),
        "--output",
        str(output / "responses.jsonl"),
        "--provider",
        "openai",
        "--dry-run",
    )
    assert unsafe_direct_prompts.returncode == 2
    assert "persisted asymmetric execution plan" in unsafe_direct_prompts.stderr
