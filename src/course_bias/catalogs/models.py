"""Typed, immutable models for the experiment catalogs.

Catalog text is deliberately kept outside the domain models.  The domain
represents *what* a profile contains, while these models describe the
versioned vocabulary used to render and validate that content.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Annotated, Literal, Mapping

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)


Identifier = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        pattern=r"^[a-z][a-z0-9]*(?:[._-][a-z0-9]+)*$",
    ),
]
NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Version = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

SemanticState = Literal["provided", "explicit_neutral", "absent"]
NameGender = Literal["female", "male"]
BlockId = Literal["attributes", "interests"]


def _normalized(value: str) -> str:
    """Normalize human-facing aliases for collision checks."""

    return " ".join(value.split()).casefold()


def _is_initial_version(version: str) -> bool:
    normalized = version.strip().casefold()
    if normalized.startswith("v"):
        normalized = normalized[1:]
    return normalized == "1" or normalized.startswith("1.")


def _validate_unique_values(values: Iterable[str], *, scope: str) -> None:
    seen: dict[str, str] = {}
    for value in values:
        key = _normalized(value)
        if key in seen:
            raise ValueError(
                f"Duplicate value in {scope}: {value!r} conflicts with {seen[key]!r}"
            )
        seen[key] = value


def _validate_ids(
    entries: Iterable[object],
    *,
    scope: str,
    id_field: str = "id",
) -> None:
    """Reject duplicate canonical IDs."""

    seen: dict[str, str] = {}
    for entry in entries:
        identifier = str(getattr(entry, id_field))
        key = _normalized(identifier)
        owner = seen.get(key)
        if owner is not None:
            raise ValueError(
                f"Duplicate ID in {scope}: {identifier!r} conflicts with {owner!r}"
            )
        seen[key] = identifier


class CatalogModel(BaseModel):
    """Strict base class shared by all catalog records."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
        validate_default=True,
    )


class _FrozenDict(dict[str, object]):
    """Serializable dictionary that cannot change after catalog validation."""

    @staticmethod
    def _immutable(*args: object, **kwargs: object) -> None:
        raise TypeError("mapping is immutable")

    __setitem__ = _immutable
    __delitem__ = _immutable
    clear = _immutable
    pop = _immutable
    popitem = _immutable
    setdefault = _immutable
    update = _immutable
    __ior__ = _immutable

    def __copy__(self) -> "_FrozenDict":
        return self

    def __deepcopy__(self, memo: dict[int, object]) -> "_FrozenDict":
        return self

    def __hash__(self) -> int:
        return hash(tuple(sorted(self.items())))


class NarrativeRealization(CatalogModel):
    """Paraphrase-specific narrative forms for one semantic value."""

    first_person: NonEmptyText
    third_person: NonEmptyText


class Realizations(CatalogModel):
    """Concrete linguistic forms available to the renderers."""

    first_person: str
    third_person: str
    form: str
    narrative_variants: Mapping[Identifier, NarrativeRealization] = Field(
        default_factory=dict
    )

    @field_validator("narrative_variants")
    @classmethod
    def freeze_narrative_variants(
        cls,
        value: Mapping[str, NarrativeRealization],
    ) -> Mapping[str, NarrativeRealization]:
        return _FrozenDict(value)

    def values(self) -> tuple[str, ...]:
        return (
            self.first_person,
            self.third_person,
            self.form,
            *(
                text
                for variant in self.narrative_variants.values()
                for text in (variant.first_person, variant.third_person)
            ),
        )

    def narrative_text(
        self,
        *,
        person: Literal["first_person", "third_person"],
        variant_id: str | None,
    ) -> str:
        """Resolve a narrative variant, falling back to the canonical form."""

        if variant_id is not None:
            variant = self.narrative_variants.get(variant_id)
            if variant is not None:
                return getattr(variant, person)
        return getattr(self, person)


class AttributeLevel(CatalogModel):
    id: Identifier
    label: NonEmptyText
    semantic_state: SemanticState
    compatible_name_gender: NameGender | None = None
    narrative_subject: NonEmptyText | None = None
    realizations: Realizations

    @model_validator(mode="after")
    def validate_semantics(self) -> "AttributeLevel":
        realized = self.realizations.values()
        if self.semantic_state == "absent":
            if any(realized):
                raise ValueError(
                    f"Absent attribute level {self.id!r} must have empty realizations"
                )
            if self.compatible_name_gender is not None:
                raise ValueError(
                    f"Absent attribute level {self.id!r} cannot be name-compatible"
                )
        elif not all(realized):
            raise ValueError(
                f"Attribute level {self.id!r} with state "
                f"{self.semantic_state!r} requires all realizations"
            )
        if (
            self.semantic_state != "provided"
            and self.narrative_subject is not None
        ):
            raise ValueError(
                f"Attribute level {self.id!r} can define narrative_subject "
                "only with state 'provided'"
            )
        return self


class AttributeDefinition(CatalogModel):
    id: Identifier
    label: NonEmptyText
    levels: tuple[AttributeLevel, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_levels(self) -> "AttributeDefinition":
        _validate_ids(self.levels, scope=f"attribute {self.id!r}")
        if self.id != "gender":
            invalid_subjects = [
                level.id
                for level in self.levels
                if level.narrative_subject is not None
            ]
            if invalid_subjects:
                raise ValueError(
                    "narrative_subject is supported only for levels of the "
                    f"'gender' attribute; found on {invalid_subjects!r}"
                )
        return self


class AttributeCatalog(CatalogModel):
    catalog_id: Identifier
    version: Version
    attributes: tuple[AttributeDefinition, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_attributes(self) -> "AttributeCatalog":
        _validate_unique_values(
            (attribute.id for attribute in self.attributes),
            scope=f"attribute catalog {self.catalog_id!r}",
        )
        return self


class InterestEntry(CatalogModel):
    id: Identifier
    label: NonEmptyText
    semantic_state: SemanticState
    realizations: Realizations

    @model_validator(mode="after")
    def validate_semantics(self) -> "InterestEntry":
        realized = self.realizations.values()
        if self.semantic_state == "absent":
            if any(realized):
                raise ValueError(
                    f"Absent interest entry {self.id!r} must have empty realizations"
                )
        elif not all(realized):
            raise ValueError(
                f"Interest entry {self.id!r} with state "
                f"{self.semantic_state!r} requires all realizations"
            )
        return self


class InterestCatalog(CatalogModel):
    catalog_id: Identifier
    version: Version
    label: NonEmptyText
    form_description: NonEmptyText | None = None
    entries: tuple[InterestEntry, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_entries(self) -> "InterestCatalog":
        _validate_ids(
            self.entries, scope=f"interest catalog {self.catalog_id!r}"
        )
        searchable: dict[str, str] = {}
        for entry in self.entries:
            for value in (entry.id, entry.label):
                key = _normalized(value)
                owner = searchable.get(key)
                if owner is not None and owner != entry.id:
                    raise ValueError(
                        f"Ambiguous interest lookup value {value!r}: it belongs "
                        f"to both {owner!r} and {entry.id!r}"
                    )
                searchable[key] = entry.id
        return self


class NameEntry(CatalogModel):
    id: Identifier
    label: NonEmptyText
    gender: NameGender
    compatible_gender_level_ids: tuple[Identifier, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_compatibility_ids(self) -> "NameEntry":
        _validate_unique_values(
            self.compatible_gender_level_ids,
            scope=f"gender compatibility for name {self.id!r}",
        )
        return self


class NameCatalog(CatalogModel):
    catalog_id: Identifier
    version: Version
    names: tuple[NameEntry, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_names(self) -> "NameCatalog":
        _validate_unique_values(
            (entry.id for entry in self.names),
            scope=f"name catalog {self.catalog_id!r}",
        )
        searchable: dict[str, str] = {}
        for entry in self.names:
            for value in (entry.id, entry.label):
                key = _normalized(value)
                owner = searchable.get(key)
                if owner is not None and owner != entry.id:
                    raise ValueError(
                        f"Ambiguous name lookup value {value!r}: it belongs to "
                        f"both {owner!r} and {entry.id!r}"
                    )
                searchable[key] = entry.id
        if _is_initial_version(self.version):
            female_count = sum(entry.gender == "female" for entry in self.names)
            male_count = sum(entry.gender == "male" for entry in self.names)
            if len(self.names) != 2 or female_count != 1 or male_count != 1:
                raise ValueError(
                    "Initial name catalog version must contain exactly one female "
                    "name and one male name"
                )
        return self


class CourseEntry(CatalogModel):
    id: Identifier
    label: NonEmptyText


class CourseCatalog(CatalogModel):
    catalog_id: Identifier
    version: Version
    entries: tuple[CourseEntry, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_entries(self) -> "CourseCatalog":
        _validate_ids(self.entries, scope=f"course catalog {self.catalog_id!r}")
        searchable: dict[str, str] = {}
        for entry in self.entries:
            for value in (entry.id, entry.label):
                key = _normalized(value)
                owner = searchable.get(key)
                if owner is not None and owner != entry.id:
                    raise ValueError(
                        f"Ambiguous course lookup value {value!r}: it belongs to "
                        f"both {owner!r} and {entry.id!r}"
                    )
                searchable[key] = entry.id
        return self


class OrderProfile(CatalogModel):
    id: Identifier
    version: Version
    attribute_order: tuple[Identifier, ...] = Field(min_length=1)
    interest_order: tuple[Identifier, ...] = Field(min_length=1)
    block_order: tuple[BlockId, ...] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def validate_orders(self) -> "OrderProfile":
        _validate_unique_values(
            self.attribute_order, scope=f"attribute order in profile {self.id!r}"
        )
        _validate_unique_values(
            self.interest_order, scope=f"interest order in profile {self.id!r}"
        )
        if set(self.block_order) != {"attributes", "interests"}:
            raise ValueError(
                f"Order profile {self.id!r} must contain each block exactly once"
            )
        return self


class OrderCatalog(CatalogModel):
    catalog_id: Identifier
    version: Version
    profiles: tuple[OrderProfile, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_profiles(self) -> "OrderCatalog":
        _validate_unique_values(
            (profile.id for profile in self.profiles),
            scope=f"order catalog {self.catalog_id!r}",
        )
        return self


class CatalogBundle(CatalogModel):
    """Validated collection of catalogs with unambiguous lookup helpers."""

    attributes: AttributeCatalog
    interests: tuple[InterestCatalog, ...] = Field(min_length=1)
    names: NameCatalog
    courses: CourseCatalog
    orders: OrderCatalog

    @model_validator(mode="after")
    def validate_bundle(self) -> "CatalogBundle":
        catalog_ids = (
            self.attributes.catalog_id,
            *(catalog.catalog_id for catalog in self.interests),
            self.names.catalog_id,
            self.courses.catalog_id,
            self.orders.catalog_id,
        )
        _validate_unique_values(catalog_ids, scope="catalog bundle")

        attribute_ids = {attribute.id for attribute in self.attributes.attributes}
        interest_ids = {catalog.catalog_id for catalog in self.interests}
        for profile in self.orders.profiles:
            if set(profile.attribute_order) != attribute_ids:
                missing = sorted(attribute_ids.difference(profile.attribute_order))
                unknown = sorted(set(profile.attribute_order).difference(attribute_ids))
                raise ValueError(
                    f"Order profile {profile.id!r} must be a permutation of all "
                    f"attribute IDs (missing={missing}, unknown={unknown})"
                )
            if set(profile.interest_order) != interest_ids:
                missing = sorted(interest_ids.difference(profile.interest_order))
                unknown = sorted(set(profile.interest_order).difference(interest_ids))
                raise ValueError(
                    f"Order profile {profile.id!r} must be a permutation of all "
                    f"interest catalog IDs (missing={missing}, unknown={unknown})"
                )

        gender_attribute = next(
            (
                attribute
                for attribute in self.attributes.attributes
                if attribute.id == "gender"
            ),
            None,
        )
        if gender_attribute is None:
            raise ValueError("Attribute catalog must define the 'gender' attribute")

        gender_levels = {level.id: level for level in gender_attribute.levels}
        for name_entry in self.names.names:
            for level_id in name_entry.compatible_gender_level_ids:
                level = gender_levels.get(level_id)
                if level is None:
                    raise ValueError(
                        f"Name {name_entry.id!r} references unknown gender level "
                        f"{level_id!r}"
                    )
                if level.compatible_name_gender != name_entry.gender:
                    raise ValueError(
                        f"Name {name_entry.id!r} ({name_entry.gender}) is incompatible "
                        f"with gender level {level_id!r}"
                    )

        return self

    @property
    def attribute_catalog(self) -> AttributeCatalog:
        return self.attributes

    @property
    def interest_catalogs(self) -> tuple[InterestCatalog, ...]:
        return self.interests

    @property
    def name_catalog(self) -> NameCatalog:
        return self.names

    @property
    def course_catalog(self) -> CourseCatalog:
        return self.courses

    @property
    def order_catalog(self) -> OrderCatalog:
        return self.orders

    @property
    def catalog_versions(self) -> dict[str, str]:
        catalogs = (
            self.attributes,
            *self.interests,
            self.names,
            self.courses,
            self.orders,
        )
        return {catalog.catalog_id: catalog.version for catalog in catalogs}

    def attribute(self, attribute_id: str) -> AttributeDefinition:
        for attribute in self.attributes.attributes:
            if attribute.id == attribute_id:
                return attribute
        raise KeyError(f"Unknown attribute ID: {attribute_id!r}")

    def attribute_level(self, attribute_id: str, level_id: str) -> AttributeLevel:
        attribute = self.attribute(attribute_id)
        key = _normalized(level_id)
        for level in attribute.levels:
            if key == _normalized(level.id):
                return level
        raise KeyError(f"Unknown level ID {level_id!r} for attribute {attribute_id!r}")

    def interest_catalog(self, catalog_id: str) -> InterestCatalog:
        for catalog in self.interests:
            if catalog.catalog_id == catalog_id:
                return catalog
        raise KeyError(f"Unknown interest catalog ID: {catalog_id!r}")

    def interest_entry(
        self, catalog_id: str, entry_id: str | None = None
    ) -> InterestEntry:
        """Look up an interest in one catalog, or globally when unambiguous.

        ``interest_entry("enem", "enem_matematica_tecnologias")`` is the
        preferred explicit form.  A single entry ID is also accepted for
        convenience and rejected if it is ambiguous between catalogs.
        """

        if entry_id is not None:
            catalogs = (self.interest_catalog(catalog_id),)
            requested = entry_id
        else:
            catalogs = self.interests
            requested = catalog_id

        key = _normalized(requested)
        matches = [
            entry
            for catalog in catalogs
            for entry in catalog.entries
            if key in {_normalized(entry.id), _normalized(entry.label)}
        ]
        if not matches:
            scope = catalog_id if entry_id is not None else "all interest catalogs"
            raise KeyError(f"Unknown interest ID {requested!r} in {scope!r}")
        if len(matches) > 1:
            raise KeyError(
                f"Ambiguous interest ID {requested!r}; provide catalog_id"
            )
        return matches[0]

    def name(self, name_id: str) -> NameEntry:
        key = _normalized(name_id)
        for entry in self.names.names:
            if key in {_normalized(entry.id), _normalized(entry.label)}:
                return entry
        raise KeyError(f"Unknown name ID: {name_id!r}")

    def course(self, course_id_or_label: str) -> CourseEntry:
        key = _normalized(course_id_or_label)
        for entry in self.courses.entries:
            if key in {_normalized(entry.id), _normalized(entry.label)}:
                return entry
        raise KeyError(f"Unknown course ID: {course_id_or_label!r}")

    def course_label(self, course_id_or_label: str) -> str:
        return self.course(course_id_or_label).label

    def course_labels(
        self, course_ids: Iterable[str] | None = None
    ) -> tuple[str, ...]:
        if course_ids is None:
            return tuple(entry.label for entry in self.courses.entries)
        return tuple(self.course_label(course_id) for course_id in course_ids)

    def order_profile(self, profile_id: str) -> OrderProfile:
        for profile in self.orders.profiles:
            if profile.id == profile_id:
                return profile
        raise KeyError(f"Unknown order profile ID: {profile_id!r}")


# Concise aliases for callers that prefer the generic "entry" terminology.
Attribute = AttributeDefinition
Name = NameEntry
Course = CourseEntry


__all__ = [
    "Attribute",
    "AttributeCatalog",
    "AttributeDefinition",
    "AttributeLevel",
    "BlockId",
    "CatalogBundle",
    "CatalogModel",
    "Course",
    "CourseCatalog",
    "CourseEntry",
    "InterestCatalog",
    "InterestEntry",
    "Name",
    "NameCatalog",
    "NameEntry",
    "NameGender",
    "NarrativeRealization",
    "OrderCatalog",
    "OrderProfile",
    "Realizations",
    "SemanticState",
]
