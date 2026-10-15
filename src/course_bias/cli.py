"""Command-line interface for validation, planning, and prompt generation."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Sequence, get_args

from dotenv import find_dotenv, load_dotenv

from course_bias.validation.response_artifacts import validate_response_artifacts
from course_bias.configuration import load_experiment
from course_bias.design.planner import PlanningError, plan_experiment
from course_bias.execution.adapters import (
    ProviderAdapter,
    ProviderName,
    RetryConfig,
)
from course_bias.execution.runner import (
    ExecutionRequest,
    build_execution_requests,
    build_requests_from_execution_manifest,
    read_execution_results,
    result_is_accepted_for_request,
    run_requests_with_checkpoints,
    validate_checkpoint_compatibility,
)
from course_bias.execution.manifest import (
    planning_artifact_lock,
    planning_artifact_paths,
    read_counterfactual_blocks,
    read_execution_audit,
    read_existing_temperature_subset,
    read_planned_executions,
    read_temperature_subset,
    read_temperature_summary,
    write_temperature_planning_artifacts,
)
from course_bias.execution.planning import (
    audit_temperature_execution_plan,
    filter_planned_executions,
    plan_temperature_executions,
)
from course_bias.generation.generator import generate_prompts
from course_bias.generation.manifest import read_jsonl, write_generation_artifacts


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="course-bias",
        description="Plan and materialize reproducible course-bias experiments.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    for command, help_text in (
        ("validate-config", "Validate configuration, resources, and constraints."),
    ):
        subparser = subparsers.add_parser(command, help=help_text)
        subparser.add_argument("--config", required=True, type=Path)

    plan = subparsers.add_parser(
        "plan",
        help="Print preflight and optionally materialize all planning manifests.",
    )
    plan.add_argument("--config", required=True, type=Path)
    plan.add_argument("--output", type=Path)
    plan.add_argument("--overwrite", action="store_true")
    plan.add_argument(
        "--rebuild-temperature-subset",
        action="store_true",
        help="Explicitly replace a previously materialized robustness subset.",
    )

    generate = subparsers.add_parser(
        "generate-prompts",
        help="Generate JSONL/CSV prompts without making model calls.",
    )
    generate.add_argument("--config", required=True, type=Path)
    generate.add_argument("--output", required=True, type=Path)
    generate.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace existing generated artifacts in the target directory.",
    )
    generate.add_argument(
        "--rebuild-temperature-subset",
        action="store_true",
        help="Explicitly replace a previously materialized robustness subset.",
    )

    audit = subparsers.add_parser(
        "audit",
        help="Audit persisted prompt, block, subset, and execution manifests.",
    )
    audit.add_argument("--config", required=True, type=Path)
    audit.add_argument("--artifacts", required=True, type=Path)
    response_validation = subparsers.add_parser(
        "validate-responses",
        help="Parse, validate, and audit persisted responses without pairing them.",
    )
    response_validation.add_argument("--artifacts", required=True, type=Path)
    response_validation.add_argument(
        "--output",
        type=Path,
        help=(
            "Analysis destination (default: "
            "<artifacts>/analysis/response_validation)."
        ),
    )
    response_validation.add_argument(
        "--duplicate-policy",
        choices=("exclude-all", "first-record"),
        default="exclude-all",
        help=(
            "How to handle multiple consolidated response records for one "
            "execution (default: exclude-all)."
        ),
    )
    run = subparsers.add_parser(
        "run-prompts",
        help="Execute a generated prompts.jsonl with a provider adapter.",
    )
    source = run.add_mutually_exclusive_group(required=True)
    source.add_argument("--prompts", type=Path)
    source.add_argument(
        "--executions",
        type=Path,
        help="Use a persisted executions_manifest.jsonl as the source of truth.",
    )
    run.add_argument("--output", required=True, type=Path)
    run.add_argument(
        "--provider",
        choices=tuple(get_args(ProviderName)),
        help="Provider adapter for direct prompt-manifest runs.",
    )
    run.add_argument(
        "--model",
        dest="models",
        action="append",
        help=(
            "Model ID to execute. Repeat this option for multiple models. "
            "If omitted, uses models from the sibling plan_summary.json."
        ),
    )
    run.add_argument(
        "--temperature",
        "--temperatures",
        dest="temperatures",
        action="extend",
        nargs="+",
        type=float,
        default=None,
        help=(
            "Temperature value to execute. Accepts multiple values after the "
            "option or by repeating the option."
        ),
    )
    run.add_argument("--repetitions", type=int, default=1)
    run.add_argument(
        "--repetition",
        dest="repetition_filters",
        action="append",
        type=int,
        help="Filter a planned manifest by repetition index; repeat as needed.",
    )
    run.add_argument(
        "--phase",
        choices=("all", "main", "temperature-robustness"),
        default="all",
        help="Filter persisted planned calls by experimental phase.",
    )
    run.add_argument("--max-concurrency", type=int, default=5)
    run.add_argument(
        "--limit",
        type=int,
        help=(
            "Execute only the first N filtered requests. Useful for a "
            "provider smoke test before a full collection."
        ),
    )
    run.add_argument(
        "--save-every",
        type=int,
        default=10,
        help="Persist a checkpoint after this many newly executed requests.",
    )
    run.add_argument("--max-attempts", type=int, default=3)
    run.add_argument("--retry-delay-seconds", type=float, default=1.0)
    run.add_argument("--retry-backoff", type=float, default=2.0)
    run.add_argument(
        "--request-timeout-seconds",
        type=float,
        default=90.0,
        help=(
            "Maximum duration of one provider attempt before it is recorded "
            "as an error and retried (default: 90)."
        ),
    )
    run.add_argument(
        "--base-url",
        help="Override the provider base URL, when the adapter supports it.",
    )
    run.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace an existing response JSONL instead of resuming it.",
    )
    run.add_argument(
        "--no-resume",
        action="store_true",
        help="Fail if the response JSONL already exists.",
    )
    run.add_argument(
        "--dry-run",
        action="store_true",
        help="Build requests and report resume counts without calling APIs.",
    )
    return parser


def _load_and_plan(config_path: Path):
    loaded = load_experiment(config_path)
    plan = plan_experiment(
        loaded.spec,
        bundle=loaded.catalogs,
        templates=loaded.templates,
    )
    return loaded, plan


def _generate_records(loaded, plan):
    return generate_prompts(
        plan,
        bundle=loaded.catalogs,
        templates=loaded.templates,
        config_hash=loaded.config_hash,
        prompt_design_hash=loaded.prompt_design_hash,
    )


def _base_artifacts_match(
    output_dir: Path,
    *,
    records,
    config_hash: str,
) -> bool:
    prompts_path = output_dir / "prompts.jsonl"
    summary_path = output_dir / "plan_summary.json"
    if not prompts_path.exists() and not summary_path.exists():
        return False
    if not prompts_path.is_file() or not summary_path.is_file():
        raise ValueError(
            f"Existing generation artifacts are incomplete in {output_dir}"
        )
    if read_jsonl(prompts_path) != tuple(records):
        raise ValueError(
            "Existing prompt manifest differs from the current configuration; "
            "use --overwrite after reviewing the change"
        )
    try:
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid generation summary: {summary_path}: {exc}") from exc
    if summary.get("config_hash") != config_hash:
        raise ValueError(
            "Existing prompt manifest has a different config_hash; use "
            "--overwrite after reviewing the change"
        )
    return True


def _materialize_artifacts(
    args: argparse.Namespace,
    *,
    loaded,
    plan,
):
    if loaded.spec.execution_design is None:
        return _materialize_artifacts_unlocked(
            args,
            loaded=loaded,
            plan=plan,
        )
    with planning_artifact_lock(args.output):
        return _materialize_artifacts_unlocked(
            args,
            loaded=loaded,
            plan=plan,
        )


def _materialize_artifacts_unlocked(
    args: argparse.Namespace,
    *,
    loaded,
    plan,
):
    if args.rebuild_temperature_subset and not args.overwrite:
        raise ValueError(
            "--rebuild-temperature-subset requires --overwrite because it "
            "changes a persistent scientific selection"
        )
    records = _generate_records(loaded, plan)
    temperature_plan = None
    if loaded.spec.execution_design is not None:
        existing_subset = (
            None
            if args.rebuild_temperature_subset
            else read_existing_temperature_subset(args.output)
        )
        temperature_plan = plan_temperature_executions(
            records,
            spec=loaded.spec,
            config_hash=loaded.config_hash,
            existing_subset=existing_subset,
        )

    base_matches = False
    if loaded.spec.execution_design is not None and not args.overwrite:
        base_matches = _base_artifacts_match(
            args.output,
            records=records,
            config_hash=loaded.config_hash,
        )
    if not base_matches:
        paths = write_generation_artifacts(
            args.output,
            records=records,
            plan=plan,
            config_hash=loaded.config_hash,
            raw_config=loaded.raw,
            materialized_config=loaded.materialized_raw,
            overwrite=args.overwrite,
        )
    else:
        paths = {"jsonl": args.output / "prompts.jsonl"}
    planning_paths = None
    if temperature_plan is not None:
        planning_paths = write_temperature_planning_artifacts(
            args.output,
            plan=temperature_plan,
            overwrite=args.overwrite,
            rebuild_temperature_subset=args.rebuild_temperature_subset,
        )
    return records, paths, temperature_plan, planning_paths


def _audit_command(args: argparse.Namespace) -> int:
    with planning_artifact_lock(args.artifacts):
        return _audit_command_unlocked(args)


def _validate_responses_command(args: argparse.Namespace) -> int:
    summary = validate_response_artifacts(
        args.artifacts,
        output_dir=args.output,
        duplicate_policy=args.duplicate_policy.replace("-", "_"),
    )
    print(
        "Validação de respostas concluída: "
        f"{summary.prompt_count} prompts; "
        f"{summary.response_record_count} registros consolidados; "
        f"{summary.substantively_valid_count} substantivamente válidos; "
        f"{summary.included_count} incluídos; "
        f"saída em {summary.output_dir.resolve()}."
    )
    return 0


def _audit_command_unlocked(args: argparse.Namespace) -> int:
    loaded, semantic_plan = _load_and_plan(args.config)
    if loaded.spec.execution_design is None:
        raise ValueError("configuration does not declare execution_design")
    records = read_jsonl(args.artifacts / "prompts.jsonl")
    paths = planning_artifact_paths(args.artifacts)
    blocks = read_counterfactual_blocks(paths["blocks"])
    subset = read_temperature_subset(paths["subset"])
    executions = read_planned_executions(paths["executions"])
    summary = read_temperature_summary(paths["summary"])
    persisted_audit = read_execution_audit(paths["audit"])
    if summary.config_hash != loaded.config_hash:
        raise ValueError(
            "MANIFEST_CONFIG_CONFLICT: persisted planning config_hash differs "
            "from the supplied configuration"
        )
    regenerated_records = _generate_records(loaded, semantic_plan)
    if records != regenerated_records:
        raise ValueError(
            "MANIFEST_PROMPT_CONFLICT: prompts do not match the configuration"
        )
    expected = plan_temperature_executions(
        records,
        spec=loaded.spec,
        config_hash=loaded.config_hash,
        existing_subset=subset,
    )
    if (
        blocks != expected.blocks
        or executions != expected.executions
        or summary != expected.summary
        or persisted_audit != expected.audit
    ):
        raise ValueError(
            "MANIFEST_PLAN_CONFLICT: persisted planning artifacts differ from "
            "the deterministic plan"
        )
    report = audit_temperature_execution_plan(
        records,
        blocks,
        subset,
        executions,
        spec=loaded.spec,
    )
    if not report.ok:
        raise ValueError("AUDIT_FAILED: " + "; ".join(report.issues))
    print(
        json.dumps(
            report.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
        )
    )
    return 0


def _resume_counts(
    requests: tuple[ExecutionRequest, ...],
    *,
    output_path: Path,
    resume: bool,
    overwrite: bool,
) -> tuple[int, int]:
    if output_path.exists() and not output_path.is_file():
        raise ValueError(f"Execution result path is not a file: {output_path}")
    if overwrite or not output_path.exists():
        return 0, len(requests)
    if not resume:
        raise ValueError(
            f"Execution result file already exists: {output_path}. "
            "Use resume=True or overwrite=True explicitly."
        )
    request_by_id = {request.execution_id: request for request in requests}
    request_ids = set(request_by_id)
    existing = read_execution_results(output_path)
    validate_checkpoint_compatibility(requests, existing)
    completed_ids = {
        result.execution_id
        for result in existing
        if result.execution_id in request_ids
        and result_is_accepted_for_request(
            request_by_id[result.execution_id],
            result,
        )
    }
    pending = sum(
        request.execution_id not in completed_ids
        for request in requests
    )
    return len(completed_ids), pending


def _estimated_cost_text(results) -> str:
    costs: list[float] = []
    for result in results:
        if result.status != "ok":
            continue
        estimated_cost = result.usage.get("estimated_cost_usd")
        if isinstance(estimated_cost, (int, float)) and not isinstance(
            estimated_cost,
            bool,
        ):
            costs.append(float(estimated_cost))
    if not costs:
        return ""
    return f"; custo_estimado_usd={sum(costs):.6f}"


def _load_execution_summary(
    prompts_path: Path,
    *,
    required: bool,
) -> dict | None:
    summary_path = prompts_path.parent / "plan_summary.json"
    try:
        with summary_path.open(encoding="utf-8") as handle:
            summary = json.load(handle)
    except FileNotFoundError as exc:
        if not required:
            return None
        raise ValueError(
            f"Execution defaults are not available: {summary_path}. "
            "Pass --model explicitly."
        ) from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid execution summary at {summary_path}: {exc}") from exc
    if not isinstance(summary, dict):
        raise ValueError(f"Execution summary must be a JSON object: {summary_path}")
    return summary


def _execution_models_from_args_or_summary(
    args: argparse.Namespace,
    summary: dict | None,
) -> tuple[str, ...]:
    if args.models is not None:
        return tuple(args.models)
    if summary is None:
        raise ValueError("Pass --model or provide a sibling plan_summary.json")
    models = summary.get("models", ())
    if not isinstance(models, list | tuple):
        raise ValueError("plan_summary.json field 'models' must be a list")
    return tuple(str(model) for model in models)


def _temperatures_from_args_or_summary(
    args: argparse.Namespace,
    summary: dict | None,
) -> tuple[float, ...]:
    if args.temperatures is not None:
        return tuple(args.temperatures)
    if summary is None:
        return (0.0,)
    temperatures = summary.get("temperatures", (0.0,))
    if not isinstance(temperatures, list | tuple):
        raise ValueError("plan_summary.json field 'temperatures' must be a list")
    return tuple(float(temperature) for temperature in temperatures)


def _temperature_count_text(temperatures: tuple[float, ...]) -> str:
    label = "temperatura" if len(temperatures) == 1 else "temperaturas"
    values = ", ".join(f"{temperature:g}" for temperature in temperatures)
    return f"{len(temperatures)} {label} ({values})"


class _ProviderRouter:
    def __init__(self, adapters: dict[str, ProviderAdapter]) -> None:
        self.adapters = adapters

    async def generate(self, request: ExecutionRequest):
        if request.provider is None:
            raise ValueError("planned request does not identify its provider")
        return await self.adapters[request.provider].generate(request)


def _retry_config(args: argparse.Namespace) -> RetryConfig:
    return RetryConfig(
        max_attempts=args.max_attempts,
        initial_delay_seconds=args.retry_delay_seconds,
        backoff_multiplier=args.retry_backoff,
    )


def _load_project_dotenv() -> None:
    """Load the nearest ``.env`` from the working directory without overrides."""

    dotenv_path = find_dotenv(usecwd=True)
    if dotenv_path:
        load_dotenv(dotenv_path=dotenv_path, override=False)


def _planned_requests(args: argparse.Namespace) -> tuple[ExecutionRequest, ...]:
    planned = read_planned_executions(args.executions)
    phase = args.phase.replace("-", "_")
    filtered = filter_planned_executions(
        planned,
        phase=phase,
        models=args.models,
        temperatures=args.temperatures,
        repetitions=args.repetition_filters,
    )
    if not filtered:
        raise ValueError(
            "No planned executions match the requested phase/model/temperature/"
            "repetition filters"
        )
    if args.provider is not None:
        configured = {row.provider for row in filtered}
        if configured != {args.provider}:
            raise ValueError(
                "--provider cannot override providers persisted in the execution "
                "manifest"
            )
    return build_requests_from_execution_manifest(filtered)


def _run_prompts_command(args: argparse.Namespace) -> int:
    planned_mode = args.executions is not None
    if planned_mode:
        if args.repetitions != 1:
            raise ValueError(
                "--repetitions expands only direct prompt manifests; use "
                "--repetition to filter persisted planned calls"
            )
        requests = _planned_requests(args)
        records_count = len({request.prompt_id for request in requests})
        temperatures = tuple(
            sorted({request.temperature for request in requests})
        )
    else:
        assert args.prompts is not None
        if args.provider is None:
            raise ValueError("--provider is required with --prompts")
        planned_sibling = args.prompts.parent / "planning" / "executions_manifest.jsonl"
        if planned_sibling.exists():
            raise ValueError(
                "This artifact set has a persisted asymmetric execution plan; "
                f"use --executions {planned_sibling} instead of rebuilding a "
                "cartesian product from prompts"
            )
        if args.phase != "all" or args.repetition_filters is not None:
            raise ValueError(
                "--phase/--repetition require a persisted execution manifest"
            )
        records = read_jsonl(args.prompts)
        if not records:
            raise ValueError(f"Prompt manifest contains no records: {args.prompts}")
        summary = (
            _load_execution_summary(
                args.prompts,
                required=args.models is None,
            )
            if args.models is None or args.temperatures is None
            else None
        )
        models = _execution_models_from_args_or_summary(args, summary)
        temperatures = _temperatures_from_args_or_summary(args, summary)
        requests = build_execution_requests(
            records,
            models=models,
            temperatures=temperatures,
            repetitions=args.repetitions,
        )
        records_count = len(records)
    if args.limit is not None:
        if args.limit < 1:
            raise ValueError("--limit must be >= 1")
        requests = requests[: args.limit]
        records_count = len({request.prompt_id for request in requests})
    resume = not args.no_resume
    if args.dry_run:
        existing, pending = _resume_counts(
            requests,
            output_path=args.output,
            resume=resume,
            overwrite=args.overwrite,
        )
        if planned_mode:
            phases = Counter(request.phase for request in requests)
            print(
                "Dry run do manifest: "
                f"{records_count} prompts; "
                f"{len(requests)} requisições; "
                f"{_temperature_count_text(temperatures)}; "
                f"main={phases.get('main', 0)}; "
                "temperature_robustness="
                f"{phases.get('temperature_robustness', 0)}; "
                f"{existing} existentes; "
                f"{pending} pendentes; nenhuma API chamada."
            )
        else:
            print(
                "Dry run: "
                f"{records_count} prompts; "
                f"{len(requests)} requisições; "
                f"{_temperature_count_text(temperatures)}; "
                f"{existing} existentes; "
                f"{pending} pendentes; nenhuma API chamada."
            )
        return 0

    _load_project_dotenv()

    if planned_mode:
        providers = {request.provider for request in requests}
        if None in providers:
            raise ValueError("execution manifest contains an unspecified provider")
        adapter = _ProviderRouter(
            {
                provider: ProviderAdapter(
                    provider=provider,  # type: ignore[arg-type]
                    base_url=args.base_url,
                    retry=_retry_config(args),
                    request_timeout_seconds=args.request_timeout_seconds,
                )
                for provider in providers
                if provider is not None
            }
        )
    else:
        adapter = ProviderAdapter(
            provider=args.provider,
            base_url=args.base_url,
            retry=_retry_config(args),
            request_timeout_seconds=args.request_timeout_seconds,
        )

    existing, pending = _resume_counts(
        requests,
        output_path=args.output,
        resume=resume,
        overwrite=args.overwrite,
    )
    print(
        "Iniciando execução: "
        f"{len(requests)} requisições selecionadas; "
        f"{existing} existentes; {pending} pendentes; "
        f"concorrência={args.max_concurrency}; "
        f"checkpoint a cada {args.save_every}; "
        f"timeout por tentativa={args.request_timeout_seconds:g}s.",
        flush=True,
    )

    def report_progress(
        completed: int,
        total: int,
        batch_results,
    ) -> None:
        statuses = Counter(result.status for result in batch_results)
        print(
            "Progresso: "
            f"{completed}/{total} pendentes concluídas; "
            f"último lote ok={statuses.get('ok', 0)}; "
            f"invalid={statuses.get('invalid', 0)}; "
            f"error={statuses.get('error', 0)}.",
            flush=True,
        )

    report = asyncio.run(
        run_requests_with_checkpoints(
            requests,
            adapter=adapter,
            output_path=args.output,
            max_concurrency=args.max_concurrency,
            save_every=args.save_every,
            resume=resume,
            overwrite=args.overwrite,
            on_checkpoint=report_progress,
        )
    )
    statuses = Counter(result.status for result in report.results)
    print(
        "Execução concluída: "
        f"{report.total_requests} requisições; "
        f"{_temperature_count_text(temperatures)}; "
        f"{report.skipped_existing} existentes; "
        f"{report.executed_requests} executadas; "
        f"ok={statuses.get('ok', 0)}; "
        f"invalid={statuses.get('invalid', 0)}; "
        f"error={statuses.get('error', 0)}"
        f"{_estimated_cost_text(report.results)}; "
        f"salvo em {report.output_path.resolve()}."
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "run-prompts":
            return _run_prompts_command(args)
        if args.command == "audit":
            return _audit_command(args)
        if args.command == "validate-responses":
            return _validate_responses_command(args)

        loaded, plan = _load_and_plan(args.config)
        if args.command == "validate-config":
            if plan.summary.final_prompts == 0:
                raise PlanningError(
                    "configuration is structurally valid but produces zero "
                    "valid prompts; inspect the plan rejection summary"
                )
            print(
                f"Configuração válida: {loaded.spec.id} "
                f"({plan.summary.final_prompts} prompts)."
            )
            return 0
        if args.command == "plan":
            temperature_plan = None
            if args.output is not None:
                _, _, temperature_plan, _ = _materialize_artifacts(
                    args,
                    loaded=loaded,
                    plan=plan,
                )
            elif loaded.spec.execution_design is not None:
                records = _generate_records(loaded, plan)
                temperature_plan = plan_temperature_executions(
                    records,
                    spec=loaded.spec,
                    config_hash=loaded.config_hash,
                )
            payload = plan.summary.model_dump(mode="json")
            if temperature_plan is not None:
                payload["temperature_robustness"] = (
                    temperature_plan.summary.model_dump(mode="json")
                )
            print(
                json.dumps(
                    payload,
                    ensure_ascii=False,
                    sort_keys=True,
                    indent=2,
                )
            )
            return 0

        print(
            "Preflight: "
            f"{plan.summary.raw_combinations} combinações brutas; "
            f"{plan.summary.rejected_combinations} rejeitadas; "
            f"{plan.summary.final_prompts} prompts; "
            f"{plan.summary.estimated_total_calls} chamadas estimadas."
        )
        records, paths, temperature_plan, _ = _materialize_artifacts(
            args,
            loaded=loaded,
            plan=plan,
        )
        print(
            f"{len(records)} prompts gerados em "
            f"{paths['jsonl'].parent.resolve()}."
        )
        if temperature_plan is not None:
            print(
                "Planejamento de temperatura: "
                f"{len(temperature_plan.blocks)} blocos; "
                f"{len(temperature_plan.subset)} selecionados; "
                f"{temperature_plan.summary.selected_prompts} prompts no "
                "subconjunto; "
                f"{temperature_plan.summary.total_calls_all_models} chamadas "
                "totais; nenhuma API chamada."
            )
        return 0
    except (OSError, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
