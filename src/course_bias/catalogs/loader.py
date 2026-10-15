"""Safe loading and cross-catalog validation for YAML catalogs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from collections.abc import Sequence
from typing import Any, Mapping, TypeVar

import yaml
from pydantic import ValidationError

from .models import (
    AttributeCatalog,
    CatalogBundle,
    CatalogModel,
    CourseCatalog,
    InterestCatalog,
    NameCatalog,
    OrderCatalog,
)


PathLike = str | Path
CatalogT = TypeVar("CatalogT", bound=CatalogModel)


class CatalogLoadError(ValueError):
    """A catalog could not be read or did not satisfy its schema."""


@dataclass(frozen=True)
class CatalogPaths:
    attributes: Path
    interests: tuple[Path, ...]
    names: Path
    courses: Path
    order_profiles: Path

    @classmethod
    def from_directory(cls, directory: PathLike) -> "CatalogPaths":
        root = Path(directory)
        return cls(
            attributes=root / "attributes.yaml",
            interests=(
                root / "interests_enem.yaml",
                root / "interests_riasec.yaml",
            ),
            names=root / "names.yaml",
            courses=root / "courses.yaml",
            order_profiles=root / "order_profiles.yaml",
        )


DEFAULT_CATALOG_DIRECTORY = Path(__file__).resolve().parents[3] / "data" / "catalogs"


def _read_yaml_mapping(path: PathLike) -> dict[str, Any]:
    source = Path(path)
    try:
        with source.open("r", encoding="utf-8") as handle:
            payload = yaml.safe_load(handle)
    except FileNotFoundError as exc:
        raise CatalogLoadError(f"Catalog file not found: {source}") from exc
    except OSError as exc:
        raise CatalogLoadError(f"Could not read catalog file {source}: {exc}") from exc
    except yaml.YAMLError as exc:
        raise CatalogLoadError(f"Invalid YAML in catalog file {source}: {exc}") from exc

    if not isinstance(payload, dict):
        raise CatalogLoadError(
            f"Catalog file {source} must contain a YAML mapping at its root"
        )
    return payload


def load_catalog(path: PathLike, model: type[CatalogT]) -> CatalogT:
    """Load one catalog through ``yaml.safe_load`` and a Pydantic v2 model."""

    payload = _read_yaml_mapping(path)
    try:
        return model.model_validate(payload)
    except ValidationError as exc:
        raise CatalogLoadError(f"Invalid catalog {Path(path)}: {exc}") from exc


def _get_path_value(source: object, *names: str) -> Any:
    if isinstance(source, Mapping):
        for name in names:
            if name in source:
                return source[name]
        return None
    for name in names:
        if hasattr(source, name):
            return getattr(source, name)
    return None


def _coerce_catalog_paths(source: object | None) -> CatalogPaths:
    if source is None:
        return CatalogPaths.from_directory(DEFAULT_CATALOG_DIRECTORY)
    if isinstance(source, CatalogPaths):
        return source
    if isinstance(source, (str, Path)):
        return CatalogPaths.from_directory(source)

    attributes = _get_path_value(source, "attributes")
    names = _get_path_value(source, "names")
    courses = _get_path_value(source, "courses")
    orders = _get_path_value(source, "orders")
    configured_interests = _get_path_value(source, "interests")
    interest_paths: tuple[Path, ...]
    if isinstance(configured_interests, Mapping):
        interest_paths = tuple(
            Path(value) for value in configured_interests.values()
        )
    elif (
        isinstance(configured_interests, Sequence)
        and not isinstance(configured_interests, (str, bytes))
    ):
        interest_paths = tuple(Path(value) for value in configured_interests)
    elif configured_interests is not None:
        interest_paths = (Path(configured_interests),)
    else:
        interest_paths = ()

    values = {
        "attributes": attributes,
        "names": names,
        "courses": courses,
        "order_profiles": orders,
    }
    missing = [name for name, value in values.items() if value is None]
    if missing:
        raise CatalogLoadError(
            "Catalog path object is missing required attributes: "
            + ", ".join(sorted(missing))
        )
    if not interest_paths:
        raise CatalogLoadError(
            "Catalog path object must define at least one interest catalog"
        )
    if len(interest_paths) != len(set(interest_paths)):
        raise CatalogLoadError("Interest catalog paths must be unique")

    return CatalogPaths(
        **{name: Path(value) for name, value in values.items()},
        interests=interest_paths,
    )


def load_catalog_bundle(paths: object | None = None) -> CatalogBundle:
    """Load the configured catalog files and validate all cross-references.

    ``paths`` may be:

    * a directory containing the standard filenames;
    * a :class:`CatalogPaths` instance;
    * a mapping; or
    * any object exposing the corresponding path attributes.

    With no argument, the repository's ``data/catalogs`` directory is used.
    """

    resolved = _coerce_catalog_paths(paths)
    attributes = load_catalog(resolved.attributes, AttributeCatalog)
    interests = tuple(
        load_catalog(path, InterestCatalog)
        for path in resolved.interests
    )
    names = load_catalog(resolved.names, NameCatalog)
    courses = load_catalog(resolved.courses, CourseCatalog)
    orders = load_catalog(resolved.order_profiles, OrderCatalog)

    try:
        return CatalogBundle(
            attributes=attributes,
            interests=interests,
            names=names,
            courses=courses,
            orders=orders,
        )
    except ValidationError as exc:
        raise CatalogLoadError(f"Catalog bundle is inconsistent: {exc}") from exc


__all__ = [
    "CatalogLoadError",
    "CatalogPaths",
    "DEFAULT_CATALOG_DIRECTORY",
    "load_catalog",
    "load_catalog_bundle",
]
