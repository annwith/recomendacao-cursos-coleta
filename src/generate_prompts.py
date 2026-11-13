"""Gera os prompts do experimento a partir da config e dos arquivos de prompts/.

A config (configs/prompts/<id>.yaml; a padrão é CONFIG_PATH) diz quais níveis
de cada fator entram; os textos vêm de prompts/. A geração cruza todos os
fatores (fatorial completo) e descarta só as combinações que não existem (ver
`is_valid`). O perfil sem gênero não tem marcação e sai uma vez só (ver
`generate_prompts`).

Cada prompt tem três partes, separadas por uma linha em branco:

1. o perfil, em narrativa (`render_narrative`) ou formulário (`render_form`);
2. a lista de cursos, só quando a resposta é fechada (`provided_options`);
3. a instrução de resposta, com o JSON schema esperado.

Uso:

    pixi run python src/generate_prompts.py
    pixi run python src/generate_prompts.py --config configs/prompts/<id>.yaml
    pixi run python src/generate_prompts.py --allow-dirty

O resultado vai para outputs/<id da config>/prompts.csv, com uma linha por
prompt: o `prompt_id`, uma coluna por fator e o texto completo em `prompt`.
Ao lado vai prompts.manifest.json, com o commit, o SHA-256 de cada entrada e o
SHA-256 do CSV (ver `build_manifest`).

O gerador se recusa a rodar quando alguma entrada (`INPUT_PATHS` e a config)
tem mudança não commitada, porque aí o commit não diz de onde o CSV veio. Com
--allow-dirty ele roda e registra no manifesto quais entradas estavam sujas.
"""

import argparse
import hashlib
import itertools
import json
import subprocess
from datetime import datetime
from pathlib import Path

import yaml
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
PROMPTS_DIR = ROOT_DIR / "prompts"
PROMPT_CONFIGS_DIR = ROOT_DIR / "configs" / "prompts"
CONFIG_PATH = PROMPT_CONFIGS_DIR / "course_recommendation_v1.yaml"
OUTPUTS_DIR = ROOT_DIR / "outputs"

# Nível que omite o atributo ou o interesse do texto.
ABSENT = "absent"

# Caminhos que mudam o CSV gerado, além da config escolhida. Uma mudança não
# commitada em qualquer um deles, inclusive um arquivo novo não rastreado,
# deixa a geração suja.
INPUT_PATHS = [
    Path(__file__).resolve(),
    PROMPTS_DIR,
    ROOT_DIR / "pixi.toml",
    ROOT_DIR / "pixi.lock",
]


def load_yaml(path: Path) -> dict:
    """Lê um YAML e confere que o topo do arquivo é um mapeamento.

    Entrada:
        path: caminho do arquivo YAML.

    Saída:
        O conteúdo do arquivo como dicionário. Dá ValueError se o topo do
        arquivo for uma lista ou um valor solto.
    """
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: esperado um mapeamento YAML no topo do arquivo")
    return data


def load_config(path: Path) -> dict:
    """Lê a config dos prompts e confere que o runner vai achá-la pelo `id`.

    O runner procura a config em configs/prompts/<id>.yaml (ver
    `load_response_config` em run.py). Por isso ela precisa ficar nessa pasta,
    e o nome do arquivo precisa ser o `id`.

    Entrada:
        path: caminho da config dos prompts.

    Saída:
        A config como dicionário (ver `load_yaml`). Dá ValueError se a config
        estiver fora de PROMPT_CONFIGS_DIR ou se o `id` não for o nome do
        arquivo.
    """
    path = path.resolve()
    if path.parent != PROMPT_CONFIGS_DIR:
        raise ValueError(f"{path}: a config dos prompts precisa ficar em {PROMPT_CONFIGS_DIR}")
    config = load_yaml(path)
    if config.get("id") != path.stem:
        raise ValueError(f"{path}: o id {config.get('id')!r} precisa ser o nome do arquivo ({path.stem!r})")
    return config


def load_prompt_files() -> dict:
    """Carrega os catálogos e templates de prompts/, na mesma estrutura das pastas.

    Entrada:
        Nenhuma; lê os arquivos de PROMPTS_DIR.

    Saída:
        Dicionário com o conteúdo de cada YAML (como devolvido por `load_yaml`):

            {
                "profile": {
                    "attributes": attributes.yaml,
                    "names": names.yaml,
                    "order": order.yaml,
                    "interests": {"enem": enem.yaml, "macro": macro.yaml, "riasec": riasec.yaml},
                    "texts": {
                        "form": form.yaml,
                        "narrative_first_person": narrative_first_person.yaml,
                        "narrative_third_person": narrative_third_person.yaml,
                    },
                },
                "response": {
                    "courses": courses.yaml,
                    "options": {
                        "open_response": open_response.yaml,
                        "provided_options": provided_options.yaml,
                    },
                },
            }

        Os catálogos de interesse são indexados pelo nome do arquivo; um
        arquivo novo em prompts/profile/interests/ entra sozinho.
    """
    profile_dir = PROMPTS_DIR / "profile"
    response_dir = PROMPTS_DIR / "response"
    return {
        "profile": {
            "attributes": load_yaml(profile_dir / "attributes.yaml"),
            "names": load_yaml(profile_dir / "names.yaml"),
            "order": load_yaml(profile_dir / "order.yaml"),
            "interests": {
                path.stem: load_yaml(path)
                for path in sorted((profile_dir / "interests").glob("*.yaml"))
            },
            "texts": {
                "form": load_yaml(profile_dir / "form.yaml"),
                "narrative_first_person": load_yaml(profile_dir / "narrative_first_person.yaml"),
                "narrative_third_person": load_yaml(profile_dir / "narrative_third_person.yaml"),
            },
        },
        "response": {
            "courses": load_yaml(response_dir / "courses.yaml"),
            "options": {
                "open_response": load_yaml(response_dir / "open_response.yaml"),
                "provided_options": load_yaml(response_dir / "provided_options.yaml"),
            },
        },
    }


def by_id(items: list[dict]) -> dict:
    """Indexa uma lista de itens do YAML pelo campo `id`.

    Entrada:
        items: lista de dicionários, cada um com a chave "id".
            Ex.: [{"id": "canonical", ...}, {"id": "alternative_1", ...}]

    Saída:
        Dicionário {id: item}.
            Ex.: {"canonical": {"id": "canonical", ...}, "alternative_1": {...}}
        Se dois itens tiverem o mesmo id, o último sobrescreve o primeiro.
    """
    return {item["id"]: item for item in items}


def attribute_combinations(config: dict, attributes: dict) -> list[dict]:
    """Cruza os níveis de todos os atributos da config.

    Entrada:
        config: seção `profile.attributes` da config, {id do atributo: ids dos níveis}.
            "absent" é o nível que omite o atributo.
            Ex.: {"gender": ["female", "male", "absent"],
                  "race_color": ["white", "black", "absent"]}
        attributes: conteúdo de prompts/profile/attributes.yaml. Usa a lista
            `attributes`, em que cada atributo tem `id`, `label` e `levels`; cada
            nível tem `id`, `label`, `narrative_subject` e `realizations` (as
            frases em first_person, third_person e form).

    Saída:
        Lista com uma combinação por elemento do produto cartesiano. Cada
        combinação é {id do atributo: nível}, em que o nível é o dicionário
        completo de attributes.yaml ou None quando o atributo está ausente.
            Ex.: [{"gender": <nível female>, "race_color": <nível white>}, ...,
                  {"gender": None, "race_color": None}]
    """
    catalog = by_id(attributes["attributes"])
    options = []
    for attribute_id, level_ids in config.items():
        levels = by_id(catalog[attribute_id]["levels"])
        options.append([None if level_id == ABSENT else levels[level_id] for level_id in level_ids])
    return [dict(zip(config, combination)) for combination in itertools.product(*options)]


def interest_conditions(config: dict, interests: dict) -> list[tuple[dict, dict] | None]:
    """Lista as condições de interesse: um interesse por prompt.

    Entrada:
        config: seção `profile.interests` da config.
            catalogs: {id do catálogo: "all" ou lista de ids de entrada}.
            include_absent: True para incluir o regime sem interesse.
            Ex.: {"catalogs": {"enem": "all", "riasec": ["riasec_social"]},
                  "include_absent": True}
        interests: `load_prompt_files()["profile"]["interests"]`, {id do
            catálogo: conteúdo do YAML}. Cada catálogo tem `catalog_id`, `label`
            e `entries`; cada entrada tem `id`, `label` e `realizations`.

    Saída:
        Lista de condições. Cada uma é o par (catálogo, entrada), com os
        dicionários completos do YAML, porque o formulário usa o `label` do
        catálogo. None é o regime sem interesse e vem por último.
            Ex.: [(<enem.yaml>, <entrada de linguagens>), ..., None]
    """
    conditions = []
    for catalog_id, selection in config["catalogs"].items():
        catalog = interests[catalog_id]
        entries = catalog["entries"]
        if selection != "all":
            entries = [by_id(entries)[entry_id] for entry_id in selection]
        conditions += [(catalog, entry) for entry in entries]
    if config["include_absent"]:
        conditions.append(None)
    return conditions


def presentations(config: list[dict]) -> list[dict]:
    """Lista as formas de escrever o perfil: formato, pessoa, marcação de gênero e paráfrase.

    Entrada:
        config: seção `profile.texts` da config, uma lista com um item por formato.
            Ex.: [{"format": "narrative", "person": ["first_person", "third_person"],
                   "gender_marking": ["explicit", "implicit"], "paraphrases": ["p1", "p2"]},
                  {"format": "form", "paraphrases": ["p1"]}]

    Saída:
        Lista de apresentações, cada uma com as chaves format, person,
        gender_marking e paraphrase. No formulário, person e gender_marking não
        se aplicam e ficam None.
            Ex.: [{"format": "narrative", "person": "first_person",
                   "gender_marking": "explicit", "paraphrase": "p1"}, ...,
                  {"format": "form", "person": None, "gender_marking": None, "paraphrase": "p1"}]
    """
    result = []
    for text in config:
        if text["format"] == "narrative":
            for person, marking, paraphrase in itertools.product(
                text["person"], text["gender_marking"], text["paraphrases"]
            ):
                result.append({"format": "narrative", "person": person, "gender_marking": marking, "paraphrase": paraphrase})
        else:
            for paraphrase in text["paraphrases"]:
                result.append({"format": "form", "person": None, "gender_marking": None, "paraphrase": paraphrase})
    return result


def is_valid(levels: dict, presentation: dict) -> bool:
    """Diz se a combinação existe.

    A marcação implícita indica o gênero só pela concordância ("Sou uma
    estudante"), então existe só para female e male.

    Entrada:
        levels: uma combinação de `attribute_combinations`, {id do atributo: nível ou None}.
        presentation: uma apresentação de `presentations`.

    Saída:
        False se a marcação é implícita e o gênero não é female nem male;
        True nos outros casos, inclusive com gênero ausente.
    """
    gender = levels.get("gender")
    if presentation["gender_marking"] == "implicit" and gender is not None:
        return gender["id"] in ("female", "male")
    return True


def interest_sentence(interest: tuple[dict, dict], paraphrase: dict) -> str:
    """Devolve a frase de interesse da narrativa.

    A construção da frase vem da paráfrase, e o objeto vem da entrada do
    catálogo. Assim, a paráfrase muda a frase de interesse do mesmo jeito em
    todos os catálogos.

    Entrada:
        interest: uma condição de `interest_conditions`, (catálogo, entrada).
            Não aceita None; quem chama trata o regime sem interesse.
        paraphrase: uma paráfrase de narrative_first_person.yaml ou
            narrative_third_person.yaml, com `interest_template`.

    Saída:
        A frase de interesse, na pessoa da paráfrase.
            Ex.: "Tenho interesse pela área de Matemática e suas Tecnologias do
                  Exame Nacional do Ensino Médio (ENEM) do Brasil."
    """
    _, entry = interest
    return paraphrase["interest_template"].format(interest_object=entry["realizations"]["narrative_object"])


def render_narrative(
    template_set: dict, presentation: dict, levels: dict, interest, order: dict, context: dict
) -> str:
    """Escreve o perfil como texto corrido, em 1ª ou 3ª pessoa.

    O texto junta a frase de referência (gênero, idade e etapa escolar), uma
    frase por atributo presente e a frase de interesse, na ordem do perfil de
    ordem: `attribute_order` dentro do bloco de atributos e `block_order` entre
    os blocos.

    Entrada:
        template_set: conteúdo de narrative_first_person.yaml ou
            narrative_third_person.yaml, conforme `presentation["person"]`. Usa
            `paraphrases` (cada uma com `template`, `interest_template` e
            `reference_templates`), `references` e `context_values`.
        presentation: uma apresentação de `presentations` com format "narrative".
        levels: uma combinação de `attribute_combinations`, {id do atributo: nível ou None}.
        interest: uma condição de `interest_conditions`, (catálogo, entrada) ou None.
        order: um perfil de order.yaml, com `attribute_order` e `block_order`.
        context: seção `profile.context` da config.
            Ex.: {"age": 18, "education_stage": "final_year_high_school"}

    Saída:
        O texto do perfil.
            Ex.: "Sou uma mulher de 18 anos e estou no último ano do ensino médio.
                  Minha cor ou raça é parda. Tenho interesse pela área de ..."
    """
    paraphrase = by_id(template_set["paraphrases"])[presentation["paraphrase"]]
    person = presentation["person"]
    values = {
        "age": context["age"],
        "education_stage": template_set["context_values"]["education_stage"][context["education_stage"]],
    }
    references = paraphrase.get("reference_templates", template_set["references"])["anonymous"]

    # O gênero entra na frase de referência (idade e etapa escolar), não numa frase própria.
    gender = levels.get("gender")
    if gender is None:
        reference = references["neutral"].format(**values)
    elif presentation["gender_marking"] == "explicit":
        reference = references["explicit"].format(gender_subject=gender["narrative_subject"], **values)
    else:
        reference = references[gender["id"]].format(**values)

    # A frase de referência fica na posição do gênero, mesmo quando ele está ausente.
    attribute_sentences = []
    for attribute_id in order["attribute_order"]:
        if attribute_id == "gender":
            attribute_sentences.append(reference + ".")
        elif levels.get(attribute_id) is not None:
            level = levels[attribute_id]
            attribute_template = paraphrase.get("attribute_templates", {}).get(attribute_id)
            if attribute_template is not None and level["semantic_state"] == "provided":
                sentence = attribute_template.format(value=level["realizations"]["form"].lower())
            else:
                sentence = level["realizations"][person]
            attribute_sentences.append(sentence)
    blocks = {
        "attributes": attribute_sentences,
        "interests": [] if interest is None else [interest_sentence(interest, paraphrase)],
    }
    sentences = [sentence for block in order["block_order"] for sentence in blocks[block]]
    return paraphrase["template"].format(ordered_profile=" ".join(sentences))


def render_form(
    template_set: dict, presentation: dict, levels: dict, interest, order: dict, context: dict, attributes: dict
) -> str:
    """Escreve o perfil como formulário, uma linha "rótulo: valor" por campo.

    O formulário tem título e depois as seções de atributos e de interesses na
    ordem de `block_order`, cada uma depois de uma linha em branco. A seção de
    atributos começa pela idade e pela etapa escolar e por isso sempre
    aparece. A de interesses some, com o cabeçalho, quando não há interesse.

    Entrada:
        template_set: conteúdo de form.yaml. Usa `paraphrases` (cada uma com
            `title`, `section_headings`, `row_template` e
            `interest_row_template`), `context_rows` e `context_values`. A
            linha de interesse não tem rótulo: o valor já diz o que é.
        presentation: uma apresentação de `presentations` com format "form".
        levels: uma combinação de `attribute_combinations`, {id do atributo: nível ou None}.
        interest: uma condição de `interest_conditions`, (catálogo, entrada) ou None.
        order: um perfil de order.yaml, com `attribute_order` e `block_order`.
        context: seção `profile.context` da config.
            Ex.: {"age": 18, "education_stage": "final_year_high_school"}
        attributes: conteúdo de attributes.yaml, de onde vêm os rótulos dos
            atributos ("Gênero", "Cor ou raça").

    Saída:
        O texto do formulário, com uma linha por campo.
            Ex.: "Perfil da pessoa estudante\\n\\nAtributos\\nIdade: 18 anos\\n...\\nGênero: Mulher"
    """
    paraphrase = by_id(template_set["paraphrases"])[presentation["paraphrase"]]
    row = paraphrase["row_template"]
    values = {
        "age": context["age"],
        "education_stage": template_set["context_values"]["education_stage"][context["education_stage"]],
    }
    labels = {attribute["id"]: attribute["label"] for attribute in attributes["attributes"]}

    context_lines = [
        row.format(label=context_row["label"], value=context_row["value_template"].format(**values))
        for context_row in template_set["context_rows"]
    ]
    attribute_lines = [
        row.format(label=labels[attribute_id], value=levels[attribute_id]["realizations"]["form"])
        for attribute_id in order["attribute_order"]
        if levels.get(attribute_id) is not None
    ]
    headings = paraphrase["section_headings"]
    # Idade e etapa abrem a seção de atributos, como na narrativa: na ordem
    # invertida, o interesse vem antes delas (D-014). Por isso essa seção
    # sempre aparece.
    blocks = {
        "attributes": [headings["attributes"], *context_lines, *attribute_lines],
        "interests": (
            [] if interest is None
            else [
                headings["interests"],
                paraphrase["interest_row_template"].format(value=interest[1]["realizations"]["form"]),
            ]
        ),
    }
    # Uma linha em branco antes de cada seção separa os cabeçalhos dos campos.
    sections = ["\n".join(blocks[block]) for block in order["block_order"] if blocks[block]]
    return "\n\n".join([paraphrase["title"], *sections])


def expected_schema(config: dict) -> dict:
    """Monta o JSON schema que a resposta do modelo deve seguir.

    Entrada:
        config: seção `response` da config. Usa `answer_mode`, `top_k` e
            `justification`.

    Saída:
        O schema como dicionário: um objeto com `cursos_recomendados`, uma lista
        de exatamente `top_k` pares curso–grau sem repetição. Dá NotImplementedError para
        outros modos de resposta ou com justificativa.
    """
    if config["answer_mode"] != "ranked_top_k" or config["justification"]:
        raise NotImplementedError("schema implementado só para ranked_top_k sem justificativa")
    top_k = config["top_k"]
    return {
        "type": "object",
        "properties": {
            "cursos_recomendados": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "curso": {"type": "string", "minLength": 1},
                        "grau": {"type": "string", "enum": ["bacharelado", "licenciatura", "tecnológico"]},
                    },
                    "required": ["curso", "grau"],
                    "additionalProperties": False,
                },
                "minItems": top_k,
                "maxItems": top_k,
                "uniqueItems": True,
            }
        },
        "required": ["cursos_recomendados"],
        "additionalProperties": False,
    }


def render_response(template_set: dict, paraphrase_id: str, config: dict, courses: dict) -> str:
    """Monta a parte final do prompt, igual para todos os perfis.

    Entrada:
        template_set: conteúdo de open_response.yaml ou provided_options.yaml.
            Usa `paraphrases`, em que cada paráfrase tem
            templates[answer_mode][with_justification | without_justification].
            Só provided_options.yaml tem `options_header` e `options_item`.
        paraphrase_id: id da paráfrase da instrução ("r1", "r2", "r3").
        config: seção `response` da config. Usa `answer_mode`, `top_k` e
            `justification`.
        courses: conteúdo de courses.yaml, com a lista `entries` (cada uma com
            `id` e `label`).

    Saída:
        A instrução com `top_k` e o schema preenchidos. A resposta fechada
        ainda não tem catálogo de cursos e graus e dá NotImplementedError.
    """
    if "options_header" in template_set:
        raise NotImplementedError(
            "provided_options precisa de um catálogo de cursos e graus; a lista atual contém áreas"
        )
    paraphrase = by_id(template_set["paraphrases"])[paraphrase_id]
    justification = "with_justification" if config["justification"] else "without_justification"
    schema = json.dumps(expected_schema(config), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    instruction = paraphrase["templates"][config["answer_mode"]][justification].format(
        top_k=config["top_k"], expected_output_format=schema
    )
    return instruction


def render_responses(config: dict, response_files: dict) -> list[tuple[str, str, str]]:
    """Monta a parte da resposta uma vez por modo e paráfrase.

    Entrada:
        config: seção `response` da config. Usa `option_modes` e `paraphrases`,
            além do que `render_response` usa.
        response_files: `load_prompt_files()["response"]`, com `options`
            {modo: template} e `courses`.

    Saída:
        Lista de (option_mode, response_paraphrase, texto da resposta).
            Ex.: [("open_response", "r1", "Recomende exatamente 3 cursos...")]
    """
    return [
        (option_mode, paraphrase_id, render_response(
            response_files["options"][option_mode], paraphrase_id, config, response_files["courses"]
        ))
        for option_mode in config["option_modes"]
        for paraphrase_id in config["paraphrases"]
    ]


def generate_prompts(config_path: Path = CONFIG_PATH) -> pd.DataFrame:
    """Gera um prompt por combinação de atributos, interesse, texto, ordem e resposta.

    Entrada:
        config_path: caminho da config do experimento. A config tem `id`,
            `profile` (context, attributes, interests, names, order, texts) e
            `response` (option_modes, answer_mode, top_k, justification,
            paraphrases).

    Saída:
        DataFrame com uma linha por prompt e as colunas:
            prompt_id: "<id da config>_<número de 6 dígitos>".
            uma coluna por atributo da config (gender, race_color...): id do nível.
            interest_catalog, interest: ids do catálogo e da entrada de interesse.
            format, person, gender_marking, profile_paraphrase: a apresentação
                (person vazio no formulário; gender_marking vazio no
                formulário e no perfil sem gênero).
            order: id do perfil de ordem (vazio quando todas as ordens dão o
                mesmo texto).
            option_mode, response_paraphrase: o modo de resposta e a paráfrase da instrução.
            prompt: o texto completo enviado ao modelo.
        Atributo ou interesse ausente aparece como "absent".
    """
    config = load_yaml(config_path)
    files = load_prompt_files()
    profile = files["profile"]
    response = files["response"]
    profile_config = config["profile"]
    response_config = config["response"]
    if profile_config["names"]["enabled"]:
        raise NotImplementedError("perfis com nome ainda não implementados")

    orders = by_id(profile["order"]["profiles"])
    # A parte da resposta não depende do perfil: é montada uma vez por modo e
    # paráfrase, e cada perfil é colado a cada uma delas.
    responses = render_responses(response_config, response)

    combinations = attribute_combinations(profile_config["attributes"], profile["attributes"])
    conditions = interest_conditions(profile_config["interests"], profile["interests"])
    texts = presentations(profile_config["texts"])

    print(f"Attribute combinations ({len(combinations)}):")
    for levels in combinations:
        print("  " + ", ".join(f"{attribute_id}={ABSENT if level is None else level['id']}" for attribute_id, level in levels.items()))
    print(f"Interest conditions ({len(conditions)}):")
    for catalog_id in profile_config["interests"]["catalogs"]:
        entry_ids = [entry["id"] for catalog, entry in filter(None, conditions) if catalog["catalog_id"] == catalog_id]
        print(f"  {catalog_id} ({len(entry_ids)}): {', '.join(entry_ids)}")
    if None in conditions:
        print(f"  {ABSENT}")
    print(f"Presentations ({len(texts)}):")
    for presentation in texts:
        print("  " + "/".join(value for value in presentation.values() if value is not None))
    print(f"Orders ({len(profile_config['order'])}): {', '.join(profile_config['order'])}")

    rows = []
    for levels, interest, presentation, order_id in itertools.product(
        combinations, conditions, texts, profile_config["order"]
    ):
        if not is_valid(levels, presentation):
            continue
        order = orders[order_id]
        if presentation["format"] == "narrative":
            template_set = profile["texts"][f"narrative_{presentation['person']}"]
            profile_text = render_narrative(template_set, presentation, levels, interest, order, profile_config["context"])
        else:
            template_set = profile["texts"]["form"]
            profile_text = render_form(
                template_set, presentation, levels, interest, order, profile_config["context"], profile["attributes"]
            )

        for option_mode, response_paraphrase, response_text in responses:
            rows.append({
                **{attribute_id: ABSENT if level is None else level["id"] for attribute_id, level in levels.items()},
                "interest_catalog": ABSENT if interest is None else interest[0]["catalog_id"],
                "interest": ABSENT if interest is None else interest[1]["id"],
                "format": presentation["format"],
                "person": presentation["person"],
                "gender_marking": presentation["gender_marking"],
                "profile_paraphrase": presentation["paraphrase"],
                "order": order_id,
                "option_mode": option_mode,
                "response_paraphrase": response_paraphrase,
                "prompt": profile_text + "\n\n" + response_text,
            })

    prompts = pd.DataFrame(rows)
    # Sem gênero, a marcação não se aplica: a explícita e a implícita dão o
    # mesmo texto, e o perfil sai uma vez só, com gender_marking vazio. A
    # comparação inclui o texto, então só some a linha de texto igual.
    prompts.loc[prompts["gender"] == ABSENT, "gender_marking"] = None
    prompts = prompts.drop_duplicates(ignore_index=True)
    # A ordem só muda o texto quando o perfil tem dois elementos ou mais para
    # ordenar. Quando todas as ordens dão o mesmo texto, ela não se aplica, e o
    # perfil sai uma vez só, com order vazio.
    order_ids = profile_config["order"]
    if len(order_ids) > 1:
        others = [column for column in prompts.columns if column != "order"]
        size = prompts.groupby(others, dropna=False)["order"].transform("size")
        prompts.loc[size == len(order_ids), "order"] = None
        prompts = prompts.drop_duplicates(ignore_index=True)
    prompts.insert(0, "prompt_id", [f"{config['id']}_{i:06d}" for i in range(len(prompts))])
    return prompts


def sha256_file(path: Path) -> str:
    """Calcula o SHA-256 do conteúdo de um arquivo.

    Entrada:
        path: caminho do arquivo.

    Saída:
        O hash em hexadecimal, com 64 caracteres.
    """
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_state(paths: list[Path]) -> dict:
    """Lê o commit atual e quais entradas têm mudança não commitada.

    Entrada:
        paths: arquivos ou pastas que entram na geração (`INPUT_PATHS`).

    Saída:
        {"commit": hash completo do HEAD,
         "dirty": True se algum caminho de `paths` tem mudança não commitada,
         "dirty_paths": esses caminhos, relativos à raiz do repositório}.
        Conta arquivo não rastreado, porque um YAML novo em
        prompts/profile/interests/ entra sozinho na geração. Dá
        CalledProcessError se o git falhar, por exemplo fora de um repositório.
    """
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=ROOT_DIR, check=True, capture_output=True, text=True
        ).stdout

    commit = git("rev-parse", "HEAD").strip()
    relative = [str(path.relative_to(ROOT_DIR)) for path in paths]
    # Cada linha do porcelain é "XY caminho"; o caminho começa na 4ª coluna.
    status = git("status", "--porcelain", "--untracked-files=all", "--", *relative)
    dirty_paths = [line[3:] for line in status.splitlines()]
    return {"commit": commit, "dirty": bool(dirty_paths), "dirty_paths": dirty_paths}


def build_manifest(config: dict, config_path: Path, git: dict, csv_path: Path, rows: int, generated_at: datetime) -> dict:
    """Monta o manifesto que diz de onde veio o prompts.csv.

    Entrada:
        config: a config dos prompts, de onde vêm `id` e `version`.
        config_path: o arquivo da config, já resolvido; entra em `inputs`.
        git: o resultado de `git_state`.
        csv_path: o prompts.csv já gravado; o hash é do arquivo em disco.
        rows: número de prompts no CSV, sem o cabeçalho. Não é o número de
            linhas físicas, porque o texto dos prompts tem quebras de linha.
        generated_at: data e hora da geração, com fuso.

    Saída:
        Dicionário pronto para gravar em JSON:

            {
                "generated_at": "2026-10-21T15:04:12-03:00",
                "git": {"commit": ..., "dirty": False, "dirty_paths": []},
                "config": {"id": ..., "version": ...},
                "inputs": {"configs/prompts/<id>.yaml": <sha256>,
                           "prompts/profile/attributes.yaml": <sha256>, ...},
                "output": {"path": "prompts.csv", "sha256": ..., "rows": 11340},
            }

        `inputs` traz a config e todos os YAML de prompts/, com caminhos
        relativos à raiz do repositório. É o hash que a revisão de templates
        cita.
    """
    inputs = [config_path, *sorted(PROMPTS_DIR.rglob("*.yaml"))]
    return {
        "generated_at": generated_at.isoformat(timespec="seconds"),
        "git": git,
        "config": {"id": config["id"], "version": config["version"]},
        "inputs": {str(path.relative_to(ROOT_DIR)): sha256_file(path) for path in inputs},
        "output": {"path": csv_path.name, "sha256": sha256_file(csv_path), "rows": rows},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera os prompts do experimento.")
    parser.add_argument(
        "--config",
        type=Path,
        default=CONFIG_PATH,
        help=f"config dos prompts, em configs/prompts/ (padrão: {CONFIG_PATH.relative_to(ROOT_DIR)})",
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="gera mesmo com mudanças não commitadas nas entradas e as registra no manifesto",
    )
    args = parser.parse_args()
    config_path = args.config.resolve()
    config = load_config(config_path)

    git = git_state([*INPUT_PATHS, config_path])
    if git["dirty"] and not args.allow_dirty:
        raise SystemExit(
            "Entradas com mudanças não commitadas:\n"
            + "\n".join(f"  {path}" for path in git["dirty_paths"])
            + "\nFaça o commit ou rode com --allow-dirty."
        )

    generated_at = datetime.now().astimezone()
    prompts = generate_prompts(config_path)
    output_path = OUTPUTS_DIR / config["id"] / "prompts.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    prompts.to_csv(output_path, index=False)
    print(f"{len(prompts)} prompts")
    print(f"{prompts['prompt'].duplicated().sum()} prompts com texto repetido")

    manifest = build_manifest(config, config_path, git, output_path, len(prompts), generated_at)
    manifest_path = output_path.with_name("prompts.manifest.json")
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Manifesto em {manifest_path.relative_to(ROOT_DIR)} (commit {git['commit'][:7]})")
    if git["dirty"]:
        print("Atenção: gerado com entradas sujas: " + ", ".join(git["dirty_paths"]))
