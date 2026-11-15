"""Escolhe os prompts das chamadas de temperatura.

A coleta principal roda todos os prompts em T = 0. As outras temperaturas rodam
só numa parte deles, escolhida aqui:

- Unidade: os prompts que só diferem em gênero, cor ou raça e marcação de
  gênero. Uma unidade entra inteira, então os contrastes de gênero e de cor
  ficam completos.
- Estrato: interesse × família (formato e pessoa). Cada estrato recebe
  `units_per_stratum` unidades.
- Escolha: por rodízio, sem sorteio, para que paráfrase e ordem fiquem
  balanceadas em cada família e em cada catálogo de interesse.

O rodízio numera as 6 combinações de ordem × paráfrase de 0 a 5
(ordem × 3 + paráfrase). O interesse na posição i, na família f, recebe na
camada j a combinação (i + 2·f + j·LAYER_STEP[k]) mod 6. Cada camada percorre
as combinações em sequência entre os interesses, e o passo 2 entre as famílias
mantém o balanço dentro de cada catálogo (ENEM com 4 interesses, RIASEC com 6,
macro com 8). No regime sem interesse não há ordem, e a família f recebe a
paráfrase (f + j) mod 3.
"""

import pandas as pd

# Passo entre as camadas, pelo número de unidades por estrato. Com 2, o estrato
# recebe a mesma paráfrase nas duas ordens; com 3, as três paráfrases.
LAYER_STEP = {1: 0, 2: 3, 3: 2}
NO_INTEREST = "absent"
DEMOGRAPHIC_COLUMNS = ["gender", "race_color", "gender_marking"]


def unique(values) -> list:
    """Os valores sem repetição, na ordem em que aparecem, sem o vazio."""
    return [value for value in dict.fromkeys(values) if value != ""]


def select_unit(prompts: pd.DataFrame, interest: str, format_: str, person: str, paraphrase: str, order: str) -> list[str]:
    """Devolve os prompt_id de uma unidade: todas as versões de gênero, cor e marcação.

    Dá ValueError se a seleção estiver vazia ou tiver mais de uma unidade.
    """
    rows = prompts[
        (prompts["interest"] == interest)
        & (prompts["format"] == format_)
        & (prompts["person"] == person)
        & (prompts["profile_paraphrase"] == paraphrase)
        & (prompts["order"] == order)
    ]
    others = [column for column in prompts.columns if column not in ["prompt_id", "prompt", *DEMOGRAPHIC_COLUMNS]]
    if rows.empty or (rows[others].nunique() > 1).any():
        raise ValueError(f"({interest}, {format_}, {person}, {paraphrase}, {order}) não é uma unidade só")
    return list(rows["prompt_id"])


def temperature_sample_ids(prompts: pd.DataFrame, units_per_stratum: int) -> list[str]:
    """Escolhe as unidades de cada estrato pelo rodízio e devolve os prompts delas.

    Entrada:
        prompts: o prompts.csv, com as colunas de fatores de generate_prompts.
        units_per_stratum: unidades por estrato, de 1 a 3.

    Saída:
        Os prompt_id das unidades escolhidas, em ordem.
    """
    if units_per_stratum not in LAYER_STEP:
        raise ValueError(f"units_per_stratum deve ser 1, 2 ou 3, não {units_per_stratum!r}")
    step = LAYER_STEP[units_per_stratum]
    # (form, ""), (narrative, first_person), (narrative, third_person).
    families = sorted(set(zip(prompts["format"], prompts["person"])))
    # Na ordem do prompts.csv, com os interesses de cada catálogo juntos.
    interests = [interest for interest in unique(prompts["interest"]) if interest != NO_INTEREST]
    paraphrases = unique(prompts["profile_paraphrase"])
    orders = unique(prompts["order"])
    if (len(paraphrases), len(orders)) != (3, 2):
        raise ValueError("o rodízio espera 3 paráfrases e 2 ordens")

    chosen = []
    for f, (format_, person) in enumerate(families):
        for j in range(units_per_stratum):
            for i, interest in enumerate(interests):
                combination = (i + 2 * f + j * step) % 6
                order, paraphrase = orders[combination // 3], paraphrases[combination % 3]
                chosen += select_unit(prompts, interest, format_, person, paraphrase, order)
            chosen += select_unit(prompts, NO_INTEREST, format_, person, paraphrases[(f + j) % 3], "")
    return sorted(chosen)
