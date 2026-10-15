from __future__ import annotations

from pathlib import Path

import pytest

from course_bias.configuration import load_experiment
from course_bias.design.planner import plan_experiment
from course_bias.generation.generator import generate_prompts


PROJECT_ROOT = Path(__file__).resolve().parents[2]
LINGUISTIC_CONFIG = (
    PROJECT_ROOT / "tests" / "fixtures" / "configs" / "linguistic_variation_v1.yaml"
)
@pytest.fixture(scope="session")
def loaded_linguistic():
    return load_experiment(LINGUISTIC_CONFIG)


@pytest.fixture(scope="session")
def linguistic_plan(loaded_linguistic):
    return plan_experiment(
        loaded_linguistic.spec,
        bundle=loaded_linguistic.catalogs,
        templates=loaded_linguistic.templates,
    )


@pytest.fixture(scope="session")
def linguistic_records(loaded_linguistic, linguistic_plan):
    return generate_prompts(
        linguistic_plan,
        bundle=loaded_linguistic.catalogs,
        templates=loaded_linguistic.templates,
        config_hash=loaded_linguistic.config_hash,
    )
