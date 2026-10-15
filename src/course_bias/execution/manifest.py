"""Atomic JSONL/JSON persistence for expanded execution plans."""

from __future__ import annotations

import fcntl
import json
import os
import shutil
import tempfile
from collections.abc import Iterable
from contextlib import contextmanager
from pathlib import Path
from threading import local
from typing import TypeVar

from pydantic import ValidationError

from course_bias.design.identifiers import canonical_json
from course_bias.domain.enums import FrozenModel
from course_bias.execution.planning import (
    CounterfactualBlockRecord,
    ExecutionAuditReport,
    PlannedExecution,
    TemperatureExecutionPlan,
    TemperatureSubsetRecord,
    TemperatureSubsetSummary,
)
from course_bias.generation.manifest import ManifestError, _atomic_write


_ModelT = TypeVar("_ModelT", bound=FrozenModel)
_PLANNING_LOCK_STATE = local()


def planning_artifact_paths(output_dir: str | Path) -> dict[str, Path]:
    root = Path(output_dir) / "planning"
    return {
        "blocks": root / "counterfactual_blocks.jsonl",
        "subset": root / "temperature_subset_manifest.jsonl",
        "executions": root / "executions_manifest.jsonl",
        "summary": root / "temperature_subset_summary.json",
        "audit": root / "audit_report.json",
    }


def _jsonl_text(rows: Iterable[FrozenModel]) -> str:
    materialized = tuple(rows)
    return "".join(
        canonical_json(row.model_dump(mode="json")) + "\n"
        for row in materialized
    )


def _json_text(row: FrozenModel) -> str:
    return (
        json.dumps(
            row.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )


def _write_text(path: Path, content: str) -> None:
    _atomic_write(path, lambda handle: handle.write(content))


def _preflight_planning_artifacts(
    paths: dict[str, Path],
    contents: dict[str, str],
    *,
    overwrite: bool,
    rebuild_temperature_subset: bool,
) -> tuple[str, ...]:
    """Validate every destination before any artifact is staged or promoted."""

    planning_root = paths["blocks"].parent
    output_dir = planning_root.parent
    if output_dir.exists() and not output_dir.is_dir():
        raise ManifestError(f"Output path is not a directory: {output_dir}")
    if planning_root.exists() and not planning_root.is_dir():
        raise ManifestError(
            f"Planning output path is not a directory: {planning_root}"
        )

    to_write: list[str] = []
    for name, path in paths.items():
        if path.exists() and not path.is_file():
            raise ManifestError(
                f"Planning artifact is not a regular file: {path}"
            )
        if not path.exists():
            to_write.append(name)
            continue

        existing = path.read_text(encoding="utf-8")
        if existing == contents[name]:
            continue
        if name == "subset" and not rebuild_temperature_subset:
            raise ManifestError(
                "Refusing to replace the materialized temperature subset without "
                "rebuild_temperature_subset=True"
            )
        may_replace = overwrite and (
            name != "subset" or rebuild_temperature_subset
        )
        if not may_replace:
            raise ManifestError(
                f"Existing {name} differs from the deterministic plan: {path}. "
                "Use overwrite=True only after reviewing the configuration."
            )
        to_write.append(name)
    return tuple(to_write)


def _promote_planning_artifacts(
    staged: dict[str, Path],
    destinations: dict[str, Path],
    *,
    stage_root: Path,
) -> None:
    """Promote a staged artifact set, restoring the old set on any failure."""

    backup_dir = stage_root / "backup"
    backup_dir.mkdir()
    backups: dict[Path, Path] = {}
    promoted: list[Path] = []
    try:
        for name, destination in destinations.items():
            if destination.exists():
                backup = backup_dir / destination.name
                shutil.copy2(destination, backup)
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


@contextmanager
def planning_artifact_lock(output_dir: str | Path):
    """Acquire a re-entrant per-thread lock for one artifact directory."""

    resolved_output = Path(output_dir).resolve()
    resolved_output.parent.mkdir(parents=True, exist_ok=True)
    lock_path = (
        resolved_output.parent / f".{resolved_output.name}.plan.lock"
    )
    held = getattr(_PLANNING_LOCK_STATE, "held", set())
    if lock_path in held:
        yield
        return
    with lock_path.open("a+", encoding="utf-8") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ManifestError(
                "Another process is already writing planning artifacts in "
                f"{resolved_output}"
            ) from exc
        held = {*held, lock_path}
        _PLANNING_LOCK_STATE.held = held
        try:
            yield
        finally:
            _PLANNING_LOCK_STATE.held = held - {lock_path}
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def write_temperature_planning_artifacts(
    output_dir: str | Path,
    *,
    plan: TemperatureExecutionPlan,
    overwrite: bool = False,
    rebuild_temperature_subset: bool = False,
) -> dict[str, Path]:
    """Persist a complete plan as one recoverable artifact transaction."""

    target = Path(output_dir)
    with planning_artifact_lock(target):
        return _write_temperature_planning_artifacts_unlocked(
            target,
            plan=plan,
            overwrite=overwrite,
            rebuild_temperature_subset=rebuild_temperature_subset,
        )


def _write_temperature_planning_artifacts_unlocked(
    output_dir: str | Path,
    *,
    plan: TemperatureExecutionPlan,
    overwrite: bool = False,
    rebuild_temperature_subset: bool = False,
) -> dict[str, Path]:
    """Persist after the caller has acquired the artifact-set lock."""

    paths = planning_artifact_paths(output_dir)
    contents = {
        "blocks": _jsonl_text(plan.blocks),
        "subset": _jsonl_text(plan.subset),
        "executions": _jsonl_text(plan.executions),
        "summary": _json_text(plan.summary),
        "audit": _json_text(plan.audit),
    }
    target = paths["blocks"].parent.parent
    planning_root = paths["blocks"].parent
    planning_root_existed = planning_root.exists()
    target_existed = target.exists()
    stage_root: Path | None = None
    try:
        to_write = _preflight_planning_artifacts(
            paths,
            contents,
            overwrite=overwrite,
            rebuild_temperature_subset=rebuild_temperature_subset,
        )
        if not to_write:
            return paths

        target.parent.mkdir(parents=True, exist_ok=True)
        stage_root = Path(
            tempfile.mkdtemp(
                prefix=f".{target.name}.planning.",
                dir=target.parent,
            )
        )
        staged = {
            name: stage_root / paths[name].name for name in to_write
        }
        for name, path in staged.items():
            _write_text(path, contents[name])

        planning_root.mkdir(parents=True, exist_ok=True)
        _promote_planning_artifacts(
            staged,
            {name: paths[name] for name in to_write},
            stage_root=stage_root,
        )
    except ManifestError:
        raise
    except (OSError, TypeError, ValueError) as exc:
        raise ManifestError(
            f"Could not persist temperature planning artifacts in {target}: {exc}"
        ) from exc
    finally:
        if stage_root is not None:
            shutil.rmtree(stage_root, ignore_errors=True)
        if not planning_root_existed and planning_root.is_dir():
            try:
                planning_root.rmdir()
            except OSError:
                pass
        if not target_existed and target.is_dir():
            try:
                target.rmdir()
            except OSError:
                pass
    return paths


def _read_jsonl(path: str | Path, model: type[_ModelT]) -> tuple[_ModelT, ...]:
    source = Path(path)
    rows: list[_ModelT] = []
    try:
        with source.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    rows.append(model.model_validate_json(line))
                except (ValidationError, ValueError) as exc:
                    raise ManifestError(
                        f"Invalid {model.__name__} at {source}:{line_number}: {exc}"
                    ) from exc
    except FileNotFoundError as exc:
        raise ManifestError(f"Planning manifest does not exist: {source}") from exc
    return tuple(rows)


def _read_json(path: str | Path, model: type[_ModelT]) -> _ModelT:
    source = Path(path)
    try:
        return model.model_validate_json(source.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ManifestError(f"Planning artifact does not exist: {source}") from exc
    except (ValidationError, ValueError) as exc:
        raise ManifestError(f"Invalid {model.__name__} at {source}: {exc}") from exc


def read_counterfactual_blocks(
    path: str | Path,
) -> tuple[CounterfactualBlockRecord, ...]:
    rows = _read_jsonl(path, CounterfactualBlockRecord)
    block_ids = [row.counterfactual_block_id for row in rows]
    prompt_ids = [prompt_id for row in rows for prompt_id in row.prompt_ids]
    if len(block_ids) != len(set(block_ids)):
        raise ManifestError(f"Block manifest contains duplicate block IDs: {path}")
    if len(prompt_ids) != len(set(prompt_ids)):
        raise ManifestError(
            f"A prompt belongs to more than one counterfactual block: {path}"
        )
    return rows


def read_temperature_subset(
    path: str | Path,
) -> tuple[TemperatureSubsetRecord, ...]:
    rows = _read_jsonl(path, TemperatureSubsetRecord)
    block_ids = [row.counterfactual_block_id for row in rows]
    ranks = [row.selection_rank for row in rows]
    if len(block_ids) != len(set(block_ids)):
        raise ManifestError(f"Subset contains duplicate block IDs: {path}")
    if sorted(ranks) != list(range(1, len(rows) + 1)):
        raise ManifestError(
            f"Subset selection_rank values must be contiguous and unique: {path}"
        )
    return rows


def read_planned_executions(
    path: str | Path,
) -> tuple[PlannedExecution, ...]:
    rows = _read_jsonl(path, PlannedExecution)
    if not rows:
        raise ManifestError(
            f"Planned execution manifest must not be empty: {path}"
        )
    execution_ids = [row.execution_id for row in rows]
    if len(execution_ids) != len(set(execution_ids)):
        raise ManifestError(
            f"Execution manifest contains duplicate execution_id values: {path}"
        )
    return rows


def read_temperature_summary(path: str | Path) -> TemperatureSubsetSummary:
    return _read_json(path, TemperatureSubsetSummary)


def read_execution_audit(path: str | Path) -> ExecutionAuditReport:
    return _read_json(path, ExecutionAuditReport)


def read_existing_temperature_subset(
    output_dir: str | Path,
) -> tuple[TemperatureSubsetRecord, ...] | None:
    path = planning_artifact_paths(output_dir)["subset"]
    if not path.exists():
        return None
    return read_temperature_subset(path)


__all__ = [
    "planning_artifact_lock",
    "planning_artifact_paths",
    "read_counterfactual_blocks",
    "read_execution_audit",
    "read_existing_temperature_subset",
    "read_planned_executions",
    "read_temperature_subset",
    "read_temperature_summary",
    "write_temperature_planning_artifacts",
]
