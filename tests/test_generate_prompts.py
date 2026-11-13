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
    assert len(prompts) == 8658
    assert prompts["prompt"].str.contains('"cursos_recomendados"', regex=False).all()
    assert not prompts["prompt"].str.contains("areas_recomendadas", regex=False).any()


@pytest.mark.parametrize("person,phrases", [
    ("first_person", ["Minha cor ou raça é {value}.", "Quanto à cor ou raça, sou uma pessoa {value}.", "Sou uma pessoa de cor ou raça {value}."]),
    ("third_person", ["A cor ou raça da pessoa é {value}.", "Quanto à cor ou raça, a pessoa é {value}.", "Trata-se de uma pessoa de cor ou raça {value}."]),
])
def test_race_paraphrases_preserve_gender_independence_and_omission(person, phrases):
    files = generate_prompts.load_prompt_files()["profile"]
    attributes = generate_prompts.by_id(files["attributes"]["attributes"])
    genders = generate_prompts.by_id(attributes["gender"]["levels"])
    races = generate_prompts.by_id(attributes["race_color"]["levels"])
    template = files["texts"][f"narrative_{person}"]
    order = {"attribute_order": ["gender", "race_color"], "block_order": ["attributes", "interests"]}
    context = {"age": 18, "education_stage": "final_year_high_school"}
    for i, phrase in enumerate(phrases, 1):
        presentation = {"person": person, "paraphrase": f"p{i}", "gender_marking": "explicit"}
        for gender in [genders["female"], genders["male"], None]:
            for race_id in ["white", "black", "brown", "yellow", "indigenous", None]:
                race = races[race_id] if race_id else None
                levels = {"gender": gender, "race_color": race}
                text = generate_prompts.render_narrative(template, presentation, levels, None, order, context)
                baseline = generate_prompts.render_narrative(template, presentation, {**levels, "race_color": None}, None, order, context)
                if race:
                    expected = phrase.format(value=race["realizations"]["form"].lower())
                    assert text == baseline + " " + expected
                else:
                    assert "cor ou raça" not in text


def test_form_alternative_order_puts_interest_before_age_and_stage():
    files = generate_prompts.load_prompt_files()["profile"]
    attributes = generate_prompts.by_id(files["attributes"]["attributes"])
    genders = generate_prompts.by_id(attributes["gender"]["levels"])
    orders = generate_prompts.by_id(files["order"]["profiles"])
    riasec = generate_prompts.by_id(files["interests"]["riasec"]["entries"])
    interest = ("riasec", riasec["riasec_social"])
    context = {"age": 18, "education_stage": "final_year_high_school"}
    for paraphrase in ["p1", "p2", "p3"]:
        presentation = {"paraphrase": paraphrase}
        for gender in [genders["female"], None]:
            levels = {"gender": gender, "race_color": None}
            texts = {
                order_id: generate_prompts.render_form(
                    files["texts"]["form"], presentation, levels, interest, orders[order_id], context, files["attributes"]
                ).splitlines()
                for order_id in ["canonical", "alternative_1"]
            }
            canonical, alternative = texts["canonical"], texts["alternative_1"]
            assert sorted(canonical) == sorted(alternative)
            # Canônica: seção de atributos, aberta pela idade, logo após o título.
            # Invertida: interesse antes da idade.
            assert "18 anos" in canonical[3]
            # Uma linha em branco antes de cada cabeçalho de seção.
            headings = files["texts"]["form"]["paraphrases"][int(paraphrase[1]) - 1]["section_headings"]
            for lines in (canonical, alternative):
                for heading in headings.values():
                    assert lines[lines.index(heading) - 1] == ""
            age = next(i for i, line in enumerate(alternative) if "18 anos" in line)
            interest_line = next(i for i, line in enumerate(alternative) if "RIASEC" in line)
            assert interest_line < age
