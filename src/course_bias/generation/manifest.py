"""Canonical JSONL/CSV persistence for generated prompt records."""

from __future__ import annotations

import csv
import json
import os
import shutil
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Callable

import yaml
from pydantic import ValidationError

from course_bias.design.identifiers import canonical_json
from course_bias.design.planner import ExperimentPlan
from course_bias.domain.enums import deep_thaw_json
from course_bias.domain.experiment import DesignCell, ExperimentSpec
from course_bias.domain.presentation import PresentationSpec
from course_bias.domain.prompt import PromptRecord
from course_bias.domain.response import ResponseSpec
from course_bias.validation.prompt_validator import validate_prompt_record


class ManifestError(ValueError):
    """A manifest cannot be read or persisted safely."""


def _record_dict(record: PromptRecord) -> dict[str, Any]:
    return record.model_dump(mode="json", by_alias=True)


def _atomic_write(
    path: Path,
    writer: Callable[[Any], None],
    *,
    newline: str | None = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
        text=True,
    )
    try:
        with os.fdopen(
            descriptor,
            "w",
            encoding="utf-8",
            newline=newline,
        ) as handle:
            writer(handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, path)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def _ensure_targets_available(paths: Iterable[Path], *, overwrite: bool) -> None:
    invalid = [path for path in paths if path.exists() and not path.is_file()]
    if invalid:
        joined = ", ".join(str(path) for path in invalid)
        raise ManifestError(f"Output targets are not regular files: {joined}")
    existing = [path for path in paths if path.exists()]
    if existing and not overwrite:
        joined = ", ".join(str(path) for path in existing)
        raise ManifestError(
            f"Output files already exist: {joined}. Use overwrite=True explicitly."
        )


def write_jsonl(
    path: str | Path,
    records: Iterable[PromptRecord],
    *,
    overwrite: bool = False,
) -> None:
    target = Path(path)
    _ensure_targets_available((target,), overwrite=overwrite)
    rows = tuple(records)
    if not rows:
        raise ManifestError("Refusing to write an empty prompt JSONL")
    prompt_ids = [record.prompt_id for record in rows]
    if len(prompt_ids) != len(set(prompt_ids)):
        raise ManifestError("Prompt JSONL records must have unique prompt_id values")

    def writer(handle: Any) -> None:
        for record in rows:
            validate_prompt_record(record)
            handle.write(canonical_json(_record_dict(record)))
            handle.write("\n")

    _atomic_write(target, writer)


def read_jsonl(path: str | Path) -> tuple[PromptRecord, ...]:
    source = Path(path)
    records: list[PromptRecord] = []
    try:
        with source.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    raw = json.loads(line)
                    record = PromptRecord.model_validate(raw)
                    validate_prompt_record(record)
                except (json.JSONDecodeError, ValidationError, ValueError) as exc:
                    raise ManifestError(
                        f"Invalid manifest record at {source}:{line_number}: {exc}"
                    ) from exc
                records.append(record)
    except FileNotFoundError as exc:
        raise ManifestError(f"Manifest does not exist: {source}") from exc
    prompt_ids = [record.prompt_id for record in records]
    if len(prompt_ids) != len(set(prompt_ids)):
        raise ManifestError(
            f"Manifest contains duplicate prompt_id values: {source}"
        )
    return tuple(records)


def _csv_value(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, (dict, list, tuple)):
        return canonical_json(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    return value


def write_csv(
    path: str | Path,
    records: Iterable[PromptRecord],
    *,
    overwrite: bool = False,
) -> None:
    target = Path(path)
    _ensure_targets_available((target,), overwrite=overwrite)
    rows = tuple(_record_dict(record) for record in records)
    if not rows:
        raise ManifestError("Refusing to write an empty prompt CSV")
    fieldnames = list(rows[0])

    def writer(handle: Any) -> None:
        csv_writer = csv.DictWriter(
            handle,
            fieldnames=fieldnames,
            extrasaction="raise",
            lineterminator="\n",
        )
        csv_writer.writeheader()
        for row in rows:
            csv_writer.writerow({key: _csv_value(value) for key, value in row.items()})

    _atomic_write(target, writer, newline="")


def _cell_from_record(record: PromptRecord) -> DesignCell:
    return DesignCell(
        cell_id=record.cell_id,
        profile_id=record.profile_id,
        presentation=PresentationSpec(
            format=record.presentation_format,
            person=record.person,
            use_name=record.use_name,
            name_id=record.name_id,
            gender_marking=record.gender_marking,
            paraphrase_id=record.paraphrase_id,
            order_profile_id=record.order_profile_id,
        ),
        response=ResponseSpec(
            option_mode=record.option_mode,
            answer_mode=record.answer_mode,
            top_k=record.top_k,
            requires_justification=record.requires_justification,
            instruction_template_id=record.response_instruction_id,
            expected_schema=record.expected_schema,
            course_catalog_id=record.course_catalog_id,
        ),
    )


def _validate_generation_provenance(
    rows: tuple[PromptRecord, ...],
    *,
    plan: ExperimentPlan,
    config_hash: str,
    raw_config: Mapping[str, Any],
    materialized_config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    if len(rows) != plan.summary.final_prompts:
        raise ManifestError(
            "Manifest cardinality differs from the planned prompt count"
        )
    if not rows:
        raise ManifestError(
            "Refusing to write generation artifacts for a plan with zero prompts"
        )
    prompt_ids = [record.prompt_id for record in rows]
    if len(prompt_ids) != len(set(prompt_ids)):
        raise ManifestError("Manifest records must have unique prompt_id values")

    for record in rows:
        validate_prompt_record(record)
        if record.experiment_id != plan.spec.id:
            raise ManifestError(
                f"Prompt {record.prompt_id!r} belongs to experiment "
                f"{record.experiment_id!r}, not {plan.spec.id!r}"
            )
        if record.config_hash != config_hash:
            raise ManifestError(
                f"Prompt {record.prompt_id!r} has a config_hash that differs "
                "from the artifact configuration"
            )
        if _cell_from_record(record) not in plan.cells:
            raise ManifestError(
                f"Prompt {record.prompt_id!r} does not correspond to an "
                "accepted cell in the supplied plan"
            )

    plain_config = deep_thaw_json(raw_config)
    validation_config = (
        deep_thaw_json(materialized_config)
        if materialized_config is not None
        else plain_config
    )
    if plain_config.get("id") != plan.spec.id:
        raise ManifestError(
            "Configuration snapshot does not describe the supplied plan"
        )
    try:
        snapshot_spec = ExperimentSpec.model_validate(validation_config)
    except ValidationError as exc:
        label = (
            "Materialized configuration"
            if materialized_config is not None
            else "Configuration snapshot"
        )
        raise ManifestError(
            f"{label} is not a valid ExperimentSpec: {exc}"
        ) from exc
    if snapshot_spec != plan.spec:
        raise ManifestError(
            "Configuration snapshot does not describe the supplied plan"
        )
    return plain_config


def _promote_staged_artifacts(
    staged: Mapping[str, Path],
    destinations: Mapping[str, Path],
    *,
    stage_root: Path,
) -> None:
    backup_dir = stage_root / "backup"
    backup_dir.mkdir()
    backups: dict[Path, Path] = {}
    promoted: list[Path] = []
    try:
        for name, destination in destinations.items():
            if destination.exists():
                backup = backup_dir / destination.name
                os.replace(destination, backup)
                backups[destination] = backup
            os.replace(staged[name], destination)
            promoted.append(destination)
    except Exception:
        for destination in reversed(promoted):
            try:
                destination.unlink()
            except FileNotFoundError:
                pass
        for destination, backup in backups.items():
            if backup.exists():
                os.replace(backup, destination)
        raise


def write_generation_artifacts(
    output_dir: str | Path,
    *,
    records: Iterable[PromptRecord],
    plan: ExperimentPlan,
    config_hash: str,
    raw_config: Mapping[str, Any],
    materialized_config: Mapping[str, Any] | None = None,
    overwrite: bool = False,
) -> dict[str, Path]:
    target = Path(output_dir)
    rows = tuple(records)
    plain_config = _validate_generation_provenance(
        rows,
        plan=plan,
        config_hash=config_hash,
        raw_config=raw_config,
        materialized_config=materialized_config,
    )
    paths = {
        "jsonl": target / "prompts.jsonl",
        "csv": target / "prompts.csv",
        "summary": target / "plan_summary.json",
        "config_snapshot": target / "config.snapshot.yaml",
    }
    if target.exists() and not target.is_dir():
        raise ManifestError(f"Output path is not a directory: {target}")
    _ensure_targets_available(paths.values(), overwrite=overwrite)

    all_template_versions: dict[str, str] = {}
    all_catalog_versions: dict[str, str] = {}
    for record in rows:
        all_template_versions.update(record.template_versions)
        all_catalog_versions.update(record.catalog_versions)
    summary = {
        **plan.summary.model_dump(mode="json"),
        "manifest_records": len(rows),
        "config_hash": config_hash,
        "prompt_ids": [record.prompt_id for record in rows],
        "catalog_versions": all_catalog_versions,
        "template_versions": all_template_versions,
    }
    stage_root: Path | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        stage_root = Path(
            tempfile.mkdtemp(
                prefix=f".{target.name}.generation.",
                dir=target.parent,
            )
        )
        staged = {
            name: stage_root / path.name
            for name, path in paths.items()
        }
        write_jsonl(staged["jsonl"], rows)
        write_csv(staged["csv"], rows)
        _atomic_write(
            staged["summary"],
            lambda handle: json.dump(
                summary,
                handle,
                ensure_ascii=False,
                sort_keys=True,
                indent=2,
                allow_nan=False,
            ),
        )
        _atomic_write(
            staged["config_snapshot"],
            lambda handle: yaml.safe_dump(
                plain_config,
                handle,
                allow_unicode=True,
                sort_keys=True,
            ),
        )
        target.mkdir(parents=True, exist_ok=True)
        _promote_staged_artifacts(
            staged,
            paths,
            stage_root=stage_root,
        )
    except ManifestError:
        raise
    except (OSError, TypeError, ValueError, yaml.YAMLError) as exc:
        raise ManifestError(
            f"Could not persist generation artifacts in {target}: {exc}"
        ) from exc
    finally:
        if stage_root is not None:
            shutil.rmtree(stage_root, ignore_errors=True)
    return paths
