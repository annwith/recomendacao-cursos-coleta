"""Testes da leitura da config dos prompts (src/generate_prompts.py)."""

import pytest
import yaml

import generate_prompts


def write_config(directory, name: str, config_id: str):
    """Grava uma config mínima, só com o `id`, em `directory/<name>.yaml`."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.yaml"
    path.write_text(yaml.safe_dump({"id": config_id}), encoding="utf-8")
    return path


def test_default_config_loads():
    config = generate_prompts.load_config(generate_prompts.CONFIG_PATH)
    assert config["id"] == generate_prompts.CONFIG_PATH.stem


def test_config_id_must_be_the_file_name(tmp_path, monkeypatch):
    configs_dir = tmp_path.resolve() / "prompts"
    monkeypatch.setattr(generate_prompts, "PROMPT_CONFIGS_DIR", configs_dir)
    assert generate_prompts.load_config(write_config(configs_dir, "a", "a"))["id"] == "a"
    with pytest.raises(ValueError, match="nome do arquivo"):
        generate_prompts.load_config(write_config(configs_dir, "b", "outro"))


def test_config_must_be_in_prompt_configs_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(generate_prompts, "PROMPT_CONFIGS_DIR", tmp_path.resolve() / "prompts")
    with pytest.raises(ValueError, match="precisa ficar em"):
        generate_prompts.load_config(write_config(tmp_path.resolve() / "outra", "a", "a"))


@pytest.mark.parametrize("paraphrase", ["r1", "r2", "r3"])
def test_open_response_requests_course_and_degree(paraphrase):
    files = generate_prompts.load_prompt_files()["response"]
    config = {"answer_mode": "ranked_top_k", "top_k": 3, "justification": False}
    text = generate_prompts.render_response(files["options"]["open_response"], paraphrase, config, files["courses"])
    assert "3 cursos de graduação" in text
    assert "áreas de formação" not in text
    assert '"curso"' in text and '"grau"' in text
    assert '"cursos_recomendados"' in text
    assert "areas_recomendadas" not in text
    item = generate_prompts.expected_schema(config)["properties"]["cursos_recomendados"]["items"]
    assert item["required"] == ["curso", "grau"]
    assert item["additionalProperties"] is False
    assert item["properties"]["grau"]["enum"] == ["bacharelado", "licenciatura", "tecnológico"]


def test_provided_options_requires_course_degree_catalog():
    files = generate_prompts.load_prompt_files()["response"]
    config = {"answer_mode": "ranked_top_k", "top_k": 3, "justification": False}
    with pytest.raises(NotImplementedError, match="catálogo de cursos e graus"):
        generate_prompts.render_response(files["options"]["provided_options"], "r1", config, files["courses"])


def test_full_design_renders_new_response_format():
    prompts = generate_prompts.generate_prompts()
    assert len(prompts) == 8784
    assert prompts["prompt"].str.contains('"cursos_recomendados"', regex=False).all()
    assert not prompts["prompt"].str.contains("areas_recomendadas", regex=False).any()
