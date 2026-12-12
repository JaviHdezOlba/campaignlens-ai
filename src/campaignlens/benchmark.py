"""Reproduce the fixed 20-case CampaignLens evaluation from the repository root."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from importlib.metadata import version
from math import isfinite
from pathlib import Path
from platform import python_version
from statistics import mean, median, quantiles
from time import perf_counter
from types import SimpleNamespace

import pandas as pd
from openai import OpenAI

from campaignlens.analysis import AnalysisResult, analyze_question
from campaignlens.benchmark_client import PRICE, FixtureResponses, RecordedResponses, Usage, estimated_cost, reserve_for
from campaignlens.benchmark_compare import ABS_TOL, REL_TOL, compare
from campaignlens.benchmark_oracle import Case, load_reference_data, reference_rows
from campaignlens.data_loader import load_campaign_csv
from campaignlens.llm_client import DEFAULT_MODEL, EXAMPLE_QUESTIONS, F4_SYSTEM_PROMPT, MAX_OUTPUT_TOKENS, REQUEST_TIMEOUT_SECONDS

ROOT = Path(__file__).resolve().parents[2]
CASE_LIMIT = 20


@dataclass(frozen=True)
class Outcome:
    id: str
    status: str
    correct: bool
    sql_valid: bool
    executed: bool
    failure_stage: str | None
    comparison: str | None
    latency_seconds: float
    calls: int
    provider_model: str | None
    service_tier: str | None
    usage: Usage | None
    cost_usd: Decimal | None
    result: AnalysisResult


def load_manifest(root: Path = ROOT) -> tuple[dict, tuple[Case, ...]]:
    manifest = json.loads((root / "data/benchmark_cases.json").read_text(encoding="utf-8"))
    cases = tuple(Case(**case) for case in manifest["cases"])
    ids = tuple(f"A{i:02}" for i in range(1, 17)) + tuple(f"O{i}" for i in range(17, 21))
    if tuple(case.id for case in cases) != ids:
        raise ValueError("El orden o los identificadores del benchmark no coinciden con el protocolo.")
    if tuple(case.question for case in cases if case.known) != EXAMPLE_QUESTIONS:
        raise ValueError("Los casos conocidos no coinciden con los ejemplos del prompt.")
    if sha256(F4_SYSTEM_PROMPT.encode("utf-8")).hexdigest() != manifest["prompt_sha256"]:
        raise ValueError("El prompt no coincide con la versión congelada para F4.")
    return manifest, cases


def run_cases(
    cases: tuple[Case, ...],
    expected: dict[str, tuple[tuple[object, ...], ...]],
    frame: pd.DataFrame,
    responses,
    *,
    max_cases: int = CASE_LIMIT,
    budget_usd: Decimal | None = None,
) -> tuple[list[Outcome], str | None]:
    """Run sequentially with one Responses attempt per case and an optional live budget."""
    if not 1 <= max_cases <= CASE_LIMIT:
        raise ValueError("El máximo de casos debe estar entre 1 y 20.")
    outcomes = []
    spent = Decimal(0)
    live = budget_usd is not None
    for case in cases[:max_cases]:
        if budget_usd is not None and spent + reserve_for(case.question) > budget_usd:
            return outcomes, "estimated_budget"

        metered = RecordedResponses(responses, live=live)
        started = perf_counter()
        result = analyze_question(case.question, frame, client=SimpleNamespace(responses=metered))
        mismatch = compare(case, expected[case.id], result)
        elapsed = perf_counter() - started
        executed = result.status in {"success", "empty"}
        cost = estimated_cost(metered.usage, metered.model, metered.tier) if live else None
        outcomes.append(Outcome(
            id=case.id,
            status=result.status,
            correct=mismatch is None,
            sql_valid=executed or result.error_stage == "execution",
            executed=executed,
            failure_stage=result.error_stage or ("comparison" if mismatch else None),
            comparison=mismatch if result.error_stage is None else None,
            latency_seconds=elapsed,
            calls=metered.calls,
            provider_model=metered.model,
            service_tier=metered.tier,
            usage=metered.usage,
            cost_usd=cost,
            result=result,
        ))
        if live:
            if metered.stop_reason:
                return outcomes, metered.stop_reason
            if cost is None:
                return outcomes, "cost_unavailable"
            spent += cost
            if spent > budget_usd:
                return outcomes, "estimated_budget"

    return outcomes, "case_limit" if len(outcomes) < len(cases) else None


def summarize(cases: tuple[Case, ...], outcomes: list[Outcome]) -> dict:
    by_id = {outcome.id: outcome for outcome in outcomes}
    analytical = tuple(case for case in cases if case.category == "analytical")
    refusals = tuple(case for case in cases if case.category == "out_of_scope")

    def rate(group: tuple[Case, ...], field: str) -> dict:
        observed = [by_id[case.id] for case in group if case.id in by_id]
        count = sum(getattr(outcome, field) for outcome in observed)
        return {
            "numerator": count, "denominator": len(group), "attempted": len(observed),
            "rate": count / len(group) if group else None,
        }

    protocol_rates = {
        "analytical_accuracy": rate(analytical, "correct"),
        "valid_sql_rate": rate(analytical, "sql_valid"),
        "execution_rate": rate(analytical, "executed"),
        "correct_out_of_scope_rate": rate(refusals, "correct"),
        "overall_success": rate(cases, "correct"),
        "known_analytical_accuracy": rate(tuple(case for case in analytical if case.known), "correct"),
        "unseen_analytical_accuracy": rate(tuple(case for case in analytical if not case.known), "correct"),
    }
    observed_rates = {
        name: {
            "numerator": metric["numerator"],
            "denominator": metric["attempted"],
            "rate": metric["numerator"] / metric["attempted"] if metric["attempted"] else None,
        }
        for name, metric in protocol_rates.items()
    }
    not_run = [case.id for case in cases if case.id not in by_id]
    attempted_cases = len(cases) - len(not_run)
    times = [outcome.latency_seconds for outcome in outcomes]
    with_usage = [outcome.usage for outcome in outcomes if outcome.usage is not None]
    costs = [outcome.cost_usd for outcome in outcomes if outcome.cost_usd is not None]
    return {
        **protocol_rates,
        "coverage": {
            "attempted_cases": attempted_cases,
            "protocol_cases": len(cases),
            "rate": attempted_cases / len(cases) if cases else None,
        },
        "observed_rates": observed_rates,
        "failure_counts": {
            stage: sum(outcome.failure_stage == stage for outcome in outcomes)
            for stage in ("generation", "validation", "execution", "comparison")
        },
        "incorrect": [case.id for case in cases if case.id in by_id and not by_id[case.id].correct],
        "not_run": not_run,
        "calls": sum(outcome.calls for outcome in outcomes),
        "latency_seconds": {
            "mean": mean(times), "median": median(times),
            "p95": quantiles(times, n=100, method="inclusive")[94] if len(times) > 1 else times[0],
            "maximum": max(times),
        } if times else None,
        "usage": {
            "cases_available": len(with_usage),
            "input_tokens": sum(usage.input_tokens for usage in with_usage) if with_usage else None,
            "output_tokens": sum(usage.output_tokens for usage in with_usage) if with_usage else None,
        },
        "estimated_cost_usd": sum(costs, Decimal(0)) if costs and len(costs) == len(outcomes) else None,
        "estimated_cost_available_cases_usd": sum(costs, Decimal(0)) if costs else None,
    }


def _git(root: Path, *args: str) -> str:
    # A ZIP extracted inside another repository must not inherit its parent's HEAD.
    try:
        result = subprocess.run(
            ["git", "--no-optional-locks", "--git-dir=.git", *args], cwd=root,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, check=True,
        )
    except FileNotFoundError:
        raise ValueError(
            "No se encuentra Git para identificar el commit evaluado. "
            "Instala Git y ejecuta python -m campaignlens.benchmark desde la raíz del clon."
        ) from None
    except subprocess.CalledProcessError:
        raise ValueError(
            "No se pudo verificar el commit HEAD o el estado del clon Git. "
            "Para registrar la procedencia del código, usa git clone en lugar de un ZIP "
            "y ejecuta python -m campaignlens.benchmark desde la raíz del clon con un commit válido."
        ) from None
    return result.stdout.strip()


def _metadata(root: Path, manifest: dict, raw: bytes, mode: str, args: argparse.Namespace) -> dict:
    paths = sorted((root / "src/campaignlens").glob("*.py")) + [
        root / "data/benchmark_cases.json", root / "data/benchmark_offline_sql.json", root / "pyproject.toml",
    ]
    fingerprints = {
        path.relative_to(root).as_posix(): sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for path in paths
    }
    return {
        "mode": mode,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "case_version": manifest["version"],
        "f3_baseline_commit": manifest["baseline_commit"],
        "git_head": _git(root, "rev-parse", "--verify", "HEAD^{commit}"),
        "worktree_dirty": bool(_git(root, "status", "--porcelain")),
        "source_sha256_lf": fingerprints,
        "dataset": {
            "path": "data/demo_campaigns.csv", "seed": manifest["dataset_seed"],
            "sha256_lf": manifest["dataset_sha256_lf"], "sha256_bytes": sha256(raw).hexdigest(),
        },
        "prompt_sha256": manifest["prompt_sha256"],
        "versions": {package: version(package) for package in ("pandas", "duckdb", "sqlglot", "openai", "pydantic")},
        "python_version": python_version(),
        "configuration": {
            "requested_model": PRICE["model"] if mode == "live" else None,
            "request_timeout_seconds": REQUEST_TIMEOUT_SECONDS,
            "request_max_output_tokens": MAX_OUTPUT_TOKENS, "sdk_retries": 0, "store": False,
            "max_cases": args.max_cases or CASE_LIMIT, "max_calls": args.max_cases or CASE_LIMIT,
            "budget_usd": args.budget_usd, "rel_tol": REL_TOL, "abs_tol": ABS_TOL,
            "pricing": PRICE if mode == "live" else None,
        },
    }


def _json_safe(value):
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_safe(item) for item in value]
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal) or (type(value) is float and not isfinite(value)):
        return str(value)
    return value


def _usd(value: str) -> Decimal:
    try:
        amount = Decimal(value)
    except InvalidOperation:
        raise argparse.ArgumentTypeError("Introduce un presupuesto numérico en USD.") from None
    if not amount.is_finite() or amount <= 0:
        raise argparse.ArgumentTypeError("El presupuesto debe ser positivo y finito.")
    return amount


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Habilita llamadas reales de pago.")
    parser.add_argument("--max-cases", type=int, choices=range(1, CASE_LIMIT + 1), metavar="1..20")
    parser.add_argument("--budget-usd", type=_usd)
    args = parser.parse_args(argv)
    if args.live and (args.max_cases is None or args.budget_usd is None):
        parser.error("--live requiere --max-cases y --budget-usd.")
    if not args.live and (args.max_cases is not None or args.budget_usd is not None):
        parser.error("Los límites de casos y gasto se aplican exclusivamente a --live.")

    try:
        manifest, cases = load_manifest(ROOT)
        reference, raw = load_reference_data(ROOT / "data/demo_campaigns.csv", manifest["dataset_sha256_lf"])
        expected = {case.id: reference_rows(case, reference) for case in cases}
        frame = load_campaign_csv(raw)
        mode = "live" if args.live else "offline"
        metadata = _metadata(ROOT, manifest, raw, mode, args)
        destination = ROOT / "benchmark-results" / mode
        destination.mkdir(parents=True, exist_ok=True)

        if args.live:
            model = os.getenv("OPENAI_MODEL", "").strip() or DEFAULT_MODEL
            if model != PRICE["model"]:
                parser.error("El modo live requiere el modelo con tarifas verificadas, gpt-6.2-sol.")
            key = os.getenv("OPENAI_API_KEY", "").strip()
            if not key:
                parser.error("Configura OPENAI_API_KEY antes de ejecutar el modo live.")
            with OpenAI(
                api_key=key, base_url="https://api.openai.com/v1",
                timeout=REQUEST_TIMEOUT_SECONDS, max_retries=0,
            ) as client:
                outcomes, stop = run_cases(
                    cases, expected, frame, client.responses, max_cases=args.max_cases, budget_usd=args.budget_usd,
                )
        else:
            sql = json.loads((ROOT / "data/benchmark_offline_sql.json").read_text(encoding="utf-8"))
            fixtures = {case.question: sql[case.id] if case.category == "analytical" else None for case in cases}
            outcomes, stop = run_cases(cases, expected, frame, FixtureResponses(fixtures))

        summary = summarize(cases, outcomes)
        if stop is None:
            run_status = "complete"
        elif stop == "case_limit":
            run_status = "requested_partial"
        else:
            run_status = "interrupted"
        exit_code = (
            {"complete": 0, "requested_partial": 3, "interrupted": 4}[run_status]
            if args.live else int(summary["overall_success"]["numerator"] != len(cases))
        )
        report = {
            "metadata": metadata, "run_status": run_status, "stop_reason": stop,
            "exit_code": exit_code, "summary": summary,
            "reference_answers": [
                {"case": asdict(case), "columns": case.columns, "rows": expected[case.id]} for case in cases
            ],
            "outcomes": [asdict(outcome) for outcome in outcomes],
        }
        name = metadata["started_utc"].replace(":", "-")
        output = destination / f"{name}.json"
        with output.open("x", encoding="utf-8") as file:
            json.dump(_json_safe(report), file, ensure_ascii=False, indent=2, allow_nan=False)
            file.write("\n")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    print("OFFLINE: respuestas simuladas, cero llamadas a OpenAI." if not args.live else "LIVE: respuestas del proveedor.")
    print(f"Estado: {run_status}" + (f" ({stop})" if stop else ""))
    print(json.dumps(_json_safe(summary), ensure_ascii=False, indent=2))
    print(f"Informe: {output}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
