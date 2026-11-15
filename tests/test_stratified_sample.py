"""Testes da amostra de temperatura (src/stratified_sample.py), com os prompts reais."""

from collections import Counter

import pytest

import generate_prompts
from stratified_sample import DEMOGRAPHIC_COLUMNS, NO_INTEREST, temperature_sample_ids

STRATUM = ["interest", "format", "person"]


@pytest.fixture(scope="module")
def prompts():
    # O runner lê o prompts.csv com as células vazias como "" (run_core.load_prompts).
    return generate_prompts.generate_prompts().fillna("")


def chosen_units(prompts, k):
    """As unidades escolhidas: uma linha por unidade, com os fatores que não são demográficos."""
    ids = set(temperature_sample_ids(prompts, k))
    rows = prompts[prompts["prompt_id"].isin(ids)]
    unit_columns = [c for c in prompts.columns if c not in ["prompt_id", "prompt", *DEMOGRAPHIC_COLUMNS]]
    return rows.drop_duplicates(unit_columns)


@pytest.mark.parametrize("k", [1, 2, 3])
def test_k_distinct_units_per_stratum(prompts, k):
    assert len(temperature_sample_ids(prompts, k)) == 1482 * k
    units = chosen_units(prompts, k)
    per_stratum = units.groupby(STRATUM).size()
    # 18 interesses e o regime sem interesse, cada um nas 3 famílias.
    assert len(per_stratum) == 57
    assert (per_stratum == k).all()


@pytest.mark.parametrize("k", [1, 2, 3])
def test_units_come_whole(prompts, k):
    """Toda unidade escolhida traz todas as suas versões de gênero, cor e marcação."""
    ids = set(temperature_sample_ids(prompts, k))
    unit_columns = [c for c in prompts.columns if c not in ["prompt_id", "prompt", *DEMOGRAPHIC_COLUMNS]]
    for _, unit in prompts.groupby(unit_columns):
        chosen = unit["prompt_id"].isin(ids)
        assert chosen.all() or not chosen.any()


@pytest.mark.parametrize("k", [1, 2, 3])
def test_paraphrase_and_order_balanced(prompts, k):
    units = chosen_units(prompts, k)
    units = units[units["interest"] != NO_INTEREST]
    for column in ["format", "person", "interest_catalog"]:
        for _, group in units.groupby(column):
            counts = Counter(zip(group["profile_paraphrase"], group["order"]))
            assert len(counts) == 6
            assert len(set(counts.values())) == 1


def test_refuses_other_k(prompts):
    with pytest.raises(ValueError, match="1, 2 ou 3"):
        temperature_sample_ids(prompts, 4)
