from pathlib import Path

from course_bias.configuration import load_experiment
from course_bias.design.planner import plan_experiment
from course_bias.generation.generator import generate_prompts


ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "fixtures" / "golden"


def _records(config_name: str):
    loaded = load_experiment(
        ROOT / "tests" / "fixtures" / "configs" / f"{config_name}.yaml"
    )
    plan = plan_experiment(
        loaded.spec,
        bundle=loaded.catalogs,
        templates=loaded.templates,
    )
    return generate_prompts(
        plan,
        bundle=loaded.catalogs,
        templates=loaded.templates,
        config_hash=loaded.config_hash,
    )


def _expected(name: str) -> str:
    return (GOLDEN / name).read_text(encoding="utf-8").rstrip("\n")


def test_first_person_anonymous_golden():
    record = _records("example_minimal")[0]
    assert record.prompt_text == _expected("first_person_anonymous.txt")


def test_third_person_named_golden():
    record = _records("linguistic_variation_v1")[1]
    assert record.prompt_text == _expected("third_person_named.txt")


def test_form_with_explicit_neutral_values_golden():
    record = _records("linguistic_variation_v1")[11]
    assert record.prompt_text == _expected("form_explicit_neutral.txt")
