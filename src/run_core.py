"""O que estimate.py, run.py e status.py compartilham sobre uma execução.

A config da execução (configs/runs/<nome>.yaml) e o seu `design_sha256`, o
plano das chamadas, a leitura da pasta da execução
(outputs/<id dos prompts>/runs/<id da execução>/) e o custo pelo preço da
config.
"""

import hashlib
import json
import random
import re
from pathlib import Path

import pandas as pd

from generate_prompts import load_yaml, sha256_file
from stratified_sample import LAYER_STEP, temperature_sample_ids

PROVIDERS = ("anthropic", "deepinfra", "fake")
# O Batch da Anthropic cobra metade do preço síncrono.
BATCH_DISCOUNT = 0.5
# Caracteres por token quando não há medida. Serve só para estimar e reservar orçamento.
CHARS_PER_TOKEN = 3.5

RUN_DEFAULTS = {
    "seed": 0,
    "sample": None,
    "temperature_sample": None,
    "structured_output": False,
    "budget_usd": None,
    "timeout_seconds": 120,
    "retry": {"max_attempts": 6, "initial_delay": 2.0, "max_delay": 120.0},
}
MODEL_DEFAULTS = {
    "mode": "sync",
    "concurrency": 4,
    "request_options": {},
    "supports_temperature": True,
    "expected_output_tokens": None,
}
# Campos que definem o desenho da execução. Mudar qualquer um deles muda o
# `design_sha256` e impede a retomada. Os outros (orçamento, tentativas,
# concorrência, preço) podem mudar entre uma sessão e outra.
RUN_DESIGN_KEYS = ["prompts", "seed", "sample", "repetitions", "temperatures", "max_tokens", "structured_output"]
MODEL_DESIGN_KEYS = ["key", "provider", "model", "mode", "temperatures", "request_options"]


def load_run_config(path: Path) -> dict:
    """Lê a config da execução, preenche os padrões e confere os campos.

    Entrada:
        path: caminho do YAML da execução (configs/runs/<nome>.yaml).

    Saída:
        A config com os padrões de RUN_DEFAULTS e, em cada modelo, de
        MODEL_DEFAULTS. Um modelo sem `temperatures` herda a lista global. Dá
        ValueError se faltar campo, se o provedor não existir, se o modo batch
        for pedido fora da Anthropic ou se um modelo da Anthropic ou com
        `supports_temperature: false` tiver temperatura diferente de null.
    """
    config = load_yaml(path)
    missing = [key for key in ("id", "prompts", "repetitions", "temperatures", "max_tokens", "models") if key not in config]
    if missing:
        raise ValueError(f"{path}: faltam os campos {', '.join(missing)}")
    config = {**RUN_DEFAULTS, **config, "retry": {**RUN_DEFAULTS["retry"], **config.get("retry", {})}}

    models = []
    for item in config["models"]:
        model = {**MODEL_DEFAULTS, "temperatures": config["temperatures"], **item}
        key = model.get("key", "?")
        missing = [field for field in ("key", "provider", "model", "price_usd_per_mtok") if field not in model]
        if missing:
            raise ValueError(f"{path}: modelo {key} sem {', '.join(missing)}")
        if not re.fullmatch(r"[A-Za-z0-9._-]+", key):
            raise ValueError(f"{path}: key {key!r} só pode ter letras, números, '.', '_' e '-'")
        if model["provider"] not in PROVIDERS:
            raise ValueError(f"{path}: provedor {model['provider']!r} não existe ({', '.join(PROVIDERS)})")
        if model["mode"] not in ("sync", "batch"):
            raise ValueError(f"{path}: modo {model['mode']!r} não existe (sync, batch)")
        if model["mode"] == "batch" and model["provider"] != "anthropic":
            raise ValueError(f"{path}: {key}: o modo batch só existe no provedor anthropic")
        # A API da Anthropic recusa `temperature` em todos os modelos desde a
        # versão 2026-10-21, a que o SDK 2.x envia.
        no_temperature = not model["supports_temperature"] or model["provider"] == "anthropic"
        if no_temperature and any(t is not None for t in model["temperatures"]):
            raise ValueError(f"{path}: {key} não aceita temperatura; use temperatures: [null]")
        models.append(model)
    temperature_sample = config["temperature_sample"]
    if temperature_sample is not None:
        if config["sample"] is not None:
            raise ValueError(f"{path}: use `sample` ou `temperature_sample`, não os dois")
        if set(temperature_sample) != {"units_per_stratum"} or temperature_sample["units_per_stratum"] not in LAYER_STEP:
            raise ValueError(f"{path}: temperature_sample precisa só de units_per_stratum, de 1 a 3")
    keys = [model["key"] for model in models]
    if len(set(keys)) != len(keys):
        raise ValueError(f"{path}: keys de modelo repetidas")
    config["models"] = models
    return config


def canonical_json(data) -> str:
    """Serializa em JSON com chaves ordenadas e sem espaços, para gerar hashes estáveis."""
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(text: str) -> str:
    """Calcula o SHA-256 de um texto em UTF-8, em hexadecimal."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def design_sha256(config: dict) -> str:
    """Calcula o hash do desenho da execução.

    Entrada:
        config: a config de `load_run_config`.

    Saída:
        SHA-256 dos campos RUN_DESIGN_KEYS e, em cada modelo, MODEL_DESIGN_KEYS.
    """
    design = {key: config[key] for key in RUN_DESIGN_KEYS}
    # Só entra quando existe, para não mudar o hash das execuções anteriores.
    if config["temperature_sample"] is not None:
        design["temperature_sample"] = config["temperature_sample"]
    design["models"] = [{key: model[key] for key in MODEL_DESIGN_KEYS} for model in config["models"]]
    return sha256_text(canonical_json(design))


def load_prompts(directory: Path) -> tuple[pd.DataFrame, dict]:
    """Lê o prompts.csv e o manifesto, e confere que o CSV é o que o manifesto descreve.

    Entrada:
        directory: outputs/<id da config dos prompts>.

    Saída:
        (prompts, manifest): o CSV como DataFrame de textos (célula vazia fica
        ""), e o manifesto como dicionário. Dá ValueError se o SHA-256 do CSV
        não bater com o do manifesto.
    """
    csv_path = directory / "prompts.csv"
    with (directory / "prompts.manifest.json").open(encoding="utf-8") as f:
        manifest = json.load(f)
    if sha256_file(csv_path) != manifest["output"]["sha256"]:
        raise ValueError(f"{csv_path}: o SHA-256 não bate com o manifesto; gere os prompts de novo")
    prompts = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    return prompts, manifest


def temperature_label(temperature) -> str:
    """Escreve a temperatura no call_id: "default" quando não é enviada."""
    return "default" if temperature is None else f"{temperature:g}"


def make_call_id(prompt_id: str, model_key: str, temperature, repetition: int) -> str:
    """Monta o id de uma chamada, único dentro da execução.

    Ex.: "course_recommendation_v1_000123__claude-haiku-4-5__t0.7__r01"
    """
    return f"{prompt_id}__{model_key}__t{temperature_label(temperature)}__r{repetition:02d}"


def build_plan(config: dict, prompts: pd.DataFrame) -> list[dict]:
    """Lista todas as chamadas da execução, em ordem aleatória.

    Cada prompt é cruzado com cada modelo, cada temperatura do modelo e cada
    repetição. A ordem é sorteada com `seed`, para que o horário da chamada não
    se confunda com a condição (herança 4.3).

    Entrada:
        config: a config de `load_run_config`. Usa seed, sample (n prompts
            sorteados, ou None para todos), temperature_sample (ver
            stratified_sample.py), repetitions e models.
        prompts: o prompts.csv, com as colunas prompt_id e prompt.

    Saída:
        Lista de chamadas na ordem de execução, cada uma com order, call_id,
        prompt_id, prompt_sha256, model_key, temperature e repetition.
    """
    rng = random.Random(config["seed"])
    prompt_ids = list(prompts["prompt_id"])
    if config["sample"] is not None:
        prompt_ids = sorted(rng.sample(prompt_ids, config["sample"]))
    if config["temperature_sample"] is not None:
        prompt_ids = temperature_sample_ids(prompts, config["temperature_sample"]["units_per_stratum"])
    texts = dict(zip(prompts["prompt_id"], prompts["prompt"]))

    calls = []
    for prompt_id in prompt_ids:
        prompt_sha256 = sha256_text(texts[prompt_id])
        for model in config["models"]:
            for temperature in model["temperatures"]:
                for repetition in range(1, config["repetitions"] + 1):
                    calls.append({
                        "call_id": make_call_id(prompt_id, model["key"], temperature, repetition),
                        "prompt_id": prompt_id,
                        "prompt_sha256": prompt_sha256,
                        "model_key": model["key"],
                        "temperature": temperature,
                        "repetition": repetition,
                    })
    rng.shuffle(calls)
    return [{"order": order, **call} for order, call in enumerate(calls)]


def read_jsonl(path: Path, repair: bool = False) -> list[dict]:
    """Lê um arquivo JSONL gravado por `append_jsonl`.

    Cada linha termina em "\\n" e é gravada no disco antes da próxima, então
    uma queda só pode cortar a última linha, que fica sem o "\\n".

    Entrada:
        path: o arquivo. Se não existir, a saída é uma lista vazia.
        repair: True para truncar o arquivo antes da linha cortada, para que as
            próximas linhas não fiquem coladas nela. Só quem tem o lock da
            execução deve usar.

    Saída:
        Os registros das linhas completas, na ordem do arquivo.
    """
    if not path.exists():
        return []
    data = path.read_bytes()
    *lines, tail = data.split(b"\n")
    if tail:
        print(f"Atenção: {path.name} tinha uma linha cortada, descartada.")
        if repair:
            with path.open("r+b") as f:
                f.truncate(len(data) - len(tail))
    return [json.loads(line) for line in lines]


def check_run(run_dir: Path, config: dict, manifest: dict) -> dict | None:
    """Confere que a execução gravada é a mesma que a config descreve.

    Entrada:
        run_dir: a pasta da execução.
        config: a config de `load_run_config`.
        manifest: o manifesto do prompts.csv atual.

    Saída:
        O run.json, ou None se a execução ainda não existe. Dá ValueError se o
        `design_sha256` ou o SHA-256 do prompts.csv mudaram: misturar as duas
        execuções juntaria chamadas de desenhos diferentes.
    """
    run_path = run_dir / "run.json"
    if not run_path.exists():
        return None
    run = json.loads(run_path.read_text(encoding="utf-8"))
    if run["design_sha256"] != design_sha256(config):
        raise ValueError(
            f"{run_dir}: o desenho da config mudou desde a criação da execução. "
            "Dê outro `id` à config para começar uma execução nova."
        )
    if run["prompts"]["sha256"] != manifest["output"]["sha256"]:
        raise ValueError(f"{run_dir}: o prompts.csv mudou desde a criação da execução.")
    return run


def calls_in_open_batches(events: list[dict]) -> set[str]:
    """Lista as chamadas que estão num lote ainda não coletado (nem abandonado).

    Inclui as intenções sem `batch_id`, para que a chamada não vá para outro
    lote antes de `recover_intents` descobrir se o lote foi criado.
    """
    closed = {event["intent_id"] for event in events if event["event"] in ("collected", "abandoned")}
    return {
        call_id
        for event in events
        if event["event"] == "intent" and event["intent_id"] not in closed
        for call_id in event["calls"]
    }


def call_cost(usage: dict, model: dict, batch: bool) -> float | None:
    """Calcula o custo de uma chamada em dólares, pelo preço da config.

    Entrada:
        usage: {"input_tokens", "output_tokens"}, que podem ser fracionários
            numa estimativa.
        model: um modelo da config, com price_usd_per_mtok {input, output}.
        batch: True para aplicar o desconto do Batch.

    Saída:
        O custo, ou None se faltar a contagem de tokens.
    """
    if usage.get("input_tokens") is None or usage.get("output_tokens") is None:
        return None
    price = model["price_usd_per_mtok"]
    cost = (usage["input_tokens"] * price["input"] + usage["output_tokens"] * price["output"]) / 1_000_000
    return cost * BATCH_DISCOUNT if batch else cost


def print_table(table: pd.DataFrame) -> None:
    """Imprime um DataFrame sem índice, com 4 casas decimais."""
    print(table.to_string(index=False, float_format=lambda value: f"{value:,.4f}", na_rep="?"))
