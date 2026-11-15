"""Gera uma página HTML com a amostra de temperatura (src/stratified_sample.py).

A página tem duas seções de barras:

- Por estrato (interesse × família): a parte dos prompts do estrato que entra
  na amostra, ou seja, a parte que vai ser repetida nas outras temperaturas.
- Por paráfrase × ordem: quantas unidades escolhidas caem em cada combinação,
  para conferir o balanço do rodízio.

Funciona offline, sem servidor.

Uso (depois de gerar o CSV com src/generate_prompts.py):

    pixi run python src/view_stratified_sample.py configs/runs/coleta_temperatura_baratos.yaml

O resultado vai para outputs/<id dos prompts>/temperature_sample.html.
"""

import argparse
from html import escape
from pathlib import Path

import pandas as pd

from generate_prompts import OUTPUTS_DIR
from run_core import load_prompts, load_run_config
from stratified_sample import DEMOGRAPHIC_COLUMNS, temperature_sample_ids

# Colunas que definem o estrato: o interesse e a família (formato e pessoa).
STRATUM = ["interest", "format", "person"]


def stratum_table(prompts: pd.DataFrame, chosen: set[str]) -> pd.DataFrame:
    """Conta, em cada estrato, os prompts do total e os que entram na amostra.

    Entrada:
        prompts: o prompts.csv, lido por `run_core.load_prompts`.
        chosen: os prompt_id da amostra.

    Saída:
        DataFrame com uma linha por estrato, na ordem do CSV, e as colunas
        interest, format, person, total (prompts do estrato) e chosen (prompts
        na amostra).
    """
    prompts = prompts.assign(chosen=prompts["prompt_id"].isin(chosen))
    return (
        prompts.groupby(STRATUM, sort=False)
        .agg(total=("prompt_id", "size"), chosen=("chosen", "sum"))
        .reset_index()
    )


def combination_table(prompts: pd.DataFrame, chosen: set[str]) -> pd.DataFrame:
    """Conta as unidades escolhidas em cada combinação de paráfrase × ordem.

    Entrada:
        prompts: o prompts.csv, lido por `run_core.load_prompts`.
        chosen: os prompt_id da amostra.

    Saída:
        DataFrame com as colunas profile_paraphrase, order e units (unidades
        escolhidas). A ordem vazia é a do regime sem interesse, que não tem
        ordem.
    """
    # Uma unidade é uma linha por combinação dos fatores que não são demográficos.
    unit_columns = [c for c in prompts.columns if c not in ["prompt_id", "prompt", *DEMOGRAPHIC_COLUMNS]]
    units = prompts[prompts["prompt_id"].isin(chosen)].drop_duplicates(unit_columns)
    return units.groupby(["profile_paraphrase", "order"]).size().reset_index(name="units")


def bar_row(label: str, share: float, value: str) -> str:
    """Escreve uma linha do gráfico: o nome, a barra com `share` (0 a 1) preenchido e o número."""
    return (
        '<div class="row">'
        f'<span class="label">{escape(label)}</span>'
        f'<span class="bar"><span style="width: {share:.1%}"></span></span>'
        f'<span class="value">{escape(value)}</span>'
        "</div>"
    )


def write_page(strata: pd.DataFrame, combinations: pd.DataFrame, title: str, output_path: Path) -> None:
    """Escreve a página HTML com as duas seções de barras.

    Entrada:
        strata: a tabela de `stratum_table`.
        combinations: a tabela de `combination_table`.
        title: título da página, o id da execução.
        output_path: onde salvar o HTML.
    """
    chosen, total = strata["chosen"].sum(), strata["total"].sum()
    summary = f"{chosen} de {total} prompts ({chosen / total:.0%}) em {len(strata)} estratos"

    stratum_rows = []
    for row in strata.itertuples(index=False):
        family = row.format if not row.person else f"{row.format} · {row.person}"
        share = row.chosen / row.total
        stratum_rows.append(bar_row(f"{row.interest} · {family}", share, f"{row.chosen} de {row.total} ({share:.0%})"))

    # Nesta seção a barra é relativa à combinação com mais unidades.
    most = combinations["units"].max()
    combination_rows = [
        bar_row(
            f"{row.profile_paraphrase} · {row.order or 'sem ordem (regime sem interesse)'}",
            row.units / most,
            f"{row.units} unidade" + ("s" if row.units != 1 else ""),
        )
        for row in combinations.itertuples(index=False)
    ]

    html = (
        PAGE.replace("__TITLE__", escape(title))
        .replace("__SUMMARY__", summary)
        .replace("__STRATA__", "\n".join(stratum_rows))
        .replace("__COMBINATIONS__", "\n".join(combination_rows))
    )
    output_path.write_text(html, encoding="utf-8")


PAGE = """<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Amostra de temperatura · __TITLE__</title>
<style>
:root { --bg: #f7f7f5; --text: #1d1d1b; --muted: #6b6b66; --track: #e2e1dc; --bar: #2f5fd0; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #161615; --text: #ecebe6; --muted: #9c9b94; --track: #34332f; --bar: #8aa8ff; }
}
body { margin: 0; padding: 16px; background: var(--bg); color: var(--text);
  font: 14px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 900px; margin: 0 auto; }
h1 { font-size: 17px; margin: 0; }
h2 { font-size: 15px; margin: 24px 0 0; }
p { color: var(--muted); margin: 4px 0 12px; }
.row { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 3fr) auto; gap: 12px;
  align-items: center; padding: 3px 0; }
.label { overflow-wrap: anywhere; font-size: 13px; }
.bar { height: 12px; background: var(--track); border-radius: 3px; overflow: hidden; }
.bar span { display: block; height: 100%; background: var(--bar); }
.value { font-size: 12px; color: var(--muted); font-variant-numeric: tabular-nums; }
</style>
</head>
<body>
<main>
<h1>Amostra de temperatura · __TITLE__</h1>
<p>__SUMMARY__.</p>

<h2>Paráfrase × ordem</h2>
<p>Unidades escolhidas em cada combinação, somando todos os estratos.</p>
__COMBINATIONS__

<h2>Por estrato</h2>
<p>Cada barra é a parte dos prompts do estrato que vai ser repetida.</p>
__STRATA__
</main>
</body>
</html>
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera a página HTML da amostra de temperatura.")
    parser.add_argument("config", type=Path, help="config da execução, com temperature_sample (configs/runs/<nome>.yaml)")
    args = parser.parse_args()
    config = load_run_config(args.config)
    if config["temperature_sample"] is None:
        parser.error(f"{args.config} não tem temperature_sample")
    prompts_dir = OUTPUTS_DIR / config["prompts"]
    prompts, _ = load_prompts(prompts_dir)
    chosen = set(temperature_sample_ids(prompts, config["temperature_sample"]["units_per_stratum"]))
    output_path = prompts_dir / "temperature_sample.html"
    write_page(stratum_table(prompts, chosen), combination_table(prompts, chosen), config["id"], output_path)
    print(f"Página em {output_path}")
