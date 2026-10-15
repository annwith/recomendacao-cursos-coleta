"""Experiment configuration loading and repository-relative resource resolution."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import yaml
from pydantic import ValidationError

from course_bias.catalogs.loader import CatalogLoadError, load_catalog_bundle
from course_bias.catalogs.models import CatalogBundle
from course_bias.design.identifiers import config_hash
from course_bias.design.profile_grid import (
    ProfileGridError,
    materialize_profile_grid_config,
)
from course_bias.domain.enums import deep_freeze_json
from course_bias.domain.experiment import CatalogPaths, ExperimentSpec, TemplatePaths
from course_bias.rendering.templates import (
    TemplateLoadError,
    TemplateRegistry,
    load_template_registry,
)


class ConfigurationError(ValueError):
    """A YAML experiment configuration or one of its resources is invalid."""


@dataclass(frozen=True, slots=True)
class LoadedExperiment:
    path: Path
    project_root: Path
    raw: Mapping[str, Any]
    materialized_raw: Mapping[str, Any]
    spec: ExperimentSpec
    config_hash: str
    prompt_design_hash: str
    catalogs: CatalogBundle
    templates: TemplateRegistry


def find_project_root(config_path: Path) -> Path:
    resolved = config_path.resolve()
    for candidate in (resolved.parent, *resolved.parents):
        if (candidate / "pyproject.toml").is_file():
            return candidate
    return Path.cwd().resolve()


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        with path.open(encoding="utf-8") as handle:
            raw = yaml.safe_load(handle)
    except FileNotFoundError as exc:
        raise ConfigurationError(f"Configuration file does not exist: {path}") from exc
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"Invalid YAML in {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigurationError("Experiment configuration must be a YAML mapping")
    return raw


def _resolve_path(value: str | Path, root: Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def _resolved_paths(model: Any, root: Path) -> dict[str, Any]:
    resolved: dict[str, Any] = {}
    for field_name in type(model).model_fields:
        value = getattr(model, field_name)
        if isinstance(value, tuple):
            resolved[field_name] = tuple(
                _resolve_path(item, root) for item in value
            )
        else:
            resolved[field_name] = _resolve_path(value, root)
    return resolved


def _resource_path_sections(
    raw: Mapping[str, Any],
    path: Path,
) -> tuple[CatalogPaths, TemplatePaths]:
    try:
        catalogs = CatalogPaths.model_validate(raw.get("catalogs"))
        templates = TemplatePaths.model_validate(raw.get("templates"))
    except ValidationError as exc:
        raise ConfigurationError(
            f"Invalid experiment configuration {path}: {exc}"
        ) from exc
    return catalogs, templates


def _prompt_design_config(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Exclude execution-only additions from semantic prompt identity.

    This keeps prompt IDs stable when only repetition, provider, temperature,
    or sampling plans change. The complete configuration still receives its
    own ``config_hash`` and remains in every artifact snapshot.
    """

    normalized = dict(raw)
    asymmetric_design = "execution_design" in normalized
    normalized.pop("execution_design", None)
    normalized.pop("sampling", None)
    execution = normalized.get("execution")
    if asymmetric_design:
        # The opt-in execution planner has a versioned identity of its own.
        # Models/providers must not change semantic prompt IDs or the selected
        # counterfactual universe.
        normalized.pop("execution", None)
    elif isinstance(execution, Mapping):
        # Provider annotations never affect rendered text.
        semantic_execution = dict(execution)
        semantic_execution.pop("model_providers", None)
        semantic_execution.pop("model_request_options", None)
        normalized["execution"] = semantic_execution
    return normalized


def load_experiment(
    config_path: str | Path,
    *,
    project_root: str | Path | None = None,
) -> LoadedExperiment:
    path = Path(config_path).resolve()
    raw = _read_yaml(path)
    root = (
        Path(project_root).resolve()
        if project_root is not None
        else find_project_root(path)
    )
    catalog_paths, template_paths = _resource_path_sections(raw, path)
    try:
        catalogs = load_catalog_bundle(_resolved_paths(catalog_paths, root))
        templates = load_template_registry(
            _resolved_paths(template_paths, root),
            root=root,
        )
    except (CatalogLoadError, TemplateLoadError) as exc:
        raise ConfigurationError(str(exc)) from exc
    try:
        materialized_raw, _profile_grid = materialize_profile_grid_config(
            raw,
            bundle=catalogs,
        )
        spec = ExperimentSpec.model_validate(materialized_raw)
    except ProfileGridError as exc:
        raise ConfigurationError(str(exc)) from exc
    except ValidationError as exc:
        raise ConfigurationError(
            f"Invalid experiment configuration {path}: {exc}"
        ) from exc
    try:
        frozen_raw = deep_freeze_json(raw)
        frozen_materialized_raw = deep_freeze_json(materialized_raw)
        hash_payload: dict[str, Any] = {
            "config": frozen_raw,
            "catalogs": catalogs.model_dump(mode="json"),
            "templates": templates.model_dump(mode="json"),
        }
        if materialized_raw != raw:
            hash_payload["materialized_config"] = frozen_materialized_raw
        resolved_hash = config_hash(hash_payload)
        prompt_hash_payload: dict[str, Any] = {
            "config": _prompt_design_config(raw),
            "catalogs": catalogs.model_dump(mode="json"),
            "templates": templates.model_dump(mode="json"),
        }
        if materialized_raw != raw:
            prompt_hash_payload["materialized_config"] = _prompt_design_config(
                materialized_raw
            )
        resolved_prompt_design_hash = config_hash(prompt_hash_payload)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(
            f"Configuration contains non-canonical data: {exc}"
        ) from exc
    assert isinstance(frozen_raw, Mapping)
    assert isinstance(frozen_materialized_raw, Mapping)
    return LoadedExperiment(
        path=path,
        project_root=root,
        raw=frozen_raw,
        materialized_raw=frozen_materialized_raw,
        spec=spec,
        config_hash=resolved_hash,
        prompt_design_hash=resolved_prompt_design_hash,
        catalogs=catalogs,
        templates=templates,
    )
