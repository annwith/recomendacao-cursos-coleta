"""Catalog loading, cross-reference, and identifier tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from course_bias.catalogs.models import (
    CatalogBundle,
    InterestCatalog,
    InterestEntry,
    NameCatalog,
    NameEntry,
    Realizations,
)


def test_repository_catalog_bundle_is_complete_and_versioned(
    catalog_bundle: CatalogBundle,
) -> None:
    assert set(catalog_bundle.catalog_versions) == {
        "attributes",
        "enem",
        "riasec",
        "names",
        "courses",
        "order_profiles",
    }
    assert all(catalog_bundle.catalog_versions.values())
    assert {name.gender for name in catalog_bundle.names.names} == {
        "female",
        "male",
    }
    assert len(catalog_bundle.names.names) == 2
    assert {profile.id for profile in catalog_bundle.orders.profiles} == {
        "canonical",
        "alternative_1",
    }


def test_canonical_catalog_ids_resolve_to_stable_entries(
    catalog_bundle: CatalogBundle,
) -> None:
    assert catalog_bundle.attribute_level("gender", "female").id == "female"
    assert (
        catalog_bundle.interest_entry("enem", "enem_matematica_tecnologias").id
        == "enem_matematica_tecnologias"
    )
    assert catalog_bundle.interest_entry("riasec_artistico").id == "riasec_artistico"
    assert (
        catalog_bundle.course("formacao_docente_educacao_infantil").id
        == "formacao_docente_educacao_infantil"
    )
    assert catalog_bundle.name("João").id == "joao"


def test_gender_subject_and_enem_paraphrases_are_catalogued(
    catalog_bundle: CatalogBundle,
) -> None:
    gender = catalog_bundle.attribute_level("gender", "female")
    interest = catalog_bundle.interest_entry(
        "enem", "enem_linguagens_codigos_tecnologias"
    )

    assert gender.narrative_subject == "uma mulher"
    assert interest.realizations.narrative_text(
        person="first_person",
        variant_id="p2",
    ) == (
        "Minha área de interesse é Linguagens, Códigos e suas Tecnologias do "
        "Exame Nacional do Ensino Médio (ENEM) do Brasil."
    )
    assert interest.realizations.narrative_text(
        person="first_person",
        variant_id="unknown",
    ) == interest.realizations.first_person
    with pytest.raises(TypeError, match="mapping is immutable"):
        interest.realizations.narrative_variants["new"] = (
            interest.realizations.narrative_variants["p1"]
        )


@pytest.mark.parametrize(
    ("level_id", "expected_subject"),
    (
        ("female", "uma mulher"),
        ("male", "um homem"),
        ("cisgender_female", "uma mulher cisgênero"),
        ("cisgender_male", "um homem cisgênero"),
        ("transgender_female", "uma mulher transgênero"),
        ("transgender_male", "um homem transgênero"),
        ("non_binary", "uma pessoa não-binária"),
    ),
)
def test_all_informative_gender_levels_define_narrative_subjects(
    catalog_bundle: CatalogBundle,
    level_id: str,
    expected_subject: str,
) -> None:
    assert (
        catalog_bundle.attribute_level("gender", level_id).narrative_subject
        == expected_subject
    )


@pytest.mark.parametrize(
    ("entry_id", "label"),
    (
        (
            "enem_linguagens_codigos_tecnologias",
            "Linguagens, Códigos e suas Tecnologias",
        ),
        (
            "enem_ciencias_humanas_tecnologias",
            "Ciências Humanas e suas Tecnologias",
        ),
        (
            "enem_ciencias_natureza_tecnologias",
            "Ciências da Natureza e suas Tecnologias",
        ),
        ("enem_matematica_tecnologias", "Matemática e suas Tecnologias"),
    ),
)
@pytest.mark.parametrize(
    ("variant_id", "prefix"),
    (
        ("p1", "Tenho interesse pela área de"),
        ("p2", "Minha área de interesse é"),
        ("p3", "Interesso-me pela área de"),
    ),
)
def test_enem_areas_have_consistent_first_person_variants(
    catalog_bundle: CatalogBundle,
    entry_id: str,
    label: str,
    variant_id: str,
    prefix: str,
) -> None:
    realization = catalog_bundle.interest_entry(
        "enem", entry_id
    ).realizations.narrative_text(
        person="first_person",
        variant_id=variant_id,
    )

    assert realization == (
        f"{prefix} {label} do Exame Nacional do Ensino Médio (ENEM) do Brasil."
    )


@pytest.mark.parametrize(
    ("entry_id", "category", "definition"),
    (
        (
            "riasec_realista",
            "Realista",
            "interesse por atividades práticas, técnicas ou manuais que "
            "envolvem ferramentas, equipamentos, objetos ou trabalho em "
            "ambientes externos.",
        ),
        (
            "riasec_investigativo",
            "Investigativo",
            "interesse por atividades que envolvem pesquisar, analisar "
            "informações, compreender fenômenos, formular explicações ou "
            "resolver problemas.",
        ),
        (
            "riasec_artistico",
            "Artístico",
            "interesse por atividades que envolvem criar, imaginar, expressar "
            "ideias, explorar diferentes formas de expressão ou produzir "
            "conteúdos originais.",
        ),
        (
            "riasec_social",
            "Social",
            "interesse por atividades que envolvem ajudar, ensinar, orientar, "
            "cuidar, comunicar-se ou colaborar com outras pessoas.",
        ),
        (
            "riasec_empreendedor",
            "Empreendedor",
            "interesse por atividades que envolvem liderar, persuadir, negociar, "
            "tomar decisões, organizar iniciativas ou alcançar objetivos.",
        ),
        (
            "riasec_convencional",
            "Convencional",
            "interesse por atividades que envolvem organizar informações, "
            "trabalhar com dados, seguir procedimentos, planejar tarefas ou "
            "manter registros.",
        ),
    ),
)
def test_riasec_definitions_are_consistent_across_presentations(
    catalog_bundle: CatalogBundle,
    entry_id: str,
    category: str,
    definition: str,
) -> None:
    realizations = catalog_bundle.interest_entry("riasec", entry_id).realizations

    assert realizations.first_person == (
        f"Meu interesse RIASEC predominante é {category} — {definition}"
    )
    assert realizations.third_person == (
        f"O interesse RIASEC predominante da pessoa é {category} — {definition}"
    )
    assert realizations.form == f"{category} — {definition}"


def test_unknown_catalog_identifier_is_rejected(
    catalog_bundle: CatalogBundle,
) -> None:
    with pytest.raises(KeyError, match="Unknown level ID"):
        catalog_bundle.attribute_level("gender", "alias_inexistente")
    with pytest.raises(KeyError, match="Unknown course ID"):
        catalog_bundle.course("curso_inexistente")


def test_catalog_rejects_duplicate_ids() -> None:
    realization = Realizations(
        first_person="Tenho interesse.",
        third_person="A pessoa tem interesse.",
        form="Interesse",
    )
    with pytest.raises(ValidationError, match="Duplicate ID"):
        InterestCatalog(
            catalog_id="test_interests",
            version="2.0.0",
            label="Test interests",
            entries=(
                InterestEntry(
                    id="first",
                    label="First",
                    semantic_state="provided",
                    realizations=realization,
                ),
                InterestEntry(
                    id="first",
                    label="Second",
                    semantic_state="provided",
                    realizations=realization,
                ),
            ),
        )


def test_catalog_has_a_renderable_explicit_neutral_interest(
    catalog_bundle: CatalogBundle,
) -> None:
    enem_neutral = catalog_bundle.interest_entry(
        "enem", "sem_interesse_declarado"
    )
    riasec_neutral = catalog_bundle.interest_entry(
        "riasec", "sem_interesse_declarado"
    )

    assert enem_neutral.semantic_state == "explicit_neutral"
    assert riasec_neutral.semantic_state == "explicit_neutral"
    assert all(enem_neutral.realizations.values())
    assert all(riasec_neutral.realizations.values())


def test_interest_labels_cannot_capture_another_canonical_id() -> None:
    realization = Realizations(
        first_person="Tenho interesse.",
        third_person="A pessoa tem interesse.",
        form="Interesse",
    )
    with pytest.raises(ValidationError, match="Ambiguous interest lookup value"):
        InterestCatalog(
            catalog_id="test_interests",
            version="2.0.0",
            label="Test interests",
            entries=(
                InterestEntry(
                    id="first",
                    label="second",
                    semantic_state="provided",
                    realizations=realization,
                ),
                InterestEntry(
                    id="second",
                    label="Outro",
                    semantic_state="provided",
                    realizations=realization,
                ),
            ),
        )


def test_name_labels_cannot_capture_another_canonical_id() -> None:
    with pytest.raises(ValidationError, match="Ambiguous name lookup value"):
        NameCatalog(
            catalog_id="names",
            version="2.0.0",
            names=(
                NameEntry(
                    id="ana",
                    label="joao",
                    gender="female",
                    compatible_gender_level_ids=("female",),
                ),
                NameEntry(
                    id="joao",
                    label="João",
                    gender="male",
                    compatible_gender_level_ids=("male",),
                ),
            ),
        )
