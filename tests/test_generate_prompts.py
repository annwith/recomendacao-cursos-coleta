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
