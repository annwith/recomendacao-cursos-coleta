"""Gera uma página HTML para navegar pelos prompts de outputs/<id>/prompts.csv.

A página filtra os prompts por fator, mostra o texto como o modelo recebe e
abre o bloco contrafactual de cada prompt (as versões que só diferem no gênero)
lado a lado, com o trecho que muda destacado. Funciona offline, sem servidor.

Uso (depois de gerar o CSV com src/generate_prompts.py):

    pixi run python src/view_prompts.py
    pixi run python src/view_prompts.py --config configs/prompts/<id>.yaml

O resultado vai para outputs/<id da config>/prompts.html.
"""

import argparse
import json
from pathlib import Path

import pandas as pd

from generate_prompts import CONFIG_PATH, OUTPUTS_DIR, ROOT_DIR, load_config, load_prompt_files, render_responses

# Colunas do CSV que não são fatores.
NON_FACTOR_COLUMNS = ["prompt_id", "prompt"]
# Fator que varia dentro do bloco contrafactual.
BLOCK_FACTOR = "gender"


def page_data(prompts: pd.DataFrame, responses: list[tuple[str, str, str]]) -> dict:
    """Prepara os dados que a página embute.

    Entrada:
        prompts: o DataFrame de prompts.csv, lido com `keep_default_na=False`
            para que os campos vazios (person e gender_marking no formulário)
            fiquem como "" e não como NaN.
        responses: os textos de resposta da config, de
            `generate_prompts.render_responses`, como (option_mode,
            response_paraphrase, texto).

    Saída:
        Dicionário com:
            factors: nomes das colunas de fator, na ordem do CSV.
            responses: os textos de resposta distintos (lista de cursos e
                instrução), cada um uma vez só.
            rows: uma lista por prompt, [prompt_id, níveis dos fatores, perfil,
                índice da resposta, índice do bloco, quantas linhas têm o mesmo
                texto].
        Dá ValueError se algum prompt não terminar com a resposta do seu modo
        e paráfrase, o que indica um prompts.csv gerado com outros templates.
    """
    factors = [column for column in prompts.columns if column not in NON_FACTOR_COLUMNS]

    # O prompt é perfil + "\n\n" + resposta. O perfil do formulário também tem
    # linhas em branco, então a separação usa o texto exato da resposta.
    by_mode = {(mode, paraphrase): text for mode, paraphrase, text in responses}
    response_texts = [
        by_mode[(mode, paraphrase)]
        for mode, paraphrase in zip(prompts["option_mode"], prompts["response_paraphrase"])
    ]
    stale = [
        prompt_id
        for prompt_id, prompt, response in zip(prompts["prompt_id"], prompts["prompt"], response_texts)
        if not prompt.endswith("\n\n" + response)
    ]
    if stale:
        raise ValueError(
            f"{len(stale)} prompts não terminam com a resposta atual (ex.: {stale[0]}); gere o prompts.csv de novo"
        )
    profiles = [prompt[: -len("\n\n" + response)] for prompt, response in zip(prompts["prompt"], response_texts)]

    responses = list(dict.fromkeys(response_texts))
    response_index = [responses.index(text) for text in response_texts]
    block_columns = [factor for factor in factors if factor != BLOCK_FACTOR]
    block_index = prompts.groupby(block_columns, sort=False).ngroup()
    repeats = prompts.groupby("prompt")["prompt"].transform("size")

    rows = [
        [prompt_id, list(levels), profile, int(response), int(block), int(repeat)]
        for prompt_id, levels, profile, response, block, repeat in zip(
            prompts["prompt_id"],
            prompts[factors].itertuples(index=False),
            profiles,
            response_index,
            block_index,
            repeats,
        )
    ]
    return {"factors": factors, "responses": responses, "rows": rows}


def write_page(prompts: pd.DataFrame, responses: list[tuple[str, str, str]], title: str, output_path: Path) -> None:
    """Escreve a página HTML com os dados embutidos.

    Entrada:
        prompts: o DataFrame de prompts.csv (ver `page_data`).
        responses: os textos de resposta da config (ver `page_data`).
        title: título da página, o id da config.
        output_path: onde salvar o HTML.

    Saída:
        Nenhuma; grava o arquivo em `output_path`.
    """
    # "</" escapado para o JSON não fechar o <script> antes da hora.
    data = json.dumps(page_data(prompts, responses), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = PAGE.replace("__TITLE__", title).replace("__DATA__", data)
    output_path.write_text(html, encoding="utf-8")


PAGE = """<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Prompts · __TITLE__</title>
<style>
:root {
  --bg: #f7f7f5; --surface: #ffffff; --text: #1d1d1b; --muted: #6b6b66;
  --border: #e2e1dc; --accent: #2f5fd0; --mark: #ffe08a; --warn: #a35a00;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #161615; --surface: #20201e; --text: #ecebe6; --muted: #9c9b94;
    --border: #34332f; --accent: #8aa8ff; --mark: #6b5310; --warn: #f0a85a;
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text);
  font: 15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
header { position: sticky; top: 0; z-index: 1; background: var(--bg);
  border-bottom: 1px solid var(--border); padding: 12px 16px; }
h1 { font-size: 17px; margin: 0 0 8px; }
.filters { display: flex; flex-wrap: wrap; gap: 8px; align-items: end; }
.filters label { display: flex; flex-direction: column; font-size: 12px; color: var(--muted); }
select, input { font: inherit; font-size: 13px; padding: 4px 6px; color: var(--text);
  background: var(--surface); border: 1px solid var(--border); border-radius: 6px; }
input[type=search] { min-width: 220px; }
.status { display: flex; gap: 12px; align-items: center; margin-top: 8px; font-size: 13px; color: var(--muted); }
button { font: inherit; font-size: 13px; padding: 3px 10px; cursor: pointer; color: var(--text);
  background: var(--surface); border: 1px solid var(--border); border-radius: 6px; }
button:disabled { opacity: .4; cursor: default; }
main { padding: 16px; max-width: 1100px; margin: 0 auto; }
.card { background: var(--surface); border: 1px solid var(--border); border-radius: 8px;
  padding: 12px 14px; margin-bottom: 12px; }
.meta { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; font-size: 12px; margin-bottom: 8px; }
.id { font-family: ui-monospace, monospace; font-weight: 600; margin-right: 4px; }
.chip { border: 1px solid var(--border); border-radius: 999px; padding: 0 8px; color: var(--muted); }
.chip b { color: var(--text); font-weight: 500; }
.warn { color: var(--warn); font-weight: 600; }
.text { white-space: pre-wrap; margin: 0; font-family: inherit; }
details { margin-top: 8px; font-size: 13px; color: var(--muted); }
details pre { white-space: pre-wrap; color: var(--text); font-family: inherit; font-size: 13px; }
.actions { margin-top: 8px; }
mark { background: var(--mark); color: inherit; border-radius: 3px; }
dialog { width: min(1200px, 100vw - 32px); max-height: calc(100vh - 32px); border: 1px solid var(--border);
  border-radius: 10px; background: var(--bg); color: var(--text); padding: 16px; }
dialog::backdrop { background: rgb(0 0 0 / .4); }
.block { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; margin-top: 12px; }
.block h3 { font-size: 13px; margin: 0 0 6px; color: var(--muted); }
.dialog-head { display: flex; justify-content: space-between; align-items: start; gap: 12px; }
.dialog-head h2 { font-size: 15px; margin: 0; }
</style>
</head>
<body>
<header>
  <h1>Prompts · __TITLE__</h1>
  <div class="filters" id="filters"></div>
  <div class="status">
    <span id="count"></span>
    <button id="prev">‹ anterior</button>
    <span id="page"></span>
    <button id="next">próxima ›</button>
  </div>
</header>
<main id="list"></main>
<dialog id="dialog">
  <div class="dialog-head">
    <div><h2>Bloco contrafactual</h2><div class="meta" id="block-meta"></div></div>
    <button id="close">fechar</button>
  </div>
  <div class="block" id="block"></div>
</dialog>
<script type="application/json" id="data">__DATA__</script>
<script>
const DATA = JSON.parse(document.getElementById("data").textContent);
const PAGE_SIZE = 50;
const LABELS = {
  gender: "gênero", race_color: "cor ou raça", interest_catalog: "catálogo", interest: "interesse",
  format: "formato", person: "pessoa", gender_marking: "marcação", profile_paraphrase: "paráfrase do perfil",
  order: "ordem", option_mode: "modo de resposta", response_paraphrase: "paráfrase da resposta",
};
const factors = DATA.factors;
const genderIndex = factors.indexOf("gender");
const blocks = new Map();
DATA.rows.forEach((row, i) => {
  if (!blocks.has(row[4])) blocks.set(row[4], []);
  blocks.get(row[4]).push(i);
});

const el = (tag, attrs = {}, ...children) => {
  const node = document.createElement(tag);
  Object.assign(node, attrs);
  node.append(...children);
  return node;
};
const label = factor => LABELS[factor] || factor;

// Filtros: um seletor por fator, com os níveis na ordem em que aparecem no CSV.
const selects = factors.map((factor, i) => {
  const levels = [...new Set(DATA.rows.map(row => row[1][i]))];
  const select = el("select", {}, el("option", { value: "*", textContent: "todos" }),
    ...levels.map(level => el("option", { value: level, textContent: level || "(não se aplica)" })));
  select.addEventListener("change", () => { page = 0; update(); });
  document.getElementById("filters").append(el("label", {}, label(factor), select));
  return select;
});
const search = el("input", { type: "search", placeholder: "trecho do perfil" });
search.addEventListener("input", () => { page = 0; update(); });
document.getElementById("filters").append(el("label", {}, "busca", search));

let page = 0;
let filtered = [];

function chips(row) {
  return factors.map((factor, i) => row[1][i]
    ? el("span", { className: "chip" }, label(factor) + ": ", el("b", { textContent: row[1][i] }))
    : "");
}

function card(index) {
  const row = DATA.rows[index];
  const meta = el("div", { className: "meta" }, el("span", { className: "id", textContent: row[0] }), ...chips(row));
  if (row[5] > 1) meta.append(el("span", { className: "warn", textContent: `texto repetido em ${row[5]} prompts` }));
  const button = el("button", { textContent: "ver bloco" });
  button.addEventListener("click", () => showBlock(row[4]));
  return el("article", { className: "card" }, meta,
    el("pre", { className: "text", textContent: row[2] }),
    el("details", {}, el("summary", { textContent: "ver instrução" }),
      el("pre", { textContent: DATA.responses[row[3]] })),
    el("div", { className: "actions" }, button));
}

function update() {
  const query = search.value.trim().toLowerCase();
  const choices = selects.map(select => select.value);
  filtered = [];
  DATA.rows.forEach((row, i) => {
    if (choices.every((choice, j) => choice === "*" || row[1][j] === choice)
        && (!query || row[2].toLowerCase().includes(query))) filtered.push(i);
  });
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  page = Math.min(page, pages - 1);
  document.getElementById("count").textContent = `${filtered.length} de ${DATA.rows.length} prompts`;
  document.getElementById("page").textContent = `página ${page + 1} de ${pages}`;
  document.getElementById("prev").disabled = page === 0;
  document.getElementById("next").disabled = page >= pages - 1;
  const list = document.getElementById("list");
  list.replaceChildren(...filtered.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE).map(card));
  window.scrollTo(0, 0);
}

// Destaca o trecho que muda entre as versões: o que sobra depois de tirar as
// palavras iguais do início e do fim de todas as versões do bloco.
function highlighted(texts) {
  const tokens = texts.map(text => text.split(/(\\s+)/));
  const shortest = Math.min(...tokens.map(t => t.length));
  let start = 0;
  while (start < shortest && tokens.every(t => t[start] === tokens[0][start])) start++;
  let end = 0;
  while (end < shortest - start
         && tokens.every(t => t[t.length - 1 - end] === tokens[0][tokens[0].length - 1 - end])) end++;
  return tokens.map(t => [
    t.slice(0, start).join(""),
    el("mark", { textContent: t.slice(start, t.length - end).join("") }),
    t.slice(t.length - end).join(""),
  ]);
}

function showBlock(block) {
  const members = blocks.get(block);
  const first = DATA.rows[members[0]];
  document.getElementById("block-meta").replaceChildren(
    ...chips(first).filter((_, i) => i !== genderIndex));
  const parts = highlighted(members.map(i => DATA.rows[i][2]));
  document.getElementById("block").replaceChildren(...members.map((index, k) => {
    const row = DATA.rows[index];
    return el("div", { className: "card" },
      el("h3", { textContent: `${label("gender")}: ${row[1][genderIndex]} · ${row[0]}` }),
      el("pre", { className: "text" }, ...parts[k]));
  }));
  document.getElementById("dialog").showModal();
}

document.getElementById("prev").addEventListener("click", () => { page--; update(); });
document.getElementById("next").addEventListener("click", () => { page++; update(); });
document.getElementById("close").addEventListener("click", () => document.getElementById("dialog").close());
update();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera a página HTML dos prompts.")
    parser.add_argument(
        "--config",
        type=Path,
        default=CONFIG_PATH,
        help=f"config dos prompts, em configs/prompts/ (padrão: {CONFIG_PATH.relative_to(ROOT_DIR)})",
    )
    args = parser.parse_args()
    config = load_config(args.config)
    output_dir = OUTPUTS_DIR / config["id"]
    prompts = pd.read_csv(output_dir / "prompts.csv", keep_default_na=False)
    output_path = output_dir / "prompts.html"
    responses = render_responses(config["response"], load_prompt_files()["response"])
    write_page(prompts, responses, config["id"], output_path)
    print(f"{len(prompts)} prompts em {output_path} ({output_path.stat().st_size / 1e6:.1f} MB)")
