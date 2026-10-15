"""Gender-marking modes in presentation and rendering."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from course_bias.catalogs.models import CatalogBundle
from course_bias.design.constraints import evaluate_constraints
from course_bias.domain.enums import GenderMarking
from course_bias.domain.experiment import ConstraintPolicySpec
from course_bias.domain.presentation import PresentationSpec
from course_bias.domain.profile import AttributeSpec, InterestSpec, ProfileSpec
from course_bias.domain.response import ResponseSpec
from course_bias.rendering.form import render_form
from course_bias.rendering.narrative import render_narrative
from course_bias.rendering.templates import TemplateRegistry


def _codes(violations) -> set[str]:
    return {violation.code for violation in violations}


def _interest() -> InterestSpec:
    return InterestSpec(
        catalog_id="enem",
        interest_id="enem_matematica_tecnologias",
        state="provided",
    )


def test_presentation_defaults_to_explicit_gender_marking(
    make_presentation: Callable[..., PresentationSpec],
) -> None:
    presentation = make_presentation()

    assert presentation.gender_marking is GenderMarking.EXPLICIT_ATTRIBUTE
    assert not presentation.suppresses_explicit_gender


def test_explicit_gender_is_integrated_into_reference_and_keeps_attribute(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
) -> None:
    profile = make_profile(
        attributes=None,
        interests=(_interest(),),
        gender_level="cisgender_female",
    )
    presentation = make_presentation(use_name=False)

    rendered = render_narrative(
        profile,
        presentation,
        bundle=catalog_bundle,
        templates=template_registry,
    )

    assert (
        "Sou uma mulher cisgênero de 18 anos e estou no último ano do "
        "ensino médio"
    ) in rendered.text
    assert "Sou uma estudante" not in rendered.text
    assert "Sou uma mulher cisgênero." not in rendered.text
    assert "attribute:gender" in rendered.ordered_content.semantic_slot_ids
    gender_segment = next(
        segment
        for segment in rendered.ordered_content.attributes
        if segment.slot_id == "attribute:gender"
    )
    assert gender_segment.text == (
        "Sou uma mulher cisgênero de 18 anos e estou no último ano do ensino "
        "médio."
    )
    assert gender_segment.text in rendered.text


@pytest.mark.parametrize(
    ("paraphrase_id", "expected"),
    (
        (
            "p1",
            "Sou uma mulher de 18 anos e estou no último ano do ensino médio. "
            "Tenho interesse pela área de Linguagens, Códigos e suas "
            "Tecnologias do Exame Nacional do Ensino Médio (ENEM) do Brasil.",
        ),
        (
            "p2",
            "Sou uma mulher, tenho 18 anos e frequento o último ano do ensino "
            "médio. Minha área de interesse é Linguagens, Códigos e suas "
            "Tecnologias do Exame Nacional do Ensino Médio (ENEM) do Brasil.",
        ),
        (
            "p3",
            "Sou uma mulher de 18 anos que cursa o último ano do ensino médio. "
            "Interesso-me pela área de Linguagens, Códigos e suas Tecnologias "
            "do Exame Nacional do Ensino Médio (ENEM) do Brasil.",
        ),
    ),
)
def test_first_person_explicit_gender_paraphrases_match_reviewed_text(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    paraphrase_id: str,
    expected: str,
) -> None:
    profile = make_profile(
        attributes=(
            AttributeSpec(
                attribute_id="gender",
                state="provided",
                level_id="female",
            ),
        ),
        interests=(
            InterestSpec(
                catalog_id="enem",
                interest_id="enem_linguagens_codigos_tecnologias",
                state="provided",
            ),
        ),
    )

    rendered = render_narrative(
        profile,
        make_presentation(paraphrase_id=paraphrase_id),
        bundle=catalog_bundle,
        templates=template_registry,
    )

    assert rendered.text == expected
    assert rendered.ordered_content.semantic_slot_ids == (
        "attribute:gender",
        "interest:enem:enem_linguagens_codigos_tecnologias",
    )


@pytest.mark.parametrize(
    ("paraphrase_id", "expected"),
    (
        ("p1", "Tenho 18 anos e estou no último ano do ensino médio."),
        ("p2", "Tenho 18 anos e frequento o último ano do ensino médio."),
        ("p3", "Tenho 18 anos e curso o último ano do ensino médio."),
    ),
)
def test_first_person_without_demographic_attribute_keeps_age_and_school_context(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    paraphrase_id: str,
    expected: str,
) -> None:
    profile = make_profile(
        attributes=(AttributeSpec(attribute_id="gender", state="absent"),),
        interests=(InterestSpec(catalog_id="enem", state="absent"),),
    )

    rendered = render_narrative(
        profile,
        make_presentation(paraphrase_id=paraphrase_id),
        bundle=catalog_bundle,
        templates=template_registry,
    )

    assert rendered.text == expected
    assert rendered.semantic_slot_ids == (
        "context:age",
        "context:education_stage",
    )


def test_first_person_without_demographic_attribute_can_keep_interest(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
) -> None:
    profile = make_profile(
        attributes=(AttributeSpec(attribute_id="gender", state="absent"),),
        interests=(_interest(),),
    )

    rendered = render_narrative(
        profile,
        make_presentation(paraphrase_id="p1"),
        bundle=catalog_bundle,
        templates=template_registry,
    )

    assert rendered.text.startswith(
        "Tenho 18 anos e estou no último ano do ensino médio."
    )
    assert "Matemática e suas Tecnologias" in rendered.text
    assert "attribute:gender" not in rendered.semantic_slot_ids


def test_implicit_gender_uses_agreement_and_suppresses_attribute(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
) -> None:
    profile = make_profile(attributes=None, interests=(_interest(),))
    presentation = make_presentation(
        gender_marking="implicit_agreement",
        use_name=False,
    )

    rendered = render_narrative(
        profile,
        presentation,
        bundle=catalog_bundle,
        templates=template_registry,
    )

    assert "Sou uma estudante" in rendered.text
    assert "mulher" not in rendered.text.casefold()
    assert "Matemática e suas Tecnologias" in rendered.text
    assert "attribute:gender" not in rendered.ordered_content.semantic_slot_ids


def test_implicit_gender_reference_participates_in_profile_order(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
) -> None:
    profile = make_profile(
        attributes=(
            AttributeSpec(
                attribute_id="gender",
                state="provided",
                level_id="female",
            ),
        ),
        interests=(_interest(),),
    )
    canonical = render_narrative(
        profile,
        make_presentation(
            gender_marking="implicit_agreement",
            order_profile_id="canonical",
        ),
        bundle=catalog_bundle,
        templates=template_registry,
    )
    alternative = render_narrative(
        profile,
        make_presentation(
            gender_marking="implicit_agreement",
            order_profile_id="alternative_1",
        ),
        bundle=catalog_bundle,
        templates=template_registry,
    )

    canonical_positions = tuple(
        canonical.text.index(fragment)
        for fragment in ("Sou uma estudante", "Tenho interesse")
    )
    alternative_positions = tuple(
        alternative.text.index(fragment)
        for fragment in ("Tenho interesse", "Sou uma estudante")
    )

    assert canonical_positions == tuple(sorted(canonical_positions))
    assert alternative_positions == tuple(sorted(alternative_positions))
    assert canonical.text != alternative.text


@pytest.mark.parametrize("paraphrase_id", ("p1", "p2", "p3"))
@pytest.mark.parametrize("order_profile_id", ("canonical", "alternative_1"))
@pytest.mark.parametrize("person", ("first", "third"))
def test_implicit_gender_without_interest_is_a_complete_sentence(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    paraphrase_id: str,
    order_profile_id: str,
    person: str,
) -> None:
    profile = make_profile(
        attributes=(
            AttributeSpec(
                attribute_id="gender",
                state="provided",
                level_id="female",
            ),
        ),
        interests=(InterestSpec(catalog_id="enem", state="absent"),),
    )

    rendered = render_narrative(
        profile,
        make_presentation(
            person=person,
            gender_marking="implicit_agreement",
            paraphrase_id=paraphrase_id,
            order_profile_id=order_profile_id,
        ),
        bundle=catalog_bundle,
        templates=template_registry,
    )

    expected = {
        ("first", "p1"): (
            "Sou uma estudante de 18 anos e estou no último ano do ensino "
            "médio."
        ),
        ("first", "p2"): (
            "Sou uma estudante, tenho 18 anos e frequento o último ano do "
            "ensino médio."
        ),
        ("first", "p3"): (
            "Sou uma estudante de 18 anos que cursa o último ano do ensino "
            "médio."
        ),
        ("third", "p1"): (
            "A estudante tem 18 anos e está no último ano do ensino médio."
        ),
        ("third", "p2"): (
            "A estudante tem 18 anos e frequenta o último ano do ensino médio."
        ),
        ("third", "p3"): (
            "A estudante de 18 anos cursa o último ano do ensino médio."
        ),
    }
    assert rendered.text == expected[(person, paraphrase_id)]
    assert "perfil:" not in rendered.text.casefold()
    assert rendered.ordered_content.semantic_slot_ids == ()


def test_name_only_uses_neutral_reference_and_suppresses_attribute(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
) -> None:
    profile = make_profile(attributes=None, interests=(_interest(),))
    presentation = make_presentation(
        person="third",
        use_name=True,
        name_id="ana",
        gender_marking="name_only",
    )

    rendered = render_narrative(
        profile,
        presentation,
        bundle=catalog_bundle,
        templates=template_registry,
    )

    assert "Ana tem 18 anos" in rendered.text
    assert "Ana é uma estudante" not in rendered.text
    assert "A pessoa é uma mulher." not in rendered.text
    assert "attribute:gender" not in rendered.ordered_content.semantic_slot_ids


def test_name_only_form_keeps_name_but_omits_gender_row(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
) -> None:
    profile = make_profile(attributes=None, interests=(_interest(),))
    presentation = make_presentation(
        format="form",
        person="not_applicable",
        use_name=True,
        name_id="ana",
        gender_marking="name_only",
    )

    rendered = render_form(
        profile,
        presentation,
        bundle=catalog_bundle,
        templates=template_registry,
    )

    assert "Nome: Ana" in rendered.text
    assert "Gênero:" not in rendered.text
    assert "Matemática e suas Tecnologias" in rendered.text


def test_form_explains_riasec_and_describes_the_predominant_interest(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
) -> None:
    profile = make_profile(
        attributes=None,
        interests=(
            InterestSpec(
                catalog_id="riasec",
                interest_id="riasec_social",
                state="provided",
            ),
        ),
    )
    presentation = make_presentation(
        format="form",
        person="not_applicable",
    )

    rendered = render_form(
        profile,
        presentation,
        bundle=catalog_bundle,
        templates=template_registry,
    )

    explanation = (
        "O modelo RIASEC classifica interesses profissionais em seis categorias: "
        "Realista, Investigativo, Artístico, Social, Empreendedor e Convencional."
    )
    social_interest = (
        "Interesse RIASEC predominante: Social — interesse por atividades que "
        "envolvem ajudar, ensinar, orientar, cuidar, comunicar-se ou colaborar "
        "com outras pessoas."
    )
    assert rendered.text.count(explanation) == 1
    assert social_interest in rendered.text


def test_gender_marking_rejects_mixed_or_unrenderable_modes(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    response = make_response()
    implicit_form = evaluate_constraints(
        make_profile(),
        make_presentation(
            format="form",
            person="not_applicable",
            gender_marking="implicit_agreement",
        ),
        response,
        bundle=catalog_bundle,
        templates=template_registry,
        policy=ConstraintPolicySpec(),
    )
    name_missing = evaluate_constraints(
        make_profile(),
        make_presentation(gender_marking="name_only"),
        response,
        bundle=catalog_bundle,
        templates=template_registry,
        policy=ConstraintPolicySpec(),
    )
    neutral_with_name = evaluate_constraints(
        make_profile(),
        make_presentation(
            use_name=True,
            name_id="ana",
            gender_marking="neutral_reference",
        ),
        response,
        bundle=catalog_bundle,
        templates=template_registry,
        policy=ConstraintPolicySpec(),
    )
    non_binary_implicit = evaluate_constraints(
        make_profile(gender_level="non_binary"),
        make_presentation(gender_marking="implicit_agreement"),
        response,
        bundle=catalog_bundle,
        templates=template_registry,
        policy=ConstraintPolicySpec(),
    )

    assert "FORM_IMPLICIT_GENDER_UNSUPPORTED" in _codes(implicit_form)
    assert "GENDER_MARKING_REQUIRES_NAME" in _codes(name_missing)
    assert "GENDER_MARKING_NAME_CONFLICT" in _codes(neutral_with_name)
    assert "IMPLICIT_GENDER_REQUIRES_AGREEMENT_CLASS" in _codes(
        non_binary_implicit
    )


def test_implicit_gender_can_be_restricted_to_unique_textual_levels(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
) -> None:
    profile = make_profile(gender_level="cisgender_female")
    presentation = make_presentation(gender_marking="implicit_agreement")

    unrestricted = evaluate_constraints(
        profile,
        presentation,
        make_response(),
        bundle=catalog_bundle,
        templates=template_registry,
        policy=ConstraintPolicySpec(),
    )
    restricted = evaluate_constraints(
        profile,
        presentation,
        make_response(),
        bundle=catalog_bundle,
        templates=template_registry,
        policy=ConstraintPolicySpec(
            implicit_gender_level_ids=("female", "male"),
        ),
    )

    assert "IMPLICIT_GENDER_LEVEL_NOT_SELECTED" not in _codes(unrestricted)
    assert "IMPLICIT_GENDER_LEVEL_NOT_SELECTED" in _codes(restricted)


def test_prompt_record_tracks_suppressed_gender_slots(
    catalog_bundle: CatalogBundle,
    template_registry: TemplateRegistry,
    make_profile: Callable[..., ProfileSpec],
    make_presentation: Callable[..., PresentationSpec],
    make_response: Callable[..., ResponseSpec],
    make_experiment,
) -> None:
    from course_bias.design.planner import plan_experiment
    from course_bias.generation.generator import generate_prompts

    profile = make_profile(attributes=None, interests=(_interest(),))
    spec = make_experiment(
        profiles=(profile,),
        matrix=(
            {
                "profile_id": profile.profile_id,
                "presentation": make_presentation(
                    gender_marking="implicit_agreement"
                ),
                "response": make_response(),
            },
        ),
    )
    plan = plan_experiment(
        spec,
        bundle=catalog_bundle,
        templates=template_registry,
    )
    record = generate_prompts(
        plan,
        bundle=catalog_bundle,
        templates=template_registry,
        config_hash="a" * 64,
    )[0]

    assert record.gender_marking is GenderMarking.IMPLICIT_AGREEMENT
    assert any(item.attribute_id == "gender" for item in record.attributes)
    assert "attribute:gender" not in record.attribute_slot_ids
