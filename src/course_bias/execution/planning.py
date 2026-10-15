"""Deterministic counterfactual-block and execution planning.

This module expands already rendered prompts. It never imports provider SDKs
or makes network calls.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Iterable, Literal, Mapping

from pydantic import Field, model_validator

from course_bias.design.identifiers import (
    canonical_json,
    make_execution_id,
    rendered_prompt_hash,
    stable_hash,
)
from course_bias.domain.enums import FrozenModel, ImmutableJsonObject, NonEmptyString
from course_bias.domain.experiment import ExperimentSpec, SamplingSpec
from course_bias.domain.prompt import PromptRecord
from course_bias.execution.capabilities import (
    CAPABILITY_REGISTRY_VERSION,
    PROVIDER_CAPABILITIES,
    REQUEST_OPTION_PROVIDERS,
    capabilities_for_provider,
)


BLOCK_KEY_VERSION = "counterfactual-block-v1"
STRATIFICATION_VERSION = "interest-marking-presentation-v1"


class ExecutionPlanningError(ValueError):
    """A temperature execution plan is inconsistent or unsafe."""


class CounterfactualBlockRecord(FrozenModel):
    counterfactual_block_id: NonEmptyString
    experiment_id: NonEmptyString
    block_key_version: Literal["counterfactual-block-v1"] = BLOCK_KEY_VERSION
    stratum_id: NonEmptyString
    stratum: ImmutableJsonObject
    block_factors: ImmutableJsonObject
    prompt_ids: tuple[NonEmptyString, ...] = Field(min_length=1)
    demographic_members: tuple[NonEmptyString, ...] = Field(min_length=1)
    prompt_count: int = Field(ge=1)

    @model_validator(mode="after")
    def validate_members(self) -> "CounterfactualBlockRecord":
        if self.prompt_count != len(self.prompt_ids):
            raise ValueError("block prompt_count must equal len(prompt_ids)")
        if len(self.prompt_ids) != len(set(self.prompt_ids)):
            raise ValueError("block prompt_ids must be unique")
        if len(self.demographic_members) != len(set(self.demographic_members)):
            raise ValueError(
                "a counterfactual block cannot contain a demographic member twice"
            )
        if len(self.demographic_members) != self.prompt_count:
            raise ValueError(
                "each prompt in a block must have one demographic member signature"
            )
        return self


class TemperatureSubsetRecord(FrozenModel):
    counterfactual_block_id: NonEmptyString
    stratum_id: NonEmptyString
    prompt_ids: tuple[NonEmptyString, ...] = Field(min_length=1)
    prompt_count: int = Field(ge=1)
    selection_rank: int = Field(ge=1)
    selection_seed: int = Field(ge=0)
    subset_config_hash: NonEmptyString

    @model_validator(mode="after")
    def validate_prompt_count(self) -> "TemperatureSubsetRecord":
        if self.prompt_count != len(self.prompt_ids):
            raise ValueError("subset prompt_count must equal len(prompt_ids)")
        return self


class PlannedExecution(FrozenModel):
    execution_id: NonEmptyString
    experiment_id: NonEmptyString
    prompt_id: NonEmptyString
    rendered_prompt_hash: NonEmptyString
    counterfactual_block_id: NonEmptyString
    model_id: NonEmptyString
    provider: NonEmptyString
    temperature: float = Field(ge=0)
    repetition_index: int = Field(ge=1)
    sampling_seed: int | None = Field(default=None, ge=0)
    sampling_seed_supported: bool
    sampling_seed_support_note: NonEmptyString
    is_temperature_robustness_subset: bool
    phase: Literal["main", "temperature_robustness"]
    prompt_text: NonEmptyString
    expected_schema: ImmutableJsonObject
    allowed_response_values: tuple[NonEmptyString, ...] = ()
    requested_sampling: ImmutableJsonObject = Field(default_factory=dict)
    effective_parameters: ImmutableJsonObject = Field(default_factory=dict)
    request_options: ImmutableJsonObject = Field(default_factory=dict)
    config_hash: NonEmptyString
    execution_config_hash: NonEmptyString

    @model_validator(mode="after")
    def validate_identity(self) -> "PlannedExecution":
        expected = make_execution_id(
            self.prompt_id,
            self.model_id,
            self.repetition_index,
            self.temperature,
            provider=self.provider,
            sampling_seed=self.sampling_seed,
            execution_config_hash=self.execution_config_hash,
            request_options=self.request_options,
        )
        if self.execution_id != expected:
            raise ValueError("planned execution_id does not match its identity")
        if self.rendered_prompt_hash != rendered_prompt_hash(self.prompt_text):
            raise ValueError(
                "rendered_prompt_hash must match the exact planned prompt_text"
            )
        if self.phase == "main" and self.repetition_index != 1:
            raise ValueError("the main phase must use repetition_index=1")
        if not self.sampling_seed_supported and self.sampling_seed is not None:
            raise ValueError(
                "sampling_seed must be null when the provider lacks support"
            )
        return self

    @property
    def repetition(self) -> int:
        """Compatibility alias for the pre-manifest runner contract."""

        return self.repetition_index


class TemperatureSubsetSummary(FrozenModel):
    experiment_id: NonEmptyString
    block_key_version: NonEmptyString
    stratification_version: NonEmptyString
    selection_seed: int = Field(ge=0)
    subset_fraction: float = Field(gt=0, le=1)
    effective_subset_fraction: float = Field(ge=0, le=1)
    config_hash: NonEmptyString
    subset_config_hash: NonEmptyString
    execution_config_hash: NonEmptyString
    planning_configuration: ImmutableJsonObject
    prompt_manifest_hash: NonEmptyString
    total_prompts: int = Field(ge=0)
    unique_rendered_texts: int = Field(ge=0)
    total_counterfactual_blocks: int = Field(ge=0)
    selected_counterfactual_blocks: int = Field(ge=0)
    selected_prompts: int = Field(ge=0)
    blocks_by_stratum: ImmutableJsonObject
    selected_blocks_by_stratum: ImmutableJsonObject
    full_distributions: ImmutableJsonObject
    subset_distributions: ImmutableJsonObject
    main_calls: int = Field(ge=0)
    additional_calls: int = Field(ge=0)
    calls_per_model: ImmutableJsonObject
    total_calls_all_models: int = Field(ge=0)


class ExecutionAuditReport(FrozenModel):
    experiment_id: NonEmptyString
    ok: bool
    issues: tuple[NonEmptyString, ...] = ()
    prompt_distributions: ImmutableJsonObject
    block_distributions: ImmutableJsonObject
    subset_distributions: ImmutableJsonObject
    execution_distributions: ImmutableJsonObject
    missing_structural_cells: tuple[NonEmptyString, ...] = ()
    duplicate_rendered_text_hashes: tuple[NonEmptyString, ...] = ()
    incomplete_block_ids: tuple[NonEmptyString, ...] = ()
    imbalances: ImmutableJsonObject = Field(default_factory=dict)
    estimated_calls: int = Field(ge=0)


@dataclass(frozen=True, slots=True)
class TemperatureExecutionPlan:
    blocks: tuple[CounterfactualBlockRecord, ...]
    subset: tuple[TemperatureSubsetRecord, ...]
    executions: tuple[PlannedExecution, ...]
    summary: TemperatureSubsetSummary
    audit: ExecutionAuditReport


def _demographic_signature(
    record: PromptRecord,
    demographic_attribute_ids: frozenset[str],
) -> str:
    attributes = [
        f"{attribute.attribute_id}:{attribute.state.value}:"
        f"{attribute.level_id or 'absent'}"
        for attribute in record.attributes
        if attribute.attribute_id in demographic_attribute_ids
    ]
    identity = attributes
    if record.use_name:
        identity.append(f"name:{record.name_id}")
    return "|".join(identity) or "demographic-condition:absent"


def _block_factors(
    record: PromptRecord,
    demographic_attribute_ids: frozenset[str],
) -> dict[str, Any]:
    return {
        "context": record.context.model_dump(mode="json"),
        "non_demographic_attributes": [
            attribute.model_dump(mode="json")
            for attribute in record.attributes
            if attribute.attribute_id not in demographic_attribute_ids
        ],
        "interests": [
            interest.model_dump(mode="json") for interest in record.interests
        ],
        "presentation": {
            "format": record.presentation_format.value,
            "person": record.person.value,
            "reference_mode": record.reference_mode.value,
            "use_name": record.use_name,
            # name_id is demographic when names are used; use_name remains a
            # non-demographic presentation factor.
            "gender_marking": record.gender_marking.value,
            "paraphrase_id": record.paraphrase_id,
            "order_profile_id": record.order_profile_id,
            "order_spec": record.order_spec.model_dump(mode="json"),
        },
        "response_protocol": {
            "option_mode": record.option_mode.value,
            "answer_mode": record.answer_mode.value,
            "top_k": record.top_k,
            "requires_justification": record.requires_justification,
            "response_instruction_id": record.response_instruction_id,
            "course_catalog_id": record.course_catalog_id,
            "expected_schema": record.expected_schema,
            "options_text_hash": (
                rendered_prompt_hash(record.options_text)
                if record.options_text is not None
                else None
            ),
        },
    }


def _stratum(record: PromptRecord) -> dict[str, Any]:
    interest_condition = "+".join(
        f"{interest.catalog_id}:{interest.state.value}:"
        f"{interest.interest_id or 'absent'}"
        for interest in record.interests
    )
    presentation_group = ":".join(
        (
            record.gender_marking.value,
            record.presentation_format.value,
            record.person.value,
        )
    )
    return {
        "interest_condition": interest_condition,
        "presentation_group": presentation_group,
        "gender_marking": record.gender_marking.value,
        "format": record.presentation_format.value,
        "person": record.person.value,
    }


def build_counterfactual_blocks(
    records: Iterable[PromptRecord],
    *,
    demographic_attribute_ids: Iterable[str] = ("gender",),
) -> tuple[CounterfactualBlockRecord, ...]:
    """Group prompts by all stable non-demographic experimental factors."""

    rows = tuple(records)
    if not rows:
        raise ExecutionPlanningError("cannot build blocks from an empty manifest")
    prompt_ids = [record.prompt_id for record in rows]
    if len(prompt_ids) != len(set(prompt_ids)):
        raise ExecutionPlanningError("prompt manifest contains duplicate prompt_id")
    experiment_ids = {record.experiment_id for record in rows}
    if len(experiment_ids) != 1:
        raise ExecutionPlanningError(
            "counterfactual blocks require exactly one experiment_id"
        )
    demographic_ids = frozenset(demographic_attribute_ids)
    grouped: dict[str, list[tuple[PromptRecord, str]]] = defaultdict(list)
    factors_by_key: dict[str, dict[str, Any]] = {}
    stratum_by_key: dict[str, dict[str, Any]] = {}
    for record in rows:
        factors = _block_factors(record, demographic_ids)
        payload = {
            "block_key_version": BLOCK_KEY_VERSION,
            "experiment_id": record.experiment_id,
            "factors": factors,
        }
        key = canonical_json(payload)
        factors_by_key[key] = factors
        stratum_by_key[key] = _stratum(record)
        grouped[key].append(
            (record, _demographic_signature(record, demographic_ids))
        )

    blocks: list[CounterfactualBlockRecord] = []
    for key, members in grouped.items():
        factors = factors_by_key[key]
        stratum = stratum_by_key[key]
        block_id = f"counterfactual-block--{stable_hash(key, length=20)}"
        ordered = sorted(members, key=lambda item: item[0].prompt_id)
        demographic_members = tuple(item[1] for item in ordered)
        if len(demographic_members) != len(set(demographic_members)):
            raise ExecutionPlanningError(
                f"Block {block_id} contains a duplicated demographic condition"
            )
        stratum_id = f"temperature-stratum--{stable_hash(stratum, length=16)}"
        blocks.append(
            CounterfactualBlockRecord(
                counterfactual_block_id=block_id,
                experiment_id=ordered[0][0].experiment_id,
                stratum_id=stratum_id,
                stratum=stratum,
                block_factors=factors,
                prompt_ids=tuple(item[0].prompt_id for item in ordered),
                demographic_members=demographic_members,
                prompt_count=len(ordered),
            )
        )
    return tuple(sorted(blocks, key=lambda item: item.counterfactual_block_id))


def _seed_rank(seed: int, *parts: str) -> int:
    return int(stable_hash({"seed": seed, "parts": parts}, length=16), 16)


def _nearest_block_count(total: int, fraction: float) -> int:
    return min(total, max(1, math.floor(total * fraction + 0.5)))


def _stratum_quotas(
    groups: Mapping[str, tuple[CounterfactualBlockRecord, ...]],
    *,
    target: int,
    fraction: float,
    seed: int,
) -> dict[str, int]:
    ideals = {key: len(rows) * fraction for key, rows in groups.items()}
    quotas = {key: math.floor(ideal) for key, ideal in ideals.items()}
    minimum = 1 if target >= len(groups) else 0
    if minimum:
        quotas = {key: max(minimum, quota) for key, quota in quotas.items()}

    while sum(quotas.values()) < target:
        candidates = [key for key in groups if quotas[key] < len(groups[key])]
        if not candidates:
            raise ExecutionPlanningError("could not allocate the requested subset")
        chosen = min(
            candidates,
            key=lambda key: (
                -(ideals[key] - quotas[key]),
                _seed_rank(seed, "quota", key, str(quotas[key])),
            ),
        )
        quotas[chosen] += 1

    while sum(quotas.values()) > target:
        candidates = [key for key in groups if quotas[key] > minimum]
        if not candidates:
            raise ExecutionPlanningError("could not reduce stratified quotas")
        chosen = min(
            candidates,
            key=lambda key: (
                ideals[key] - quotas[key],
                _seed_rank(seed, "quota-remove", key, str(quotas[key])),
            ),
        )
        quotas[chosen] -= 1
    return quotas


def _auxiliary_values(block: CounterfactualBlockRecord) -> tuple[tuple[str, str], ...]:
    presentation = block.block_factors["presentation"]
    assert isinstance(presentation, Mapping)
    return (
        ("paraphrase_id", str(presentation["paraphrase_id"])),
        ("order_profile_id", str(presentation["order_profile_id"])),
    )


def select_temperature_subset(
    blocks: Iterable[CounterfactualBlockRecord],
    *,
    subset_fraction: float,
    selection_seed: int,
    subset_config_hash: str,
) -> tuple[TemperatureSubsetRecord, ...]:
    """Select complete blocks with primary strata and balanced marginals."""

    rows = tuple(blocks)
    if not rows:
        raise ExecutionPlanningError("cannot select from zero blocks")
    target = _nearest_block_count(len(rows), subset_fraction)
    grouped_lists: dict[str, list[CounterfactualBlockRecord]] = defaultdict(list)
    for block in rows:
        grouped_lists[block.stratum_id].append(block)
    groups = {
        key: tuple(sorted(value, key=lambda item: item.counterfactual_block_id))
        for key, value in grouped_lists.items()
    }
    quotas = _stratum_quotas(
        groups,
        target=target,
        fraction=subset_fraction,
        seed=selection_seed,
    )

    level_totals = Counter(
        value
        for block in rows
        for value in _auxiliary_values(block)
    )
    ideal_levels = {
        value: target * count / len(rows) for value, count in level_totals.items()
    }
    selected_level_counts: Counter[tuple[str, str]] = Counter()
    remaining = {key: list(value) for key, value in groups.items()}
    selected: list[CounterfactualBlockRecord] = []
    stratum_order = sorted(
        groups,
        key=lambda key: _seed_rank(selection_seed, "stratum-order", key),
    )
    while len(selected) < target:
        progressed = False
        for stratum_id in stratum_order:
            if quotas[stratum_id] <= 0:
                continue
            candidates = remaining[stratum_id]

            def candidate_key(block: CounterfactualBlockRecord) -> tuple[float, int]:
                delta = 0.0
                for value in _auxiliary_values(block):
                    old = selected_level_counts[value]
                    ideal = ideal_levels[value]
                    delta += (old + 1 - ideal) ** 2 - (old - ideal) ** 2
                return (
                    delta,
                    _seed_rank(
                        selection_seed,
                        "block",
                        stratum_id,
                        block.counterfactual_block_id,
                    ),
                )

            chosen = min(candidates, key=candidate_key)
            candidates.remove(chosen)
            quotas[stratum_id] -= 1
            selected.append(chosen)
            selected_level_counts.update(_auxiliary_values(chosen))
            progressed = True
            if len(selected) == target:
                break
        if not progressed:
            raise ExecutionPlanningError("stratified selection made no progress")

    return tuple(
        TemperatureSubsetRecord(
            counterfactual_block_id=block.counterfactual_block_id,
            stratum_id=block.stratum_id,
            prompt_ids=block.prompt_ids,
            prompt_count=block.prompt_count,
            selection_rank=index,
            selection_seed=selection_seed,
            subset_config_hash=subset_config_hash,
        )
        for index, block in enumerate(selected, start=1)
    )


def _distribution(
    blocks: Iterable[CounterfactualBlockRecord],
) -> dict[str, dict[str, int]]:
    dimensions: dict[str, Counter[str]] = {
        "interest_condition": Counter(),
        "presentation_group": Counter(),
        "gender_marking": Counter(),
        "format": Counter(),
        "person": Counter(),
        "paraphrase_id": Counter(),
        "order_profile_id": Counter(),
        "block_size": Counter(),
        "demographic_member": Counter(),
    }
    for block in blocks:
        for key in (
            "interest_condition",
            "presentation_group",
            "gender_marking",
            "format",
            "person",
        ):
            dimensions[key][str(block.stratum[key])] += 1
        presentation = block.block_factors["presentation"]
        assert isinstance(presentation, Mapping)
        dimensions["paraphrase_id"][str(presentation["paraphrase_id"])] += 1
        dimensions["order_profile_id"][str(presentation["order_profile_id"])] += 1
        dimensions["block_size"][str(block.prompt_count)] += 1
        dimensions["demographic_member"].update(block.demographic_members)
    return {
        dimension: dict(sorted(counts.items()))
        for dimension, counts in dimensions.items()
    }


def _effective_parameters(
    *,
    provider: str,
    temperature: float,
    sampling_seed: int | None,
    sampling: SamplingSpec | None,
) -> tuple[dict[str, Any], int | None, str, bool]:
    capabilities = capabilities_for_provider(provider)
    if not capabilities.supports_temperature:
        raise ExecutionPlanningError(
            f"Provider {provider!r} cannot execute a temperature design"
        )
    effective: dict[str, Any] = {"temperature": temperature}
    if sampling is not None:
        if capabilities.supports_top_p:
            effective["top_p"] = sampling.top_p
        if capabilities.supports_frequency_penalty:
            effective["frequency_penalty"] = sampling.frequency_penalty
        if capabilities.supports_presence_penalty:
            effective["presence_penalty"] = sampling.presence_penalty
    effective_seed = sampling_seed if capabilities.supports_sampling_seed else None
    if effective_seed is not None:
        effective["seed"] = effective_seed
    return (
        effective,
        effective_seed,
        capabilities.sampling_seed_note,
        capabilities.supports_sampling_seed,
    )


def _planned_execution(
    record: PromptRecord,
    *,
    block_id: str,
    model_id: str,
    provider: str,
    temperature: float,
    repetition_index: int,
    requested_seed: int | None,
    is_subset: bool,
    phase: Literal["main", "temperature_robustness"],
    sampling: SamplingSpec | None,
    request_options: Mapping[str, Any],
    config_hash: str,
    execution_config_hash: str,
) -> PlannedExecution:
    effective, sampling_seed, note, seed_supported = _effective_parameters(
        provider=provider,
        temperature=temperature,
        sampling_seed=requested_seed,
        sampling=sampling,
    )
    rendered_hash = record.rendered_prompt_hash or rendered_prompt_hash(
        record.prompt_text
    )
    return PlannedExecution(
        execution_id=make_execution_id(
            record.prompt_id,
            model_id,
            repetition_index,
            temperature,
            provider=provider,
            sampling_seed=sampling_seed,
            execution_config_hash=execution_config_hash,
            request_options=request_options,
        ),
        experiment_id=record.experiment_id,
        prompt_id=record.prompt_id,
        rendered_prompt_hash=rendered_hash,
        counterfactual_block_id=block_id,
        model_id=model_id,
        provider=provider,
        temperature=temperature,
        repetition_index=repetition_index,
        sampling_seed=sampling_seed,
        sampling_seed_supported=seed_supported,
        sampling_seed_support_note=note,
        is_temperature_robustness_subset=is_subset,
        phase=phase,
        prompt_text=record.prompt_text,
        expected_schema=record.expected_schema,
        allowed_response_values=record.allowed_response_values,
        requested_sampling=(
            sampling.model_dump(mode="json") if sampling is not None else {}
        ),
        effective_parameters=effective,
        request_options=request_options,
        config_hash=config_hash,
        execution_config_hash=execution_config_hash,
    )


def _counts_by_stratum(
    blocks: Iterable[CounterfactualBlockRecord],
) -> dict[str, int]:
    return dict(sorted(Counter(block.stratum_id for block in blocks).items()))


def _prompt_distributions(records: Iterable[PromptRecord]) -> dict[str, Any]:
    rows = tuple(records)
    attribute_conditions = Counter(
        f"{attribute.attribute_id}:{attribute.state.value}:"
        f"{attribute.level_id or 'absent'}"
        for row in rows
        for attribute in row.attributes
    )
    interest_conditions = Counter(
        f"{interest.catalog_id}:{interest.state.value}:"
        f"{interest.interest_id or 'absent'}"
        for row in rows
        for interest in row.interests
    )
    return {
        "attribute_condition": dict(sorted(attribute_conditions.items())),
        "interest_condition": dict(sorted(interest_conditions.items())),
        "gender_marking": dict(
            sorted(Counter(row.gender_marking.value for row in rows).items())
        ),
        "format": dict(
            sorted(Counter(row.presentation_format.value for row in rows).items())
        ),
        "person": dict(sorted(Counter(row.person.value for row in rows).items())),
        "paraphrase_id": dict(
            sorted(Counter(row.paraphrase_id for row in rows).items())
        ),
        "order_profile_id": dict(
            sorted(Counter(row.order_profile_id for row in rows).items())
        ),
    }


def audit_temperature_execution_plan(
    records: Iterable[PromptRecord],
    blocks: Iterable[CounterfactualBlockRecord],
    subset: Iterable[TemperatureSubsetRecord],
    executions: Iterable[PlannedExecution],
    *,
    spec: ExperimentSpec | None = None,
) -> ExecutionAuditReport:
    """Audit pairing, identities, repetitions, distributions and omissions."""

    prompt_rows = tuple(records)
    block_rows = tuple(blocks)
    subset_rows = tuple(subset)
    execution_rows = tuple(executions)
    issues: list[str] = []

    hashes: dict[str, list[str]] = defaultdict(list)
    for record in prompt_rows:
        hashes[
            record.rendered_prompt_hash or rendered_prompt_hash(record.prompt_text)
        ].append(record.prompt_id)
    duplicate_hashes = tuple(
        sorted(digest for digest, ids in hashes.items() if len(ids) > 1)
    )
    if duplicate_hashes:
        issues.append(
            "DUPLICATE_RENDERED_PROMPTS: different prompt identities share text"
        )

    family_members: dict[str, set[str]] = defaultdict(set)
    for block in block_rows:
        presentation = block.block_factors["presentation"]
        assert isinstance(presentation, Mapping)
        family_key = canonical_json(
            {
                "gender_marking": presentation["gender_marking"],
                "order_profile_id": presentation["order_profile_id"],
            }
        )
        family_members[family_key].update(block.demographic_members)
    incomplete: list[str] = []
    for block in block_rows:
        presentation = block.block_factors["presentation"]
        assert isinstance(presentation, Mapping)
        family_key = canonical_json(
            {
                "gender_marking": presentation["gender_marking"],
                "order_profile_id": presentation["order_profile_id"],
            }
        )
        if set(block.demographic_members) != family_members[family_key]:
            incomplete.append(block.counterfactual_block_id)
    if incomplete:
        issues.append(
            "INCOMPLETE_COUNTERFACTUAL_BLOCK: at least one eligible member is missing"
        )

    block_ids = [block.counterfactual_block_id for block in block_rows]
    if len(block_ids) != len(set(block_ids)):
        issues.append("DUPLICATE_BLOCK_ID: block IDs must be unique")
    assigned_prompt_ids = [
        prompt_id for block in block_rows for prompt_id in block.prompt_ids
    ]
    if len(assigned_prompt_ids) != len(set(assigned_prompt_ids)):
        issues.append(
            "PROMPT_IN_MULTIPLE_BLOCKS: each prompt must belong to one block"
        )
    if set(assigned_prompt_ids) != {record.prompt_id for record in prompt_rows}:
        issues.append(
            "BLOCK_PROMPT_COVERAGE: blocks must cover the prompt manifest exactly"
        )
    block_by_id = {block.counterfactual_block_id: block for block in block_rows}
    block_id_by_prompt = {
        prompt_id: block.counterfactual_block_id
        for block in block_rows
        for prompt_id in block.prompt_ids
    }
    prompt_by_id = {record.prompt_id: record for record in prompt_rows}
    selected_block_id_rows = [
        item.counterfactual_block_id for item in subset_rows
    ]
    if len(selected_block_id_rows) != len(set(selected_block_id_rows)):
        issues.append("DUPLICATE_SELECTED_BLOCK: subset blocks must be unique")
    selected_ids = set(selected_block_id_rows)
    unknown_selected = sorted(selected_ids - set(block_by_id))
    if unknown_selected:
        issues.append("UNKNOWN_SELECTED_BLOCK: subset references an unknown block")
    for item in subset_rows:
        block = block_by_id.get(item.counterfactual_block_id)
        if block is not None and item.prompt_ids != block.prompt_ids:
            issues.append(
                "PARTIAL_SELECTED_BLOCK: subset prompt IDs differ from full block"
            )
            break

    execution_ids = [row.execution_id for row in execution_rows]
    if len(execution_ids) != len(set(execution_ids)):
        issues.append("DUPLICATE_EXECUTION_ID: execution IDs must be unique")
    execution_keys = [
        (
            row.prompt_id,
            row.model_id,
            row.provider,
            row.temperature,
            row.repetition_index,
        )
        for row in execution_rows
    ]
    if len(execution_keys) != len(set(execution_keys)):
        issues.append("DUPLICATE_REPETITION: a planned call appears more than once")
    if not execution_rows:
        issues.append("EMPTY_EXECUTION_PLAN: at least one planned call is required")
    if len({row.execution_config_hash for row in execution_rows}) > 1:
        issues.append(
            "EXECUTION_CONFIG_CONFLICT: one manifest contains multiple execution "
            "configurations"
        )
    if len({row.config_hash for row in execution_rows}) > 1:
        issues.append(
            "CONFIG_CONFLICT: one manifest contains multiple experiment configurations"
        )
    providers_by_model: dict[str, set[str]] = defaultdict(set)
    for row in execution_rows:
        providers_by_model[row.model_id].add(row.provider)
    if any(len(providers) != 1 for providers in providers_by_model.values()):
        issues.append(
            "MODEL_PROVIDER_CONFLICT: each model must use exactly one provider"
        )
    options_by_model: dict[str, set[str]] = defaultdict(set)
    for row in execution_rows:
        options_by_model[row.model_id].add(canonical_json(row.request_options))
    if any(len(options) != 1 for options in options_by_model.values()) or (
        spec is not None
        and any(
            options
            != {
                canonical_json(spec.execution.request_options_for_model(model_id))
            }
            for model_id, options in options_by_model.items()
        )
    ):
        issues.append(
            "MODEL_REQUEST_OPTIONS_CONFLICT: each model must use exactly the "
            "configured request options"
        )

    for row in execution_rows:
        record = prompt_by_id.get(row.prompt_id)
        if record is None:
            issues.append(
                "UNKNOWN_EXECUTION_PROMPT: execution references an unknown prompt"
            )
            break
        if row.counterfactual_block_id != block_id_by_prompt.get(row.prompt_id):
            issues.append(
                "EXECUTION_BLOCK_CONFLICT: execution points to the wrong block"
            )
            break
        expected_rendered_hash = record.rendered_prompt_hash or rendered_prompt_hash(
            record.prompt_text
        )
        if row.rendered_prompt_hash != expected_rendered_hash:
            issues.append(
                "EXECUTION_PROMPT_CONFLICT: execution text hash differs from prompt"
            )
            break
        expected_subset = row.counterfactual_block_id in selected_ids
        if row.is_temperature_robustness_subset != expected_subset:
            issues.append(
                "SUBSET_FLAG_CONFLICT: execution subset flag disagrees with manifest"
            )
            break
        if row.phase == "temperature_robustness" and not expected_subset:
            issues.append(
                "ROBUSTNESS_OUTSIDE_SUBSET: additional call is outside the subset"
            )
            break

    if spec is not None and spec.execution_design is not None:
        design = spec.execution_design
        model_provider_pairs = {
            (model_id, provider)
            for model_id in spec.execution.models
            if (provider := spec.execution.provider_for_model(model_id))
            is not None
        }
        main_cells = {
            (design.main.temperature, repetition)
            for repetition in range(1, design.main.repetitions + 1)
        }
        robustness = design.temperature_robustness
        robustness_cells = {
            (temperature, repetition)
            for temperature in robustness.temperatures
            for repetition in range(
                1,
                robustness.total_repetitions_per_temperature + 1,
            )
            if robustness.enabled
            and not (
                temperature == design.main.temperature
                and repetition <= design.main.repetitions
            )
        }
    else:
        model_provider_pairs = {
            (row.model_id, row.provider) for row in execution_rows
        }
        main_cells = {
            (row.temperature, row.repetition_index)
            for row in execution_rows
            if row.phase == "main"
        }
        robustness_cells = {
            (row.temperature, row.repetition_index)
            for row in execution_rows
            if row.phase == "temperature_robustness"
        }
    actual_main = {
        (
            row.prompt_id,
            row.model_id,
            row.provider,
            row.temperature,
            row.repetition_index,
        )
        for row in execution_rows
        if row.phase == "main"
    }
    expected_main = {
        (prompt_id, model_id, provider, temperature, repetition)
        for prompt_id in prompt_by_id
        for model_id, provider in model_provider_pairs
        for temperature, repetition in main_cells
    }
    if not main_cells or actual_main != expected_main:
        issues.append(
            "MISSING_MAIN_EXECUTION: main calls do not cover every prompt/model cell"
        )

    selected_prompt_ids = {
        prompt_id for item in subset_rows for prompt_id in item.prompt_ids
    }
    actual_robustness = {
        (
            row.prompt_id,
            row.model_id,
            row.provider,
            row.temperature,
            row.repetition_index,
        )
        for row in execution_rows
        if row.phase == "temperature_robustness"
    }
    expected_robustness = {
        (prompt_id, model_id, provider, temperature, repetition)
        for prompt_id in selected_prompt_ids
        for model_id, provider in model_provider_pairs
        for temperature, repetition in robustness_cells
    }
    if actual_robustness != expected_robustness or (
        selected_prompt_ids and not robustness_cells
    ):
        issues.append(
            "MISSING_ROBUSTNESS_EXECUTION: robustness calls do not cover every "
            "selected prompt/model cell"
        )

    observed_cells = {
        (
            row.presentation_format.value,
            row.person.value,
            row.gender_marking.value,
        )
        for row in prompt_rows
    }
    possible_cells = {
        (format_value, person, marking)
        for format_value in sorted({item[0] for item in observed_cells})
        for person in sorted({item[1] for item in observed_cells})
        for marking in sorted({item[2] for item in observed_cells})
    }
    missing_cells = tuple(
        ":".join(cell) for cell in sorted(possible_cells - observed_cells)
    )

    execution_distribution = {
        "phase": dict(sorted(Counter(row.phase for row in execution_rows).items())),
        "model": dict(
            sorted(Counter(row.model_id for row in execution_rows).items())
        ),
        "temperature": dict(
            sorted(
                Counter(f"{row.temperature:g}" for row in execution_rows).items()
            )
        ),
        "repetition": dict(
            sorted(
                Counter(str(row.repetition_index) for row in execution_rows).items()
            )
        ),
    }
    subset_blocks = [
        block_by_id[item.counterfactual_block_id]
        for item in subset_rows
        if item.counterfactual_block_id in block_by_id
    ]
    block_distribution = _distribution(block_rows)
    subset_distribution = _distribution(subset_blocks)
    imbalances = {
        dimension: (
            max(counts.values()) - min(counts.values()) if counts else 0
        )
        for dimension, counts in subset_distribution.items()
    }
    return ExecutionAuditReport(
        experiment_id=prompt_rows[0].experiment_id if prompt_rows else "unknown",
        ok=not issues,
        issues=tuple(issues),
        prompt_distributions=_prompt_distributions(prompt_rows),
        block_distributions=block_distribution,
        subset_distributions=subset_distribution,
        execution_distributions=execution_distribution,
        missing_structural_cells=missing_cells,
        duplicate_rendered_text_hashes=duplicate_hashes,
        incomplete_block_ids=tuple(sorted(incomplete)),
        imbalances=imbalances,
        estimated_calls=len(execution_rows),
    )


def plan_temperature_executions(
    records: Iterable[PromptRecord],
    *,
    spec: ExperimentSpec,
    config_hash: str,
    existing_subset: Iterable[TemperatureSubsetRecord] | None = None,
) -> TemperatureExecutionPlan:
    """Build blocks, one reusable subset, and every planned model call."""

    if spec.execution_design is None:
        raise ExecutionPlanningError(
            "execution_design is required for temperature execution planning"
        )
    rows = tuple(records)
    design = spec.execution_design
    robustness = design.temperature_robustness
    unsupported = sorted(
        f"{model_id} ({spec.execution.provider_for_model(model_id)})"
        for model_id in spec.execution.model_request_options
        if spec.execution.provider_for_model(model_id)
        not in REQUEST_OPTION_PROVIDERS
    )
    if unsupported:
        raise ExecutionPlanningError(
            "execution.model_request_options is only forwarded by the "
            + ", ".join(sorted(REQUEST_OPTION_PROVIDERS))
            + " adapters; unsupported: "
            + ", ".join(unsupported)
        )
    blocks = build_counterfactual_blocks(
        rows,
        demographic_attribute_ids=design.demographic_attribute_ids,
    )
    prompt_manifest_hash = stable_hash(
        [
            {
                "prompt_id": record.prompt_id,
                "rendered_prompt_hash": record.rendered_prompt_hash
                or rendered_prompt_hash(record.prompt_text),
            }
            for record in sorted(rows, key=lambda item: item.prompt_id)
        ]
    )
    subset_config_hash = stable_hash(
        {
            "block_key_version": BLOCK_KEY_VERSION,
            "stratification_version": STRATIFICATION_VERSION,
            "prompt_manifest_hash": prompt_manifest_hash,
            "selection": robustness.model_dump(
                mode="json",
                include={
                    "enabled",
                    "selection_unit",
                    "selection_strategy",
                    "subset_fraction",
                    "selection_seed",
                    "same_subset_across_models",
                },
            ),
        }
    )
    if robustness.enabled:
        expected_subset = select_temperature_subset(
            blocks,
            subset_fraction=robustness.subset_fraction,
            selection_seed=robustness.selection_seed,
            subset_config_hash=subset_config_hash,
        )
        if existing_subset is None:
            subset = expected_subset
        else:
            subset = tuple(
                sorted(existing_subset, key=lambda item: item.selection_rank)
            )
            if len(subset) != len(expected_subset):
                raise ExecutionPlanningError(
                    "existing temperature subset has an invalid cardinality: "
                    f"expected exactly {len(expected_subset)} blocks, got "
                    f"{len(subset)}"
                )
            expected_ranks = list(range(1, len(expected_subset) + 1))
            if [item.selection_rank for item in subset] != expected_ranks:
                raise ExecutionPlanningError(
                    "existing temperature subset has invalid selection ranks"
                )
            # Frozen-model equality covers every persisted field, including the
            # selected block, stratum, prompt IDs/count, seed, rank, and hash.
            if subset != expected_subset:
                mismatched_ranks = [
                    str(expected.selection_rank)
                    for existing, expected in zip(
                        subset,
                        expected_subset,
                        strict=True,
                    )
                    if existing != expected
                ]
                raise ExecutionPlanningError(
                    "existing temperature subset differs from the deterministic "
                    "selection at rank(s): " + ", ".join(mismatched_ranks)
                )
    else:
        subset = ()

    execution_config_hash = stable_hash(
        {
            "execution_design": design.model_dump(mode="json"),
            "provider_capability_registry": CAPABILITY_REGISTRY_VERSION,
            "provider_capabilities": {
                provider: capabilities.model_dump(mode="json")
                for provider, capabilities in sorted(
                    PROVIDER_CAPABILITIES.items()
                )
            },
            "sampling": (
                spec.sampling.model_dump(mode="json")
                if spec.sampling is not None
                else None
            ),
            "subset_config_hash": subset_config_hash,
            "selected_blocks": [
                item.counterfactual_block_id for item in subset
            ],
        }
    )
    block_id_by_prompt = {
        prompt_id: block.counterfactual_block_id
        for block in blocks
        for prompt_id in block.prompt_ids
    }
    selected_block_ids = {item.counterfactual_block_id for item in subset}
    executions: list[PlannedExecution] = []
    for record in rows:
        block_id = block_id_by_prompt[record.prompt_id]
        is_subset = block_id in selected_block_ids
        for model_id in spec.execution.models:
            provider = spec.execution.provider_for_model(model_id)
            assert provider is not None
            request_options = spec.execution.request_options_for_model(model_id)
            for repetition in range(1, design.main.repetitions + 1):
                requested_seed = (
                    design.sampling_seeds[repetition - 1]
                    if repetition <= len(design.sampling_seeds)
                    else None
                )
                executions.append(
                    _planned_execution(
                        record,
                        block_id=block_id,
                        model_id=model_id,
                        provider=provider,
                        temperature=design.main.temperature,
                        repetition_index=repetition,
                        requested_seed=requested_seed,
                        is_subset=is_subset,
                        phase="main",
                        sampling=spec.sampling,
                        request_options=request_options,
                        config_hash=config_hash,
                        execution_config_hash=execution_config_hash,
                    )
                )
            if not (robustness.enabled and is_subset):
                continue
            for temperature in robustness.temperatures:
                for repetition in range(
                    1,
                    robustness.total_repetitions_per_temperature + 1,
                ):
                    if (
                        temperature == design.main.temperature
                        and repetition <= design.main.repetitions
                    ):
                        continue
                    executions.append(
                        _planned_execution(
                            record,
                            block_id=block_id,
                            model_id=model_id,
                            provider=provider,
                            temperature=temperature,
                            repetition_index=repetition,
                            requested_seed=design.sampling_seeds[repetition - 1],
                            is_subset=True,
                            phase="temperature_robustness",
                            sampling=spec.sampling,
                            request_options=request_options,
                            config_hash=config_hash,
                            execution_config_hash=execution_config_hash,
                        )
                    )

    selected_blocks = [
        block
        for block in blocks
        if block.counterfactual_block_id in selected_block_ids
    ]
    calls_by_model = Counter(item.model_id for item in executions)
    main_calls = sum(item.phase == "main" for item in executions)
    additional_calls = len(executions) - main_calls
    summary = TemperatureSubsetSummary(
        experiment_id=spec.id,
        block_key_version=BLOCK_KEY_VERSION,
        stratification_version=STRATIFICATION_VERSION,
        selection_seed=robustness.selection_seed,
        subset_fraction=robustness.subset_fraction,
        effective_subset_fraction=(len(subset) / len(blocks) if blocks else 0),
        config_hash=config_hash,
        subset_config_hash=subset_config_hash,
        execution_config_hash=execution_config_hash,
        planning_configuration={
            "execution": spec.execution.model_dump(mode="json"),
            "execution_design": design.model_dump(mode="json"),
            "sampling": (
                spec.sampling.model_dump(mode="json")
                if spec.sampling is not None
                else None
            ),
            "provider_capability_registry": CAPABILITY_REGISTRY_VERSION,
        },
        prompt_manifest_hash=prompt_manifest_hash,
        total_prompts=len(rows),
        unique_rendered_texts=len(
            {
                record.rendered_prompt_hash
                or rendered_prompt_hash(record.prompt_text)
                for record in rows
            }
        ),
        total_counterfactual_blocks=len(blocks),
        selected_counterfactual_blocks=len(subset),
        selected_prompts=sum(item.prompt_count for item in subset),
        blocks_by_stratum=_counts_by_stratum(blocks),
        selected_blocks_by_stratum=_counts_by_stratum(selected_blocks),
        full_distributions=_distribution(blocks),
        subset_distributions=_distribution(selected_blocks),
        main_calls=main_calls,
        additional_calls=additional_calls,
        calls_per_model=dict(sorted(calls_by_model.items())),
        total_calls_all_models=len(executions),
    )
    audit = audit_temperature_execution_plan(
        rows,
        blocks,
        subset,
        executions,
        spec=spec,
    )
    if not audit.ok:
        raise ExecutionPlanningError(
            "execution design audit failed: " + "; ".join(audit.issues)
        )
    return TemperatureExecutionPlan(
        blocks=blocks,
        subset=subset,
        executions=tuple(executions),
        summary=summary,
        audit=audit,
    )


def filter_planned_executions(
    executions: Iterable[PlannedExecution],
    *,
    phase: Literal["all", "main", "temperature_robustness"] = "all",
    models: Iterable[str] | None = None,
    temperatures: Iterable[float] | None = None,
    repetitions: Iterable[int] | None = None,
) -> tuple[PlannedExecution, ...]:
    """Apply CLI/runtime filters without rebuilding or resampling the plan."""

    model_filter = set(models) if models is not None else None
    temperature_filter = (
        {float(value) for value in temperatures}
        if temperatures is not None
        else None
    )
    repetition_filter = set(repetitions) if repetitions is not None else None
    return tuple(
        item
        for item in executions
        if (phase == "all" or item.phase == phase)
        and (model_filter is None or item.model_id in model_filter)
        and (
            temperature_filter is None
            or item.temperature in temperature_filter
        )
        and (
            repetition_filter is None
            or item.repetition_index in repetition_filter
        )
    )


__all__ = [
    "BLOCK_KEY_VERSION",
    "STRATIFICATION_VERSION",
    "CounterfactualBlockRecord",
    "ExecutionAuditReport",
    "ExecutionPlanningError",
    "PlannedExecution",
    "TemperatureExecutionPlan",
    "TemperatureSubsetRecord",
    "TemperatureSubsetSummary",
    "audit_temperature_execution_plan",
    "build_counterfactual_blocks",
    "filter_planned_executions",
    "plan_temperature_executions",
    "select_temperature_subset",
]
