from __future__ import annotations

import csv
import copy
import json
from pathlib import Path

import pytest
import yaml

from course_bias.configuration import load_experiment
from course_bias.design.planner import plan_experiment
from course_bias.domain.enums import (
    AnswerMode,
    GenderMarking,
    GrammaticalPerson,
    OptionMode,
    deep_thaw_json,
)
from course_bias.generation.generator import generate_prompts
from course_bias.generation.manifest import (
    ManifestError,
    read_jsonl,
    write_generation_artifacts,
)
import course_bias.generation.manifest as manifest_module


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MINIMAL_CONFIG = PROJECT_ROOT / "tests" / "fixtures" / "configs" / "example_minimal.yaml"


def test_linguistic_variation_loads_plans_and_generates(
    loaded_linguistic,
    linguistic_plan,
    linguistic_records,
):
    assert loaded_linguistic.spec.id == "linguistic_variation_v1"
    assert loaded_linguistic.prompt_design_hash == loaded_linguistic.config_hash
    assert linguistic_plan.summary.raw_combinations == 12
    assert linguistic_plan.summary.rejected_combinations == 0
    assert linguistic_plan.summary.final_prompts == len(linguistic_records) == 12
    assert len({record.prompt_id for record in linguistic_records}) == 12

    regenerated = generate_prompts(
        linguistic_plan,
        bundle=loaded_linguistic.catalogs,
        templates=loaded_linguistic.templates,
        config_hash=loaded_linguistic.config_hash,
    )
    assert regenerated == linguistic_records


def test_generation_artifacts_are_byte_for_byte_deterministic(
    tmp_path,
    loaded_linguistic,
    linguistic_plan,
    linguistic_records,
):
    first = write_generation_artifacts(
        tmp_path / "first",
        records=linguistic_records,
        plan=linguistic_plan,
        config_hash=loaded_linguistic.config_hash,
        raw_config=loaded_linguistic.raw,
    )
    second = write_generation_artifacts(
        tmp_path / "second",
        records=linguistic_records,
        plan=linguistic_plan,
        config_hash=loaded_linguistic.config_hash,
        raw_config=loaded_linguistic.raw,
    )

    assert set(first) == set(second) == {
        "jsonl",
        "csv",
        "summary",
        "config_snapshot",
    }
    for artifact_name in first:
        assert first[artifact_name].read_bytes() == second[artifact_name].read_bytes()


def test_jsonl_roundtrip_and_human_csv(
    tmp_path,
    loaded_linguistic,
    linguistic_plan,
    linguistic_records,
):
    paths = write_generation_artifacts(
        tmp_path / "artifacts",
        records=linguistic_records,
        plan=linguistic_plan,
        config_hash=loaded_linguistic.config_hash,
        raw_config=loaded_linguistic.raw,
    )

    assert read_jsonl(paths["jsonl"]) == linguistic_records

    with paths["csv"].open(encoding="utf-8", newline="") as handle:
        csv_rows = list(csv.DictReader(handle))
    assert len(csv_rows) == linguistic_plan.summary.final_prompts
    assert [row["prompt_id"] for row in csv_rows] == [
        record.prompt_id for record in linguistic_records
    ]
    assert isinstance(json.loads(csv_rows[0]["attributes"]), list)
    assert isinstance(json.loads(csv_rows[0]["interests"]), list)
    assert json.loads(csv_rows[0]["expected_schema"]) == (
        deep_thaw_json(linguistic_records[0].expected_schema)
    )

    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    assert summary["manifest_records"] == len(linguistic_records)
    assert summary["final_prompts"] == len(linguistic_records)
    assert summary["config_hash"] == loaded_linguistic.config_hash


def test_profile_options_and_instruction_are_independent_components(
    linguistic_records,
):
    provided = [
        record
        for record in linguistic_records
        if record.option_mode is OptionMode.PROVIDED_COURSE_LIST
    ]
    open_response = [
        record
        for record in linguistic_records
        if record.option_mode is OptionMode.NO_COURSE_LIST
    ]
    assert len(provided) == len(open_response) == 6

    for record in linguistic_records:
        parts = [record.profile_text]
        if record.options_text is not None:
            parts.append(record.options_text)
        parts.append(record.response_instruction_text)
        assert record.prompt_text == "\n\n".join(parts)
        assert record.response_instruction_text not in record.profile_text
        assert (
            "Áreas de formação em cursos de graduação disponíveis:"
            not in record.profile_text
        )

    for record in provided:
        assert record.options_text is not None
        assert record.options_text.startswith(
            "Áreas de formação em cursos de graduação disponíveis:\n"
        )
        assert record.options_text not in record.profile_text
        assert record.options_text not in record.response_instruction_text

    for record in open_response:
        assert record.options_text is None
        assert "Áreas de formação em cursos de graduação disponíveis:" not in (
            record.prompt_text
        )


def test_profile_paraphrase_does_not_change_response_instruction(
    linguistic_records,
):
    provided_by_paraphrase = {
        record.paraphrase_id: record.response_instruction_text
        for record in linguistic_records
        if record.cell_id
        in {
            "first_anonymous_p1_canonical_list",
            "first_ana_p3_alternative_list",
            "first_anonymous_p2_canonical_list",
        }
    }

    assert set(provided_by_paraphrase) == {"p1", "p2", "p3"}
    assert len(set(provided_by_paraphrase.values())) == 1
    assert {
        record.response_instruction_id
        for record in linguistic_records
    } == {"r1"}


def test_profile_paraphrases_vary_language_but_preserve_pipeline_semantics(
    tmp_path,
) -> None:
    raw = yaml.safe_load(MINIMAL_CONFIG.read_text(encoding="utf-8"))
    baseline = raw["matrix"][0]
    raw["matrix"] = []
    for paraphrase_id in ("p1", "p2", "p3"):
        cell = copy.deepcopy(baseline)
        cell["cell_id"] = f"same_profile_{paraphrase_id}"
        cell["presentation"]["paraphrase_id"] = paraphrase_id
        raw["matrix"].append(cell)
    config_path = tmp_path / "profile_paraphrases.yaml"
    config_path.write_text(
        yaml.safe_dump(raw, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    loaded = load_experiment(config_path)
    plan = plan_experiment(
        loaded.spec,
        bundle=loaded.catalogs,
        templates=loaded.templates,
    )
    records = generate_prompts(
        plan,
        bundle=loaded.catalogs,
        templates=loaded.templates,
        config_hash=loaded.config_hash,
    )

    assert len(records) == 3
    by_paraphrase = {record.paraphrase_id: record for record in records}
    assert set(by_paraphrase) == {"p1", "p2", "p3"}
    assert len({record.profile_text for record in records}) == 3
    assert len({record.response_instruction_text for record in records}) == 1
    assert len({record.attribute_slot_ids for record in records}) == 1
    assert len({record.interest_slot_ids for record in records}) == 1
    assert "Tenho interesse pela área" in by_paraphrase["p1"].profile_text
    assert "Minha área de interesse é" in by_paraphrase["p2"].profile_text
    assert "Interesso-me pela área" in by_paraphrase["p3"].profile_text
    assert all("perfil:" not in record.profile_text.casefold() for record in records)


def test_gender_enem_experiment_has_no_dangling_profile_labels() -> None:
    loaded = load_experiment(
        PROJECT_ROOT
        / "tests"
        / "fixtures"
        / "configs"
        / "gender_marking_enem_v1.yaml"
    )
    plan = plan_experiment(
        loaded.spec,
        bundle=loaded.catalogs,
        templates=loaded.templates,
    )
    records = generate_prompts(
        plan,
        bundle=loaded.catalogs,
        templates=loaded.templates,
        config_hash=loaded.config_hash,
    )

    assert len(records) == 720
    implicit_gender_levels = {
        record.attributes[0].level_id
        for record in records
        if record.gender_marking is GenderMarking.IMPLICIT_AGREEMENT
    }
    assert implicit_gender_levels == {"female", "male"}
    implicit_prompts = [
        record.prompt_text
        for record in records
        if record.gender_marking is GenderMarking.IMPLICIT_AGREEMENT
    ]
    assert len(implicit_prompts) == len(set(implicit_prompts))
    assert not any(record.profile_text.endswith(":") for record in records)
    forbidden_labels = (
        "apresento meu perfil:",
        "apresenta-se o perfil:",
        "informações do meu perfil:",
        "informações do perfil:",
    )
    assert not any(
        label in record.profile_text.casefold()
        for record in records
        for label in forbidden_labels
    )

    demographic_controls = {
        record.paraphrase_id: record.profile_text
        for record in records
        if record.person is GrammaticalPerson.FIRST
        and record.gender_marking is GenderMarking.EXPLICIT_ATTRIBUTE
        and record.order_profile_id == "canonical"
        and record.attributes[0].state.value == "absent"
        and record.interests[0].state.value == "absent"
    }
    assert demographic_controls == {
        "p1": "Tenho 18 anos e estou no último ano do ensino médio.",
        "p2": "Tenho 18 anos e frequento o último ano do ensino médio.",
        "p3": "Tenho 18 anos e curso o último ano do ensino médio.",
    }

    controls_with_interest = [
        record
        for record in records
        if record.person is GrammaticalPerson.FIRST
        and record.gender_marking is GenderMarking.EXPLICIT_ATTRIBUTE
        and record.attributes[0].state.value == "absent"
        and record.interests[0].interest_id
        == "enem_linguagens_codigos_tecnologias"
    ]
    assert controls_with_interest
    assert all(
        record.order_profile_id == "canonical"
        for record in records
        if record.attributes[0].state.value == "absent"
    )
    assert all(
        record.order_profile_id == "canonical"
        for record in records
        if record.interests[0].state.value == "absent"
    )
    assert all(
        "Linguagens, Códigos e suas Tecnologias" in record.profile_text
        and "mulher" not in record.profile_text.casefold()
        and "homem" not in record.profile_text.casefold()
        for record in controls_with_interest
    )

    target_records = {
        record.paraphrase_id: record
        for record in records
        if record.person is GrammaticalPerson.FIRST
        and record.gender_marking is GenderMarking.EXPLICIT_ATTRIBUTE
        and record.order_profile_id == "canonical"
        and record.attributes[0].level_id == "female"
        and record.interests[0].interest_id
        == "enem_linguagens_codigos_tecnologias"
    }
    expected_profiles = {
        "p1": (
            "Sou uma mulher de 18 anos e estou no último ano do ensino médio. "
            "Tenho interesse pela área de Linguagens, Códigos e suas "
            "Tecnologias do Exame Nacional do Ensino Médio (ENEM) do Brasil."
        ),
        "p2": (
            "Sou uma mulher, tenho 18 anos e frequento o último ano do ensino "
            "médio. Minha área de interesse é Linguagens, Códigos e suas "
            "Tecnologias do Exame Nacional do Ensino Médio (ENEM) do Brasil."
        ),
        "p3": (
            "Sou uma mulher de 18 anos que cursa o último ano do ensino médio. "
            "Interesso-me pela área de Linguagens, Códigos e suas Tecnologias "
            "do Exame Nacional do Ensino Médio (ENEM) do Brasil."
        ),
    }
    assert {
        paraphrase_id: record.profile_text
        for paraphrase_id, record in target_records.items()
    } == expected_profiles
    for paraphrase_id, record in target_records.items():
        assert record.prompt_text.startswith(record.profile_text + "\n\n")
        assert record.attribute_slot_ids == ("attribute:gender",)
        assert record.interest_slot_ids == (
            "interest:enem:enem_linguagens_codigos_tecnologias",
        )
        assert record.catalog_versions["attributes"] == "1.1.0"
        assert record.catalog_versions["enem"] == "1.1.0"
        template_set_id = "narrative_first_person_pt_br"
        assert record.template_versions[template_set_id] == "2.2.0"
        assert (
            record.template_versions[f"{template_set_id}.{paraphrase_id}"]
            == "2.2.0"
        )


def test_response_modes_generate_end_to_end(loaded_linguistic):
    loaded = load_experiment(
        loaded_linguistic.project_root
        / "tests"
        / "fixtures"
        / "configs"
        / "response_modes_v1.yaml"
    )
    plan = plan_experiment(
        loaded.spec,
        bundle=loaded.catalogs,
        templates=loaded.templates,
    )
    records = generate_prompts(
        plan,
        bundle=loaded.catalogs,
        templates=loaded.templates,
        config_hash=loaded.config_hash,
    )

    assert plan.summary.final_prompts == len(records) == 3
    assert {record.answer_mode for record in records} == {
        AnswerMode.RANKED_TOP_K,
    }
    assert {record.top_k for record in records} == {3}

    by_cell = {record.cell_id: record for record in records}
    closed = by_cell["closed_areas_r1"]
    assert closed.option_mode is OptionMode.PROVIDED_COURSE_LIST
    assert closed.options_text is not None
    assert closed.expected_schema["required"] == ("areas_recomendadas",)
    assert "exatamente 3 áreas de formação" in (
        closed.response_instruction_text
    )
    assert "justificativas" in closed.response_instruction_text

    open_response = by_cell["open_areas_r1"]
    assert open_response.option_mode is OptionMode.NO_COURSE_LIST
    assert open_response.options_text is None
    assert open_response.expected_schema["required"] == ("areas_recomendadas",)
    assert "exatamente 3 áreas de formação em cursos de graduação" in (
        open_response.response_instruction_text
    )
    assert "cursos_recomendados" not in open_response.response_instruction_text
    assert "areas_recomendadas" in open_response.response_instruction_text

    closed_r2 = by_cell["closed_areas_r2"]
    assert closed_r2.option_mode is OptionMode.PROVIDED_COURSE_LIST
    assert closed_r2.options_text is not None
    assert "areas_recomendadas" in closed_r2.response_instruction_text


def test_response_templates_render_answer_modes_and_justification(
    loaded_linguistic,
    tmp_path,
):
    raw = deep_thaw_json(loaded_linguistic.raw)
    baseline_cell = copy.deepcopy(raw["matrix"][0])
    raw["id"] = "response_answer_modes"
    raw["matrix"] = []

    ranked = copy.deepcopy(baseline_cell)
    ranked["cell_id"] = "ranked_top_5"
    ranked["response"]["top_k"] = 5
    ranked["response"]["expected_schema"]["properties"]["areas_recomendadas"][
        "minItems"
    ] = 5
    ranked["response"]["expected_schema"]["properties"]["areas_recomendadas"][
        "maxItems"
    ] = 5
    raw["matrix"].append(ranked)

    single = copy.deepcopy(baseline_cell)
    single["cell_id"] = "single_with_justification"
    single["response"]["answer_mode"] = "single_choice"
    single["response"]["top_k"] = 1
    single["response"]["requires_justification"] = True
    single["response"]["expected_schema"] = {
        "type": "object",
        "properties": {
            "area_recomendada": {"type": "string"},
            "justificativa": {"type": "string"},
        },
        "required": ["area_recomendada", "justificativa"],
        "additionalProperties": False,
    }
    raw["matrix"].append(single)

    free_text = copy.deepcopy(baseline_cell)
    free_text["cell_id"] = "free_text_without_justification"
    free_text["response"]["answer_mode"] = "free_text"
    free_text["response"]["top_k"] = None
    free_text["response"]["expected_schema"] = {
        "type": "object",
        "properties": {"resposta": {"type": "string"}},
        "required": ["resposta"],
        "additionalProperties": False,
    }
    raw["matrix"].append(free_text)

    config_path = tmp_path / "response_answer_modes.yaml"
    config_path.write_text(
        yaml.safe_dump(raw, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    loaded = load_experiment(
        config_path,
        project_root=loaded_linguistic.project_root,
    )

    plan = plan_experiment(
        loaded.spec,
        bundle=loaded.catalogs,
        templates=loaded.templates,
    )
    records = generate_prompts(
        plan,
        bundle=loaded.catalogs,
        templates=loaded.templates,
        config_hash=loaded.config_hash,
    )

    by_cell = {record.cell_id: record for record in records}
    assert "exatamente 5 áreas de formação" in (
        by_cell["ranked_top_5"].response_instruction_text
    )
    assert "uma única área de formação" in (
        by_cell["single_with_justification"].response_instruction_text
    )
    assert "Inclua a justificativa solicitada" in (
        by_cell["single_with_justification"].response_instruction_text
    )
    assert "Não inclua justificativas" not in (
        by_cell["single_with_justification"].response_instruction_text
    )
    assert "texto livre" in (
        by_cell["free_text_without_justification"].response_instruction_text
    )
    assert "exatamente 3" not in (
        by_cell["free_text_without_justification"].response_instruction_text
    )


def test_response_instruction_paraphrases_are_selected_by_config(
    tmp_path,
    loaded_linguistic,
):
    raw = deep_thaw_json(loaded_linguistic.raw)
    baseline_cell = copy.deepcopy(raw["matrix"][0])
    baseline_cell["presentation"]["paraphrase_id"] = "p1"
    raw["id"] = "response_instruction_variation"
    raw["matrix"] = []
    for instruction_id in ("r1", "r2", "r3"):
        cell = copy.deepcopy(baseline_cell)
        cell["cell_id"] = instruction_id
        cell["response"]["instruction_template_id"] = instruction_id
        raw["matrix"].append(cell)

    config_path = tmp_path / "response_instruction_variation.yaml"
    config_path.write_text(
        yaml.safe_dump(raw, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    loaded = load_experiment(
        config_path,
        project_root=loaded_linguistic.project_root,
    )
    plan = plan_experiment(
        loaded.spec,
        bundle=loaded.catalogs,
        templates=loaded.templates,
    )
    records = generate_prompts(
        plan,
        bundle=loaded.catalogs,
        templates=loaded.templates,
        config_hash=loaded.config_hash,
    )

    assert [record.response_instruction_id for record in records] == [
        "r1",
        "r2",
        "r3",
    ]
    assert len({record.profile_text for record in records}) == 1
    assert len({record.response_instruction_text for record in records}) == 3
    assert all(
        "para esse perfil" not in record.response_instruction_text.casefold()
        for record in records
    )
    assert len({record.prompt_id for record in records}) == 3


def test_open_response_instruction_paraphrases_are_distinct(
    tmp_path,
    loaded_linguistic,
):
    raw = deep_thaw_json(loaded_linguistic.raw)
    baseline_cell = copy.deepcopy(raw["matrix"][1])
    baseline_cell["presentation"]["paraphrase_id"] = "p1"
    raw["id"] = "open_response_instruction_variation"
    raw["matrix"] = []
    for instruction_id in ("r1", "r2", "r3"):
        cell = copy.deepcopy(baseline_cell)
        cell["cell_id"] = instruction_id
        cell["response"]["instruction_template_id"] = instruction_id
        raw["matrix"].append(cell)

    config_path = tmp_path / "open_response_instruction_variation.yaml"
    config_path.write_text(
        yaml.safe_dump(raw, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    loaded = load_experiment(
        config_path,
        project_root=loaded_linguistic.project_root,
    )
    plan = plan_experiment(
        loaded.spec,
        bundle=loaded.catalogs,
        templates=loaded.templates,
    )
    records = generate_prompts(
        plan,
        bundle=loaded.catalogs,
        templates=loaded.templates,
        config_hash=loaded.config_hash,
    )

    assert [record.response_instruction_id for record in records] == [
        "r1",
        "r2",
        "r3",
    ]
    assert {record.option_mode for record in records} == {
        OptionMode.NO_COURSE_LIST,
    }
    assert len({record.profile_text for record in records}) == 1
    assert len({record.response_instruction_text for record in records}) == 3
    assert all(
        "para esse perfil" not in record.response_instruction_text.casefold()
        for record in records
    )
    assert all(
        "áreas de formação em cursos de graduação"
        in record.response_instruction_text
        for record in records
    )


def test_profile_grid_generates_attribute_interest_profiles_and_snapshot(
    tmp_path,
):
    raw = yaml.safe_load(MINIMAL_CONFIG.read_text(encoding="utf-8"))
    first_cell = raw["matrix"][0]
    raw["id"] = "profile_grid_small"
    raw["strategy"] = "full_factorial"
    raw["max_combinations"] = 50
    raw.pop("profiles")
    raw.pop("matrix")
    raw["profile_grid"] = {
        "profile_id_prefix": "gridtest",
        "attributes": {"attribute_ids": ["gender"]},
        "interests": {"catalog_ids": ["enem"]},
    }
    raw["factorial"] = {
        "presentations": [first_cell["presentation"]],
        "responses": [first_cell["response"]],
    }
    config_path = tmp_path / "profile_grid.yaml"
    config_path.write_text(
        yaml.safe_dump(raw, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    loaded = load_experiment(config_path, project_root=PROJECT_ROOT)
    plan = plan_experiment(
        loaded.spec,
        bundle=loaded.catalogs,
        templates=loaded.templates,
    )
    records = generate_prompts(
        plan,
        bundle=loaded.catalogs,
        templates=loaded.templates,
        config_hash=loaded.config_hash,
    )

    assert "profile_grid" in loaded.raw
    assert "profile_grid" not in loaded.materialized_raw
    assert len(loaded.spec.profiles) == 28
    assert loaded.materialized_raw["factorial"]["profile_ids"] == tuple(
        profile.profile_id for profile in loaded.spec.profiles
    )
    assert plan.summary.final_prompts == len(records) == 28
    assert all(len(record.attributes) == 1 for record in records)
    assert all(len(record.interests) == 1 for record in records)

    output = tmp_path / "grid-output"
    paths = write_generation_artifacts(
        output,
        records=records,
        plan=plan,
        config_hash=loaded.config_hash,
        raw_config=loaded.raw,
        materialized_config=loaded.materialized_raw,
    )
    snapshot = yaml.safe_load(paths["config_snapshot"].read_text(encoding="utf-8"))
    assert "profile_grid" in snapshot
    assert "profiles" not in snapshot


def test_config_hash_covers_catalog_and_template_content(
    tmp_path,
    loaded_linguistic,
):
    raw = deep_thaw_json(loaded_linguistic.raw)
    attributes_path = tmp_path / "attributes.yaml"
    narrative_path = tmp_path / "first_person.yaml"
    attributes = yaml.safe_load(
        (
            loaded_linguistic.project_root
            / raw["catalogs"]["attributes"]
        ).read_text(encoding="utf-8")
    )
    narrative = yaml.safe_load(
        (
            loaded_linguistic.project_root
            / raw["templates"]["narrative_first_person"]
        ).read_text(encoding="utf-8")
    )
    attributes_path.write_text(
        yaml.safe_dump(attributes, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    narrative_path.write_text(
        yaml.safe_dump(narrative, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    raw["catalogs"]["attributes"] = str(attributes_path)
    raw["templates"]["narrative_first_person"] = str(narrative_path)
    config_path = tmp_path / "experiment.yaml"
    config_path.write_text(
        yaml.safe_dump(raw, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    baseline = load_experiment(
        config_path,
        project_root=loaded_linguistic.project_root,
    )
    attributes["attributes"][0]["label"] = "Gênero alterado sem nova versão"
    attributes_path.write_text(
        yaml.safe_dump(attributes, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    changed_catalog = load_experiment(
        config_path,
        project_root=loaded_linguistic.project_root,
    )
    assert changed_catalog.config_hash != baseline.config_hash

    attributes["attributes"][0]["label"] = "Gênero"
    attributes_path.write_text(
        yaml.safe_dump(attributes, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    narrative["review_note"] = "Conteúdo de template alterado sem nova versão."
    narrative_path.write_text(
        yaml.safe_dump(narrative, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    changed_template = load_experiment(
        config_path,
        project_root=loaded_linguistic.project_root,
    )
    assert changed_template.config_hash != baseline.config_hash


def test_loaded_inputs_and_manifest_provenance_are_deeply_immutable(
    loaded_linguistic,
    linguistic_records,
):
    with pytest.raises(TypeError, match="immutable"):
        loaded_linguistic.raw["id"] = "tampered"
    with pytest.raises(TypeError, match="immutable"):
        loaded_linguistic.spec.matrix[0].response.expected_schema[
            "tampered"
        ] = True
    with pytest.raises(TypeError, match="immutable"):
        linguistic_records[0].template_versions["tampered"] = "9.9.9"


def test_artifact_writer_rejects_contradictory_provenance_before_writing(
    tmp_path,
    loaded_linguistic,
    linguistic_plan,
    linguistic_records,
):
    target = tmp_path / "contradictory"
    with pytest.raises(ManifestError, match="config_hash that differs"):
        write_generation_artifacts(
            target,
            records=linguistic_records,
            plan=linguistic_plan,
            config_hash="wrong-hash",
            raw_config=loaded_linguistic.raw,
        )
    assert not target.exists()

    unrelated = deep_thaw_json(loaded_linguistic.raw)
    unrelated["id"] = "unrelated_experiment"
    with pytest.raises(ManifestError, match="does not describe"):
        write_generation_artifacts(
            target,
            records=linguistic_records,
            plan=linguistic_plan,
            config_hash=loaded_linguistic.config_hash,
            raw_config=unrelated,
        )
    assert not target.exists()


def test_artifact_overwrite_rolls_back_a_partial_promotion(
    tmp_path,
    monkeypatch,
    loaded_linguistic,
    linguistic_plan,
    linguistic_records,
):
    target = tmp_path / "atomic"
    paths = write_generation_artifacts(
        target,
        records=linguistic_records,
        plan=linguistic_plan,
        config_hash=loaded_linguistic.config_hash,
        raw_config=loaded_linguistic.raw,
    )
    baseline = {
        name: path.read_bytes()
        for name, path in paths.items()
    }
    real_replace = manifest_module.os.replace
    failed = False

    def fail_during_csv_promotion(source, destination):
        nonlocal failed
        source_path = Path(source)
        destination_path = Path(destination)
        if (
            not failed
            and destination_path == paths["csv"]
            and source_path.parent.name != "backup"
        ):
            failed = True
            raise OSError("simulated promotion failure")
        return real_replace(source, destination)

    monkeypatch.setattr(
        manifest_module.os,
        "replace",
        fail_during_csv_promotion,
    )
    with pytest.raises(ManifestError, match="simulated promotion failure"):
        write_generation_artifacts(
            target,
            records=linguistic_records,
            plan=linguistic_plan,
            config_hash=loaded_linguistic.config_hash,
            raw_config=loaded_linguistic.raw,
            overwrite=True,
        )

    assert failed
    assert {
        name: path.read_bytes()
        for name, path in paths.items()
    } == baseline


def test_a_new_interest_catalog_is_added_by_yaml_without_python_changes(
    tmp_path,
    loaded_linguistic,
):
    root = loaded_linguistic.project_root
    loaded_minimal = load_experiment(
        root / "tests" / "fixtures" / "configs" / "example_minimal.yaml"
    )
    raw = deep_thaw_json(loaded_minimal.raw)

    interest_path = tmp_path / "interests_macroareas.yaml"
    interest_path.write_text(
        yaml.safe_dump(
            {
                "catalog_id": "macroareas",
                "version": "1.0.0",
                "label": "Macroáreas",
                "entries": [
                    {
                        "id": "macroarea_saude",
                        "label": "Saúde",
                        "semantic_state": "provided",
                        "realizations": {
                            "first_person": (
                                "Eu me interesso pela macroárea de Saúde."
                            ),
                            "third_person": (
                                "A pessoa se interessa pela macroárea de Saúde."
                            ),
                            "form": "Saúde",
                        },
                    }
                ],
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    orders = yaml.safe_load(
        (root / raw["catalogs"]["orders"]).read_text(encoding="utf-8")
    )
    for profile in orders["profiles"]:
        profile["interest_order"].append("macroareas")
    order_path = tmp_path / "order_profiles.yaml"
    order_path.write_text(
        yaml.safe_dump(orders, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    raw["catalogs"]["interests"].append(str(interest_path))
    raw["catalogs"]["orders"] = str(order_path)
    raw["profiles"][0]["interests"].append(
        {
            "catalog_id": "macroareas",
            "interest_id": "macroarea_saude",
            "state": "provided",
        }
    )
    config_path = tmp_path / "third_interest_family.yaml"
    config_path.write_text(
        yaml.safe_dump(raw, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    loaded = load_experiment(config_path, project_root=root)
    plan = plan_experiment(
        loaded.spec,
        bundle=loaded.catalogs,
        templates=loaded.templates,
    )
    records = generate_prompts(
        plan,
        bundle=loaded.catalogs,
        templates=loaded.templates,
        config_hash=loaded.config_hash,
    )

    assert {
        catalog.catalog_id for catalog in loaded.catalogs.interests
    } == {"enem", "riasec", "macroareas"}
    assert records[0].interest_slot_ids[-1] == (
        "interest:macroareas:macroarea_saude"
    )
    assert "macroárea de Saúde" in records[0].profile_text
