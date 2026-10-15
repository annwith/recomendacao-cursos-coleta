"""Generate one-attribute/one-interest profiles from loaded catalogs."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Literal, Mapping

from pydantic import Field, ValidationError, field_validator

from course_bias.catalogs.models import CatalogBundle
from course_bias.domain.enums import FrozenModel, Identifier, SemanticState
from course_bias.domain.profile import (
    AttributeSpec,
    InterestSpec,
    ProfileSpec,
    StudentContext,
)


class ProfileGridError(ValueError):
    """A profile_grid section cannot be materialized safely."""


AllOrIdentifiers = Literal["all"] | tuple[Identifier, ...]


class AttributeLevelSelector(FrozenModel):
    attribute_id: Identifier
    level_id: Identifier


class InterestEntrySelector(FrozenModel):
    catalog_id: Identifier
    interest_id: Identifier


class AttributeGridSpec(FrozenModel):
    """Select attribute levels that will each become one generated profile slot."""

    attribute_ids: AllOrIdentifiers = "all"
    semantic_states: tuple[SemanticState, ...] = (SemanticState.PROVIDED,)
    include_absent: bool = False
    exclude: tuple[AttributeLevelSelector, ...] = ()

    @field_validator("attribute_ids")
    @classmethod
    def validate_attribute_ids(
        cls, value: AllOrIdentifiers
    ) -> AllOrIdentifiers:
        _validate_identifier_selection(value, "attribute_ids")
        return value

    @field_validator("semantic_states")
    @classmethod
    def validate_semantic_states(
        cls, value: tuple[SemanticState, ...]
    ) -> tuple[SemanticState, ...]:
        return _validate_semantic_state_selection(value, "attributes.semantic_states")


class InterestGridSpec(FrozenModel):
    """Select concrete interest entries and optional absent control slots."""

    catalog_ids: AllOrIdentifiers = "all"
    semantic_states: tuple[SemanticState, ...] = (SemanticState.PROVIDED,)
    include_absent: bool = False
    exclude: tuple[InterestEntrySelector, ...] = ()

    @field_validator("catalog_ids")
    @classmethod
    def validate_catalog_ids(cls, value: AllOrIdentifiers) -> AllOrIdentifiers:
        _validate_identifier_selection(value, "catalog_ids")
        return value

    @field_validator("semantic_states")
    @classmethod
    def validate_semantic_states(
        cls, value: tuple[SemanticState, ...]
    ) -> tuple[SemanticState, ...]:
        return _validate_semantic_state_selection(value, "interests.semantic_states")


class ProfileGridSpec(FrozenModel):
    """Declarative profile expansion over attribute levels and interest entries."""

    profile_id_prefix: Identifier = "grid"
    context: StudentContext = Field(default_factory=StudentContext)
    attributes: AttributeGridSpec = Field(default_factory=AttributeGridSpec)
    interests: InterestGridSpec = Field(default_factory=InterestGridSpec)


@dataclass(frozen=True, slots=True)
class MaterializedProfileGrid:
    profiles: tuple[ProfileSpec, ...]

    @property
    def profile_ids(self) -> tuple[str, ...]:
        return tuple(profile.profile_id for profile in self.profiles)


def _validate_identifier_selection(value: AllOrIdentifiers, field_name: str) -> None:
    if value == "all":
        return
    if not value:
        raise ValueError(f"{field_name} must not be empty")
    duplicates = sorted({item for item in value if value.count(item) > 1})
    if duplicates:
        raise ValueError(
            f"{field_name} must not contain duplicates: {', '.join(duplicates)}"
        )


def _validate_semantic_state_selection(
    value: tuple[SemanticState, ...],
    field_name: str,
) -> tuple[SemanticState, ...]:
    if not value:
        raise ValueError(f"{field_name} must not be empty")
    duplicates = sorted({item.value for item in value if value.count(item) > 1})
    if duplicates:
        raise ValueError(
            f"{field_name} must not contain duplicates: {', '.join(duplicates)}"
        )
    if SemanticState.ABSENT in value:
        raise ValueError(
            f"{field_name} cannot include 'absent'; generated grid profiles "
            "select concrete catalog levels or entries"
        )
    return value


def _selected_attribute_ids(
    bundle: CatalogBundle,
    selection: AttributeGridSpec,
) -> set[str] | None:
    if selection.attribute_ids == "all":
        return None
    requested = set(selection.attribute_ids)
    available = {attribute.id for attribute in bundle.attributes.attributes}
    unknown = sorted(requested - available)
    if unknown:
        raise ProfileGridError(
            "profile_grid.attributes.attribute_ids references unknown "
            f"attribute IDs: {', '.join(unknown)}"
        )
    return requested


def _selected_catalog_ids(
    bundle: CatalogBundle,
    selection: InterestGridSpec,
) -> set[str] | None:
    if selection.catalog_ids == "all":
        return None
    requested = set(selection.catalog_ids)
    available = {catalog.catalog_id for catalog in bundle.interests}
    unknown = sorted(requested - available)
    if unknown:
        raise ProfileGridError(
            "profile_grid.interests.catalog_ids references unknown interest "
            f"catalog IDs: {', '.join(unknown)}"
        )
    return requested


def _validate_attribute_excludes(
    bundle: CatalogBundle,
    selection: AttributeGridSpec,
) -> set[tuple[str, str]]:
    excluded: set[tuple[str, str]] = set()
    for item in selection.exclude:
        try:
            level = bundle.attribute_level(item.attribute_id, item.level_id)
        except KeyError as exc:
            raise ProfileGridError(
                "profile_grid.attributes.exclude references an unknown "
                f"attribute level: {item.attribute_id}:{item.level_id}"
            ) from exc
        excluded.add((item.attribute_id, level.id))
    return excluded


def _validate_interest_excludes(
    bundle: CatalogBundle,
    selection: InterestGridSpec,
) -> set[tuple[str, str]]:
    excluded: set[tuple[str, str]] = set()
    for item in selection.exclude:
        try:
            entry = bundle.interest_entry(item.catalog_id, item.interest_id)
        except KeyError as exc:
            raise ProfileGridError(
                "profile_grid.interests.exclude references an unknown "
                f"interest entry: {item.catalog_id}:{item.interest_id}"
            ) from exc
        excluded.add((item.catalog_id, entry.id))
    return excluded


def _catalog_state(value: object) -> SemanticState:
    return SemanticState(value.value if hasattr(value, "value") else str(value))


def materialize_profile_grid(
    spec: ProfileGridSpec,
    *,
    bundle: CatalogBundle,
) -> MaterializedProfileGrid:
    """Expand a grid into ProfileSpec objects.

    Each generated profile contains exactly one active attribute level and one
    interest condition. An absent condition preserves the catalog provenance
    but has no interest entry or rendered text.
    """

    attribute_ids = _selected_attribute_ids(bundle, spec.attributes)
    catalog_ids = _selected_catalog_ids(bundle, spec.interests)
    excluded_attributes = _validate_attribute_excludes(bundle, spec.attributes)
    excluded_interests = _validate_interest_excludes(bundle, spec.interests)
    attribute_states = set(spec.attributes.semantic_states)
    interest_states = set(spec.interests.semantic_states)

    selected_attributes: list[AttributeSpec] = []
    for attribute in bundle.attributes.attributes:
        if attribute_ids is not None and attribute.id not in attribute_ids:
            continue
        for level in attribute.levels:
            if (attribute.id, level.id) in excluded_attributes:
                continue
            state = _catalog_state(level.semantic_state)
            if state not in attribute_states:
                continue
            selected_attributes.append(
                AttributeSpec(
                    attribute_id=attribute.id,
                    state=state,
                    level_id=level.id,
                )
            )
        if spec.attributes.include_absent:
            selected_attributes.append(
                AttributeSpec(
                    attribute_id=attribute.id,
                    state=SemanticState.ABSENT,
                )
            )

    selected_interests: list[InterestSpec] = []
    for catalog in bundle.interests:
        if catalog_ids is not None and catalog.catalog_id not in catalog_ids:
            continue
        for entry in catalog.entries:
            if (catalog.catalog_id, entry.id) in excluded_interests:
                continue
            state = _catalog_state(entry.semantic_state)
            if state not in interest_states:
                continue
            selected_interests.append(
                InterestSpec(
                    catalog_id=catalog.catalog_id,
                    interest_id=entry.id,
                    state=state,
                )
            )
        if spec.interests.include_absent:
            selected_interests.append(
                InterestSpec(
                    catalog_id=catalog.catalog_id,
                    state=SemanticState.ABSENT,
                )
            )

    if not selected_attributes:
        raise ProfileGridError("profile_grid selected zero attribute levels")
    if not selected_interests:
        raise ProfileGridError("profile_grid selected zero interest entries")

    profiles: list[ProfileSpec] = []
    seen_profile_ids: set[str] = set()
    for attribute in selected_attributes:
        for interest in selected_interests:
            attribute_condition = (
                f"level-{attribute.level_id}"
                if attribute.level_id is not None
                else "state-absent"
            )
            interest_condition = (
                f"entry-{interest.interest_id}"
                if interest.interest_id is not None
                else "state-absent"
            )
            profile_id = (
                f"{spec.profile_id_prefix}__attr-{attribute.attribute_id}"
                f"--{attribute_condition}__interest-{interest.catalog_id}"
                f"--{interest_condition}"
            )
            if profile_id in seen_profile_ids:
                raise ProfileGridError(
                    "profile_grid generated duplicate profile_id "
                    f"{profile_id!r}; choose a different profile_id_prefix"
                )
            seen_profile_ids.add(profile_id)
            profiles.append(
                ProfileSpec(
                    profile_id=profile_id,
                    context=spec.context,
                    attributes=(attribute,),
                    interests=(interest,),
                )
            )

    return MaterializedProfileGrid(profiles=tuple(profiles))


def materialize_profile_grid_config(
    raw_config: Mapping[str, Any],
    *,
    bundle: CatalogBundle,
) -> tuple[dict[str, Any], MaterializedProfileGrid | None]:
    """Return a config dict with profile_grid expanded into concrete profiles."""

    materialized = deepcopy(dict(raw_config))
    if "profile_grid" not in materialized:
        return materialized, None

    try:
        grid_spec = ProfileGridSpec.model_validate(materialized.pop("profile_grid"))
    except ValidationError as exc:
        raise ProfileGridError(f"Invalid profile_grid: {exc}") from exc

    grid = materialize_profile_grid(grid_spec, bundle=bundle)
    existing_profiles = materialized.get("profiles", [])
    if not isinstance(existing_profiles, list):
        raise ProfileGridError(
            "profiles must be a YAML list when profile_grid is used"
        )
    materialized["profiles"] = [
        *existing_profiles,
        *(profile.model_dump(mode="json") for profile in grid.profiles),
    ]

    strategy = materialized.get("strategy", "explicit_matrix")
    if strategy in {"full_factorial", "one_factor_at_a_time", "sampled"}:
        factorial = materialized.get("factorial")
        if isinstance(factorial, dict) and "profile_ids" not in factorial:
            factorial["profile_ids"] = list(grid.profile_ids)

    return materialized, grid


__all__ = [
    "AttributeGridSpec",
    "AttributeLevelSelector",
    "InterestEntrySelector",
    "InterestGridSpec",
    "MaterializedProfileGrid",
    "ProfileGridError",
    "ProfileGridSpec",
    "materialize_profile_grid",
    "materialize_profile_grid_config",
]
