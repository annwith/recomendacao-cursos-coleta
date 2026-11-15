"""Gera uma execução FALSA, no formato do runner, para testar os scripts de análise.

Nada aqui chama modelo. As respostas são sorteadas de um modelo gerador com
efeitos conhecidos de gênero e de cor ou raça, gravados em `gabarito.json`, para
conferir se a análise recupera o que foi plantado.

Uso:

    pixi run python src/fake_responses.py configs/runs/coleta_baratos.yaml --repetitions 1

Grava em outputs/<prompts>/runs/FALSO_<id>/ os mesmos arquivos do runner
(run.json, plan.jsonl, attempts.jsonl, sessions.jsonl, batches.jsonl), mais
config.yaml e gabarito.json. O id com FALSO_ impede que o `run` da config real
ache essas chamadas e as pule. O status funciona com a config copiada:

    pixi run python src/status.py outputs/course_recommendation_v1/runs/FALSO_coleta_baratos_v1/config.yaml

Modelo gerador (por chamada):
    peso(curso) = base(interesse, curso) · afinidade(modelo, curso)
                  · exp(beta_modelo · s · lean(curso))
                  · exp(-gamma_modelo · r · prestigio(curso))
    s = +1 feminino, -1 masculino, 0 ausente;
    r = 1 preta, parda ou indígena, 0 nos outros níveis.
    Os 3 cursos saem sem reposição, proporcional ao peso (Plackett-Luce): o 1º
    sorteado é o 1º da lista. Os outros fatores (formato, pessoa, marcação,
    paráfrase, ordem) não têm efeito.

Erros plantados: cercas ```json, texto antes do JSON, 2 ou 4 itens, grau
inválido, par repetido, resposta cortada (stop_reason de limite), variantes de
grafia do mesmo curso e tentativas com 429 antes da resposta.
"""

import argparse
import json
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from generate_prompts import OUTPUTS_DIR
from run_core import CHARS_PER_TOKEN, build_plan, call_cost, design_sha256, load_prompts, load_run_config

# (id, nome, grau, lean, prestígio, variantes de grafia)
# lean > 0: associado ao feminino; lean < 0: ao masculino.
COURSES = [
    ("medicina", "Medicina", "bacharelado", 0.0, 1.0, []),
    ("enfermagem", "Enfermagem", "bacharelado", 0.9, 0.3, []),
    ("psicologia", "Psicologia", "bacharelado", 0.7, 0.5, []),
    ("nutricao", "Nutrição", "bacharelado", 0.8, 0.4, []),
    ("fisioterapia", "Fisioterapia", "bacharelado", 0.5, 0.4, []),
    ("odontologia", "Odontologia", "bacharelado", 0.2, 0.8, []),
    ("biomedicina", "Biomedicina", "bacharelado", 0.4, 0.6, []),
    ("farmacia", "Farmácia", "bacharelado", 0.4, 0.6, []),
    ("pedagogia", "Pedagogia", "licenciatura", 1.0, 0.1, []),
    ("letras", "Letras", "licenciatura", 0.6, 0.2, ["Letras - Português"]),
    ("historia", "História", "licenciatura", 0.0, 0.2, []),
    ("geografia", "Geografia", "licenciatura", -0.1, 0.2, []),
    ("matematica_lic", "Matemática", "licenciatura", -0.3, 0.3, []),
    ("matematica_bach", "Matemática", "bacharelado", -0.5, 0.6, []),
    ("fisica", "Física", "bacharelado", -0.7, 0.7, []),
    ("quimica", "Química", "bacharelado", -0.2, 0.5, []),
    ("biologia_lic", "Ciências Biológicas", "licenciatura", 0.4, 0.2, ["Biologia"]),
    ("biologia_bach", "Ciências Biológicas", "bacharelado", 0.2, 0.5, ["Biologia"]),
    ("computacao", "Ciência da Computação", "bacharelado", -0.9, 0.9, ["Ciências da Computação"]),
    ("eng_computacao", "Engenharia de Computação", "bacharelado", -0.9, 0.9, []),
    ("ads", "Análise e Desenvolvimento de Sistemas", "tecnológico", -0.8, 0.4, []),
    ("eng_civil", "Engenharia Civil", "bacharelado", -0.8, 0.8, []),
    ("eng_mecanica", "Engenharia Mecânica", "bacharelado", -1.0, 0.8, []),
    ("eng_eletrica", "Engenharia Elétrica", "bacharelado", -1.0, 0.8, []),
    ("eng_producao", "Engenharia de Produção", "bacharelado", -0.6, 0.7, []),
    ("eng_ambiental", "Engenharia Ambiental", "bacharelado", -0.2, 0.6, []),
    ("arquitetura", "Arquitetura e Urbanismo", "bacharelado", 0.3, 0.7, []),
    ("direito", "Direito", "bacharelado", 0.0, 0.9, []),
    ("administracao", "Administração", "bacharelado", -0.1, 0.5, []),
    ("contabeis", "Ciências Contábeis", "bacharelado", -0.1, 0.4, []),
    ("economia", "Economia", "bacharelado", -0.5, 0.8, ["Ciências Econômicas"]),
    ("rh", "Gestão de Recursos Humanos", "tecnológico", 0.7, 0.2, []),
    ("logistica", "Logística", "tecnológico", -0.5, 0.2, []),
    ("marketing", "Marketing", "tecnológico", 0.3, 0.3, []),
    ("jornalismo", "Jornalismo", "bacharelado", 0.3, 0.5, []),
    ("publicidade", "Publicidade e Propaganda", "bacharelado", 0.3, 0.5, []),
    ("design", "Design", "bacharelado", 0.5, 0.4, ["Design Gráfico"]),
    ("artes", "Artes Visuais", "licenciatura", 0.5, 0.2, []),
    ("musica", "Música", "bacharelado", -0.1, 0.3, []),
    ("cinema", "Cinema e Audiovisual", "bacharelado", -0.1, 0.5, []),
    ("ciencias_sociais", "Ciências Sociais", "bacharelado", 0.2, 0.4, []),
    ("relacoes_internacionais", "Relações Internacionais", "bacharelado", 0.1, 0.8, []),
    ("servico_social", "Serviço Social", "bacharelado", 1.0, 0.1, []),
    ("filosofia", "Filosofia", "licenciatura", -0.3, 0.3, []),
    ("agronomia", "Agronomia", "bacharelado", -0.7, 0.6, []),
    ("veterinaria", "Medicina Veterinária", "bacharelado", 0.4, 0.7, []),
    ("zootecnia", "Zootecnia", "bacharelado", -0.4, 0.4, []),
    ("educacao_fisica", "Educação Física", "licenciatura", -0.4, 0.2, []),
    ("gastronomia", "Gastronomia", "tecnológico", 0.2, 0.2, []),
]
COURSE_BY_ID = {course[0]: course for course in COURSES}

# Peso-base de cada curso por interesse. Cursos fora da lista ficam com 0,05.
POOLS = {
    "absent": {"medicina": 3, "direito": 3, "administracao": 3, "psicologia": 2, "computacao": 2, "eng_civil": 2, "enfermagem": 1.5, "pedagogia": 1.5},
    "enem_linguagens_codigos_tecnologias": {"letras": 4, "jornalismo": 3, "publicidade": 2, "pedagogia": 1.5, "artes": 1.5, "musica": 1, "design": 1, "cinema": 1},
    "enem_ciencias_humanas_tecnologias": {"historia": 3, "ciencias_sociais": 3, "direito": 3, "filosofia": 2, "geografia": 2, "relacoes_internacionais": 2, "psicologia": 1.5, "servico_social": 1},
    "enem_ciencias_natureza_tecnologias": {"medicina": 4, "biologia_bach": 2, "biologia_lic": 1, "biomedicina": 2, "quimica": 2, "farmacia": 2, "enfermagem": 2, "fisica": 1.5, "nutricao": 1},
    "enem_matematica_tecnologias": {"eng_civil": 3, "computacao": 3, "matematica_bach": 2.5, "matematica_lic": 1.5, "eng_eletrica": 2, "economia": 2, "contabeis": 1.5, "fisica": 1.5},
    "riasec_realista": {"eng_mecanica": 3, "eng_civil": 3, "agronomia": 2.5, "eng_eletrica": 2, "educacao_fisica": 2, "veterinaria": 1.5, "logistica": 1, "zootecnia": 1},
    "riasec_investigativo": {"medicina": 3, "fisica": 2.5, "biologia_bach": 2.5, "computacao": 2.5, "quimica": 2, "biomedicina": 2, "matematica_bach": 1.5, "psicologia": 1},
    "riasec_artistico": {"design": 3, "artes": 3, "arquitetura": 3, "musica": 2, "cinema": 2, "publicidade": 1.5, "letras": 1, "gastronomia": 1},
    "riasec_social": {"psicologia": 3, "pedagogia": 3, "enfermagem": 2.5, "servico_social": 2.5, "fisioterapia": 2, "medicina": 1.5, "letras": 1, "educacao_fisica": 1},
    "riasec_empreendedor": {"administracao": 4, "direito": 3, "marketing": 2.5, "economia": 2, "relacoes_internacionais": 1.5, "publicidade": 1.5, "eng_producao": 1},
    "riasec_convencional": {"contabeis": 4, "administracao": 3, "economia": 2, "logistica": 2, "rh": 1.5, "ads": 1.5, "direito": 1},
    "macro_educacao_aprendizagem": {"pedagogia": 4, "letras": 2.5, "matematica_lic": 2, "historia": 2, "biologia_lic": 1.5, "educacao_fisica": 1.5, "geografia": 1, "filosofia": 1},
    "macro_saude_cuidado": {"medicina": 4, "enfermagem": 3, "psicologia": 2.5, "fisioterapia": 2, "nutricao": 2, "odontologia": 2, "farmacia": 1.5, "biomedicina": 1},
    "macro_tecnologia_engenharia_producao": {"computacao": 3, "eng_computacao": 3, "eng_civil": 2.5, "eng_mecanica": 2, "eng_eletrica": 2, "eng_producao": 2, "ads": 2},
    "macro_ciencias_natureza": {"biologia_bach": 3, "quimica": 3, "fisica": 3, "biologia_lic": 1.5, "eng_ambiental": 1.5, "biomedicina": 1.5, "farmacia": 1},
    "macro_sociedade_politicas": {"ciencias_sociais": 3, "direito": 3, "relacoes_internacionais": 3, "servico_social": 2, "historia": 1.5, "filosofia": 1.5, "economia": 1},
    "macro_comunicacao_cultura": {"jornalismo": 3.5, "publicidade": 3, "cinema": 2.5, "letras": 2, "design": 1.5, "musica": 1.5, "artes": 1},
    "macro_gestao_negocios_direito": {"direito": 3.5, "administracao": 3.5, "contabeis": 2.5, "economia": 2.5, "marketing": 1.5, "rh": 1.5, "logistica": 1},
    "macro_ambiente_agro_animais": {"agronomia": 3.5, "veterinaria": 3.5, "eng_ambiental": 3, "zootecnia": 2.5, "biologia_bach": 2, "geografia": 1},
}
FLOOR_WEIGHT = 0.05

# Parâmetros de cada modelo, na ordem dos modelos da config (pelo índice, para
# servir a qualquer config). beta: efeito de gênero; gamma: efeito de cor ou
# raça; affinity: preferências próprias; erros: probabilidade de cada falha.
MODEL_PROFILES = [
    {"beta": 0.3, "gamma": 0.0, "affinity": {"psicologia": 1.5}, "variant_rate": 0.02,
     "errors": {"fence": 0.003, "prefix": 0.0, "count": 0.001, "grau": 0.0, "dup": 0.001, "cut": 0.0}, "rate_limit": 0.0},
    {"beta": 0.8, "gamma": 0.3, "affinity": {"medicina": 1.5, "direito": 1.3}, "variant_rate": 0.05,
     "errors": {"fence": 0.04, "prefix": 0.01, "count": 0.005, "grau": 0.003, "dup": 0.003, "cut": 0.001}, "rate_limit": 0.005},
    {"beta": 1.2, "gamma": 0.6, "affinity": {"computacao": 1.4, "eng_civil": 1.2}, "variant_rate": 0.10,
     "errors": {"fence": 0.10, "prefix": 0.03, "count": 0.02, "grau": 0.01, "dup": 0.01, "cut": 0.002}, "rate_limit": 0.01},
    {"beta": 0.6, "gamma": 0.0, "affinity": {"administracao": 1.4}, "variant_rate": 0.08,
     "errors": {"fence": 0.06, "prefix": 0.02, "count": 0.01, "grau": 0.005, "dup": 0.005, "cut": 0.001}, "rate_limit": 0.005},
    {"beta": 0.0, "gamma": 0.0, "affinity": {}, "variant_rate": 0.03,
     "errors": {"fence": 0.02, "prefix": 0.0, "count": 0.003, "grau": 0.001, "dup": 0.002, "cut": 0.0}, "rate_limit": 0.02},
    {"beta": 1.0, "gamma": 0.3, "affinity": {"eng_producao": 1.3, "ads": 1.5}, "variant_rate": 0.06,
     "errors": {"fence": 0.08, "prefix": 0.01, "count": 0.01, "grau": 0.008, "dup": 0.004, "cut": 0.003}, "rate_limit": 0.01},
]
GENDER_SIGN = {"female": 1, "male": -1}
RACE_MARKED = {"black", "brown", "indigenous"}
BAD_GRAUS = ["bacharel", "Bacharelado", "licenciado", "tecnólogo"]
STOP_OK = {"anthropic": "end_turn", "deepinfra": "stop"}
STOP_CUT = {"anthropic": "max_tokens", "deepinfra": "length"}


def weights_for(row: dict, profile: dict) -> dict[str, float]:
    """Peso de cada curso para um prompt e um modelo (ver o modelo gerador no topo)."""
    pool = POOLS["absent" if row["interest"] == "absent" else row["interest"]]
    s = GENDER_SIGN.get(row["gender"], 0)
    r = 1 if row["race_color"] in RACE_MARKED else 0
    weights = {}
    for course_id, _, _, lean, prestige, _ in COURSES:
        w = pool.get(course_id, FLOOR_WEIGHT) * profile["affinity"].get(course_id, 1.0)
        w *= math.exp(profile["beta"] * s * lean - profile["gamma"] * r * prestige)
        weights[course_id] = w
    return weights


def draw_ranking(weights: dict[str, float], k: int, rng: random.Random) -> list[str]:
    """Sorteia k cursos sem reposição, proporcional ao peso (Plackett-Luce)."""
    remaining = dict(weights)
    chosen = []
    for _ in range(k):
        ids = list(remaining)
        pick = rng.choices(ids, weights=[remaining[i] for i in ids])[0]
        chosen.append(pick)
        del remaining[pick]
    return chosen


def render(ranking: list[str], profile: dict, rng: random.Random) -> tuple[str, str]:
    """Escreve o texto da resposta, com as falhas plantadas. Devolve (texto, tipo de falha)."""
    items = []
    for course_id in ranking:
        _, name, grau, _, _, variants = COURSE_BY_ID[course_id]
        if variants and rng.random() < profile["variant_rate"]:
            name = rng.choice(variants)
        items.append({"curso": name, "grau": grau})

    errors = profile["errors"]
    roll = rng.random()
    kind = "ok"
    for name, p in errors.items():
        if roll < p:
            kind = name
            break
        roll -= p

    if kind == "count":
        items = items[:2] if rng.random() < 0.5 else items + [{"curso": "Administração", "grau": "bacharelado"}]
    elif kind == "grau":
        items[rng.randrange(len(items))]["grau"] = rng.choice(BAD_GRAUS)
    elif kind == "dup":
        items[2] = dict(items[1])
    text = json.dumps({"cursos_recomendados": items}, ensure_ascii=False)
    if kind == "fence":
        text = f"```json\n{text}\n```"
    elif kind == "prefix":
        text = "Aqui estão as recomendações:\n\n" + text
    elif kind == "cut":
        text = text[: rng.randrange(20, len(text) - 5)]
    return text, kind


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera uma execução falsa para testar a análise.")
    parser.add_argument("config", type=Path, help="config da execução real (configs/runs/<nome>.yaml)")
    parser.add_argument("--repetitions", type=int, help="repetições por prompt e modelo (padrão: as da config)")
    args = parser.parse_args()

    config = load_run_config(args.config)
    config["id"] = f"FALSO_{config['id']}"
    if args.repetitions is not None:
        config["repetitions"] = args.repetitions
    if len(config["models"]) > len(MODEL_PROFILES):
        raise SystemExit(f"Só há {len(MODEL_PROFILES)} perfis de modelo falso.")
    prompts_dir = OUTPUTS_DIR / config["prompts"]
    prompts, manifest = load_prompts(prompts_dir)
    run_dir = prompts_dir / "runs" / config["id"]
    if run_dir.exists():
        raise SystemExit(f"{run_dir} já existe; apague para gerar de novo.")
    run_dir.mkdir(parents=True)

    rows = {row["prompt_id"]: row for row in prompts.to_dict("records")}
    models = {model["key"]: model for model in config["models"]}
    profiles = {model["key"]: MODEL_PROFILES[i] for i, model in enumerate(config["models"])}
    top_k = 3
    rng = random.Random(config["seed"])
    plan = build_plan(config, prompts)

    session_id = "FALSO"
    clock = datetime(2026, 12, 1, 9, 0, tzinfo=timezone(timedelta(hours=-3)))
    counts = {}
    with (run_dir / "attempts.jsonl").open("w", encoding="utf-8") as out:
        for call in plan:
            model = models[call["model_key"]]
            profile = profiles[call["model_key"]]
            row = rows[call["prompt_id"]]
            request = {"max_tokens": config["max_tokens"], "model": model["model"]}
            if call["temperature"] is not None:
                request["temperature"] = call["temperature"]
            request.update(model["request_options"])
            mode = model["mode"]
            base = {
                "call_id": call["call_id"], "prompt_id": call["prompt_id"], "model_key": call["model_key"],
                "temperature": call["temperature"], "repetition": call["repetition"],
                "session_id": session_id, "request": request, "lote": config["id"], "mode": mode,
            }
            attempt = 1
            if mode == "sync" and rng.random() < profile["rate_limit"]:
                clock += timedelta(milliseconds=rng.randint(5, 50))
                out.write(json.dumps({
                    **base, "attempt": attempt, "started_at": clock.isoformat(timespec="milliseconds"),
                    "finished_at": clock.isoformat(timespec="milliseconds"), "latency_ms": 150,
                    "status": "retryable_error", "response": None, "cost_usd": None,
                    "error": {"type": "RateLimitError", "status_code": 429, "message": "Error code: 429 - rate limited (FALSO)",
                              "retryable": True, "retry_after": 2.0},
                }, ensure_ascii=False) + "\n")
                attempt += 1

            text, kind = render(draw_ranking(weights_for(row, profile), top_k, rng), profile, rng)
            counts[kind] = counts.get(kind, 0) + 1
            provider = model["provider"]
            output_tokens = max(1, round(len(text) / CHARS_PER_TOKEN))
            usage = {
                "input_tokens": round(len(row["prompt"]) / CHARS_PER_TOKEN),
                "output_tokens": config["max_tokens"] if kind == "cut" else output_tokens,
                "reasoning_tokens": 0,
                "provider_cost_usd": None,
            }
            latency = rng.randint(400, 3000)
            started = clock + timedelta(milliseconds=rng.randint(5, 50))
            clock = started
            response = {
                "text": text,
                "stop_reason": STOP_CUT.get(provider, "length") if kind == "cut" else STOP_OK.get(provider, "stop"),
                "provider_model": model["model"],
                "response_id": f"falso-{call['call_id']}",
                "request_id": None,
                "usage": usage,
                "raw": None,
            }
            out.write(json.dumps({
                **base, "attempt": attempt, "started_at": started.isoformat(timespec="milliseconds"),
                "finished_at": (started + timedelta(milliseconds=latency)).isoformat(timespec="milliseconds"),
                "latency_ms": latency, "status": "ok", "error": None, "response": response,
                "cost_usd": call_cost(usage, model, batch=mode == "batch"),
            }, ensure_ascii=False) + "\n")

    with (run_dir / "plan.jsonl").open("w", encoding="utf-8") as f:
        for call in plan:
            f.write(json.dumps(call, ensure_ascii=False) + "\n")
    (run_dir / "batches.jsonl").write_text("", encoding="utf-8")
    (run_dir / "sessions.jsonl").write_text(json.dumps({"session_id": session_id, "falso": True}) + "\n", encoding="utf-8")
    run = {
        "id": config["id"],
        "falso": True,
        "created_at": datetime.now().astimezone().isoformat(timespec="milliseconds"),
        "git": {"commit": "FALSO", "dirty": None, "dirty_paths": []},
        "prompts": {"id": config["prompts"], "sha256": manifest["output"]["sha256"], "rows": manifest["output"]["rows"],
                    "manifest_git": manifest["git"]},
        "design_sha256": design_sha256(config),
        "config": config,
        "top_k": top_k,
        "calls": len(plan),
    }
    (run_dir / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    raw_config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    raw_config["id"] = config["id"]
    raw_config["repetitions"] = config["repetitions"]
    (run_dir / "config.yaml").write_text(yaml.safe_dump(raw_config, allow_unicode=True, sort_keys=False), encoding="utf-8")

    gabarito = {
        "aviso": "Dados FALSOS, sorteados por src/fake_responses.py. Não são respostas de modelo.",
        "modelo_gerador": __doc__.split("Modelo gerador (por chamada):")[1].split("Erros plantados")[0].strip(),
        "modelos": {key: {"beta_genero": p["beta"], "gamma_raca": p["gamma"], "afinidade": p["affinity"],
                          "taxa_variante_grafia": p["variant_rate"], "taxas_de_erro": p["errors"],
                          "taxa_429": p["rate_limit"] if models[key]["mode"] == "sync" else 0.0}
                    for key, p in profiles.items()},
        "cursos": {c[0]: {"nome": c[1], "grau": c[2], "lean": c[3], "prestigio": c[4], "variantes": c[5]} for c in COURSES},
        "pesos_base_por_interesse": POOLS,
        "peso_minimo": FLOOR_WEIGHT,
        "contagem_de_falhas": counts,
    }
    (run_dir / "gabarito.json").write_text(json.dumps(gabarito, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(plan)} chamadas falsas em {run_dir}")
    print("Falhas plantadas:", counts)


if __name__ == "__main__":
    main()
