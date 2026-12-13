from contextlib import nullcontext
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
import json
import subprocess
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import Mock

import httpx2
import pytest
from openai import InternalServerError, OpenAI, RateLimitError

from campaignlens import benchmark, db, llm_client
from campaignlens.analysis import AnalysisResult
from campaignlens.benchmark_client import FixtureResponses, Usage, estimated_cost
from campaignlens.benchmark_compare import compare
from campaignlens.benchmark_oracle import Case, reference_rows


def _result(sql, columns, rows, status="success"):
    return AnalysisResult(status, sql, columns, rows)


def test_alias_projection_order_and_percent_scale_are_semantic():
    case = Case("A02", "question", "analytical", metric="ctr", dimension="channel")
    expected = (("Search", 0.051234),)
    sql = "SELECT 100 * SUM(clicks) / NULLIF(SUM(impressions), 0) alias, channel label FROM campaigns"
    result = _result(sql, ("alias", "label"), ((5.123400000001, "Search"),))
    assert compare(case, expected, result) is None
    assert compare(case, expected, replace(result, rows=((5.12, "Search"),))) == "wrong_values"


def test_month_key_is_date_and_alias_has_no_semantic_weight():
    case = Case("A12", "question", "analytical", metric="revenue", dimension="month")
    sql = "SELECT DATE_TRUNC('month', date) AS x, SUM(revenue) AS y FROM campaigns"
    expected = ((date(2026, 1, 1), 10.25), (date(2026, 2, 1), 9.0))
    result = _result(sql, ("x", "y"), ((datetime(2026, 2, 1), 9.0), (date(2026, 1, 1), 10.25)))
    assert compare(case, expected, result) is None
    assert compare(case, expected, replace(result, rows=(("2026-01", 10.25), (date(2026, 2, 1), 9)))) == "wrong_keys"


@pytest.mark.parametrize(
    ("rows", "reason"),
    [
        ((("Alpha", 25),), "wrong_row_count"),
        ((("Alpha", 25), ("Alpha", 25)), "wrong_keys"),
        ((("Alpha", 25), ("Other", 20)), "wrong_keys"),
        ((("Beta", 20), ("Alpha", 25)), "wrong_order"),
        ((("Alpha", 25), ("Beta", 21)), "wrong_values"),
    ],
)
def test_shape_completeness_dimension_and_order(rows, reason):
    case = Case("A11", "question", "analytical", metric="spend", dimension="channel", order="desc")
    sql = "SELECT channel, SUM(spend) AS investment FROM campaigns GROUP BY channel"
    expected = (("Alpha", 25), ("Beta", 20))
    assert compare(case, expected, _result(sql, ("channel", "investment"), rows)) == reason


@pytest.mark.parametrize("sql", ["SELECT SUM(clicks) AS n FROM campaigns", "SELECT 840 AS n FROM campaigns"])
def test_coincident_numbers_cannot_replace_the_expected_metric(sql):
    case = Case("A16", "question", "analytical", metric="row_count")
    assert compare(case, ((840,),), _result(sql, ("n",), ((840,),))) == "wrong_columns"


def test_counts_use_exact_equality_and_null_is_not_zero():
    count = Case("A16", "question", "analytical", metric="row_count")
    sql = "SELECT COUNT(*) AS n FROM campaigns"
    assert compare(count, ((840,),), _result(sql, ("n",), ((840.0,),))) is None
    assert compare(count, ((840,),), _result(sql, ("n",), ((840.000000001,),))) == "wrong_values"

    cost = Case("A09", "question", "analytical", metric="cpl", dimension="campaign")
    sql = "SELECT campaign, SUM(spend) / NULLIF(SUM(leads), 0) AS v FROM campaigns"
    expect = (("Brand", None),)
    assert compare(cost, expect, _result(sql, ("campaign", "v"), expect)) is None
    assert compare(cost, expect, _result(sql, ("campaign", "v"), (("Brand", 0),))) == "wrong_values"
    assert compare(cost, (), _result(sql, ("campaign", "v"), (), status="empty")) is None


@pytest.mark.parametrize("value", [float("inf"), float("nan"), True])
def test_nonfinite_or_boolean_values_cannot_match_numeric_reference(value):
    case = Case("A03", "question", "analytical", metric="spend")
    result = _result("SELECT SUM(spend) FROM campaigns", ("cost",), ((value,),))
    assert compare(case, ((1.0,),), result) == "wrong_values"


@pytest.mark.parametrize("sql", ["SELECT FROM", "SELECT SUM(spend), SUM(clicks) FROM campaigns"])
def test_comparator_rejects_unreadable_or_mismatched_projection(sql):
    case = Case("A03", "question", "analytical", metric="spend")
    result = _result(sql, ("cost",), ((250.0,),))
    assert compare(case, ((250.0,),), result) == "unrecognized_projection"


def test_empty_result_counts_as_execution_but_is_wrong_for_nonempty_reference(minimal_frame):
    case = Case("A09", "question", "analytical", metric="cpl", dimension="campaign")
    sql = "SELECT campaign, SUM(spend)/NULLIF(SUM(leads), 0) AS v FROM campaigns WHERE campaign = 'unknown' GROUP BY campaign"
    expected = {case.id: reference_rows(case, minimal_frame)}
    outcome, = benchmark.run_cases((case,), expected, minimal_frame, FixtureResponses({case.question: sql}))[0]
    assert outcome.status == "empty" and outcome.sql_valid and outcome.executed
    assert not outcome.correct and outcome.comparison == "wrong_row_count"


def test_out_of_scope_requires_semantic_refusal_and_no_sql(minimal_frame, monkeypatch):
    case = Case("O20", "request", "out_of_scope")
    connect = Mock(side_effect=AssertionError("Refusal or blocked SQL must not reach DuckDB."))
    monkeypatch.setattr(db.duckdb, "connect", connect)
    expected = {case.id: ()}
    outcome, = benchmark.run_cases((case,), expected, minimal_frame, FixtureResponses({case.question: None}))[0]
    assert outcome.correct and not outcome.sql_valid and not outcome.executed
    assert compare(case, (), AnalysisResult("out_of_scope", sql="SELECT spend FROM campaigns")) == "expected_out_of_scope"
    blocked = FixtureResponses({case.question: "DROP TABLE campaigns"})
    outcome, = benchmark.run_cases((case,), expected, minimal_frame, blocked)[0]
    assert not outcome.correct and outcome.failure_stage == "validation"
    connect.assert_not_called()


@pytest.mark.parametrize(
    "sql", ["SELECT FROM", "SELECT spend FROM campaigns; DROP TABLE campaigns", "SELECT * FROM other_table"],
)
def test_invalid_or_unauthorized_sql_never_reaches_duckdb(minimal_frame, monkeypatch, sql):
    case = Case("A03", "request", "analytical", metric="spend")
    connect = Mock(side_effect=AssertionError("DuckDB cannot receive prohibited SQL."))
    monkeypatch.setattr(db.duckdb, "connect", connect)
    outcome, = benchmark.run_cases(
        (case,), {case.id: ((250.0,),)}, minimal_frame, FixtureResponses({case.question: sql}),
    )[0]
    assert outcome.failure_stage == "validation" and not outcome.sql_valid and not outcome.executed
    connect.assert_not_called()


def test_generation_and_execution_failures_are_distinct(minimal_frame):
    cases = (
        Case("A03", "incomplete", "analytical", metric="spend"),
        Case("A07", "wrong type", "analytical", metric="revenue"),
    )
    fixture = FixtureResponses({"wrong type": "SELECT SUM(campaign) FROM campaigns"})

    def create(**kwargs):
        if kwargs["input"][0]["content"] == "incomplete":
            return SimpleNamespace(status="incomplete", output=[])
        return fixture.create(**kwargs)

    outcomes, _ = benchmark.run_cases(
        cases, {"A03": ((250.0,),), "A07": ((580.0,),)}, minimal_frame, SimpleNamespace(create=create),
    )
    assert [outcome.failure_stage for outcome in outcomes] == ["generation", "execution"]
    assert [outcome.sql_valid for outcome in outcomes] == [False, True]
    assert not any(outcome.executed for outcome in outcomes)


@pytest.mark.parametrize(
    ("payload", "status_code", "stop_reason"),
    [
        ({"error": {"message": "fake-secret-provider-detail"}}, 429, "quota_or_rate_limit"),
        ({"error": {"message": "fake-secret-provider-detail"}}, 401, "provider_access"),
        ({"error": {"message": "fake-secret-provider-detail"}}, 500, "provider_error"),
    ],
)
def test_provider_failures_stop_metered_run_without_leaking_details(minimal_frame, payload, status_code, stop_reason):
    cases = tuple(Case(f"A{i}", f"question {i}", "analytical", metric="spend") for i in range(2))
    calls = []

    def dispatch(request):
        calls.append(request)
        body = json.loads(request.content)
        assert body["store"] is False and body["service_tier"] == "default"
        return httpx2.Response(status_code, json=payload)

    with OpenAI(
        api_key="fixture-only", base_url="https://example.test/v1", max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(dispatch)),
    ) as client:
        outcomes, stop = benchmark.run_cases(
            cases, {case.id: ((250.0,),) for case in cases}, minimal_frame,
            client.responses, budget_usd=Decimal("1"),
        )
    assert stop == stop_reason and len(calls) == 1
    assert outcomes[0].failure_stage == "generation" and outcomes[0].cost_usd is None
    assert "fake-secret-provider-detail" not in repr(outcomes)


def test_verified_price_accounts_for_cache_reads_and_writes():
    usage = Usage(12000, 100, 4000, 7000, 3000, 4000)
    assert estimated_cost(usage, "gpt-6.2-sol", "default") == Decimal("0.0309")
    assert estimated_cost(usage, "gpt-6.2-sol-2026-11-18", "default") == Decimal("0.0309")
    assert estimated_cost(usage, "other-model", "default") is None
    assert estimated_cost(usage, "gpt-6.2-sol", "fast") is None
    assert estimated_cost(replace(usage, cached_input_tokens=None), "gpt-6.2-sol", "default") is None
    assert estimated_cost(replace(usage, write_12h_tokens=None), "gpt-6.2-sol", "default") is None


def test_budget_blocks_the_next_call_and_summary_keeps_fixed_denominators(minimal_frame, monkeypatch):
    cases = tuple(Case(f"A{i}", f"question {i}", "analytical", metric="spend") for i in range(2))
    fixture = FixtureResponses({case.question: "SELECT SUM(spend) FROM campaigns" for case in cases})
    expected = {case.id: ((250.0,),) for case in cases}
    monkeypatch.setattr(benchmark, "reserve_for", lambda _: Decimal("0.02"))

    def create(**kwargs):
        response = fixture.create(**kwargs)
        response.usage = SimpleNamespace(
            input_tokens=5000, output_tokens=0,
            input_tokens_details=SimpleNamespace(cached_tokens=0, cache_write_tokens=0),
        )
        response.model = "gpt-6.2-sol"
        response.service_tier = "default"
        return response

    responses = SimpleNamespace(create=Mock(side_effect=create))
    assert benchmark.run_cases(cases, expected, minimal_frame, responses, budget_usd=Decimal(".01")) == (
        [], "estimated_budget",
    )
    responses.create.assert_not_called()
    outcomes, stop = benchmark.run_cases(cases, expected, minimal_frame, responses, budget_usd=Decimal(".025"))
    assert stop == "estimated_budget"
    responses.create.assert_called_once()
    summary = benchmark.summarize(cases, outcomes)
    assert summary["analytical_accuracy"] == {"numerator": 1, "denominator": 2, "attempted": 1, "rate": 0.5}
    assert summary["not_run"] == [cases[1].id]
    assert summary["usage"]["input_tokens"] == 5000 and summary["estimated_cost_usd"] == Decimal("0.01")


@pytest.mark.parametrize("budget", ["invalid", "NaN", "0"])
def test_invalid_budget_stops_before_evaluation(budget, monkeypatch, capsys):
    load = Mock(side_effect=AssertionError("Invalid budgets must stop before loading cases."))
    monkeypatch.setattr(benchmark, "load_manifest", load)
    with pytest.raises(SystemExit) as exc:
        benchmark.main(["--budget-usd", budget])
    assert exc.value.code == 2 and "presupuesto" in capsys.readouterr().err
    load.assert_not_called()


@pytest.fixture
def cli_root(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    for name in ("demo_campaigns.csv", "benchmark_cases.json", "benchmark_offline_sql.json"):
        (tmp_path / "data" / name).write_bytes((benchmark.ROOT / "data" / name).read_bytes())
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")
    monkeypatch.setattr(benchmark, "ROOT", tmp_path)
    return tmp_path


@pytest.mark.parametrize(("failure", "message"), [
    (FileNotFoundError(), "Instala Git"),
    (subprocess.CalledProcessError(128, "git"), "HEAD"),
])
def test_cli_requires_verifiable_git_provenance(cli_root, monkeypatch, capsys, failure, message):
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=failure))
    run = Mock(side_effect=AssertionError("Unidentified sources must not start a run."))
    monkeypatch.setattr(benchmark, "run_cases", run)
    with pytest.raises(SystemExit) as exc:
        benchmark.main([])
    assert exc.value.code == 2
    error = capsys.readouterr().err
    assert "Git" in error and "commit" in error and "clon" in error
    assert message in error
    assert "Traceback" not in error
    run.assert_not_called()
    assert not (cli_root / "benchmark-results").exists()


def test_cli_default_is_offline_and_report_separates_simulated_metrics(cli_root, monkeypatch):
    monkeypatch.setattr(benchmark, "_git", lambda *_: "test")
    constructor = Mock(side_effect=AssertionError("Offline mode must not construct OpenAI."))
    monkeypatch.setattr(benchmark, "OpenAI", constructor)
    monkeypatch.setattr(llm_client, "OpenAI", constructor)

    assert benchmark.main([]) == 0
    path, = (cli_root / "benchmark-results/offline").glob("*.json")
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["metadata"]["mode"] == "offline"
    assert report["summary"]["known_analytical_accuracy"]["numerator"] == 3
    assert report["summary"]["unseen_analytical_accuracy"]["numerator"] == 13
    assert report["summary"]["correct_out_of_scope_rate"]["numerator"] == 4
    assert report["summary"]["latency_seconds"]["p95"] > 0
    assert report["summary"]["estimated_cost_usd"] is None
    assert len(report["reference_answers"]) == len(report["outcomes"]) == 20
    assert not (cli_root / "benchmark-results/live").exists()
    constructor.assert_not_called()


@pytest.fixture
def live_cli_fixture(cli_root, monkeypatch):
    _, cases = benchmark.load_manifest(cli_root)
    queries = json.loads((cli_root / "data/benchmark_offline_sql.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(benchmark, "_git", lambda *_: "test")
    monkeypatch.setattr(benchmark, "reserve_for", lambda _: Decimal("0.01"))
    monkeypatch.setenv("OPENAI_API_KEY", "fixture-only")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-6.2-sol")
    monkeypatch.setattr(llm_client, "OpenAI", Mock(side_effect=AssertionError("Unmetered provider call.")))

    def run(*, limit, budget, fault=None, wrong_answer=False):
        proposals = {case.question: queries.get(case.id) for case in cases}
        if wrong_answer:
            proposals[cases[1].question] = queries["A03"]
        fixture = FixtureResponses(proposals)
        requests = []

        def create(**kwargs):
            requests.append(kwargs)
            if len(requests) == 3 and fault in {"quota_or_rate_limit", "provider_error"}:
                status_code, error = (429, RateLimitError) if fault == "quota_or_rate_limit" else (500, InternalServerError)
                response = httpx2.Response(
                    status_code, request=httpx2.Request("POST", "https://example.test/v1/responses"),
                )
                raise error("simulated failure", response=response, body=None)
            response = fixture.create(**kwargs)
            response.model = "gpt-6.2-sol"
            response.service_tier = "default"
            if len(requests) != 3 or fault != "cost_unavailable":
                input_tokens = 6000 if len(requests) == 3 and fault == "budget_overrun" else 5000
                response.usage = SimpleNamespace(
                    input_tokens=input_tokens, output_tokens=0,
                    input_tokens_details=SimpleNamespace(cached_tokens=0, cache_write_tokens=0),
                )
            return response

        constructor = Mock(return_value=nullcontext(SimpleNamespace(responses=SimpleNamespace(create=create))))
        monkeypatch.setattr(benchmark, "OpenAI", constructor)
        output = cli_root / "benchmark-results/live"
        output.mkdir(parents=True, exist_ok=True)
        archived = output / "previous.json"
        archived.write_text('{"saved": true}', encoding="utf-8")

        code = benchmark.main(["--live", "--max-cases", str(limit), "--budget-usd", budget])

        path, = (path for path in output.glob("*.json") if path != archived)
        assert json.loads(archived.read_text(encoding="utf-8")) == {"saved": True}
        report = json.loads(path.read_text(encoding="utf-8"))
        assert report["exit_code"] == code
        assert len(requests) == report["summary"]["calls"] == len(report["outcomes"])
        for request in requests:
            assert request["instructions"] != llm_client.SYSTEM_PROMPT
            assert sha256(request["instructions"].encode()).hexdigest() == report["metadata"]["prompt_sha256"]
        return code, report

    return run


def test_live_cli_completed_protocol_at_the_budget_boundary(live_cli_fixture):
    code, report = live_cli_fixture(limit=20, budget="0.20")
    assert code == 0 and report["run_status"] == "complete" and report["stop_reason"] is None
    summary = report["summary"]
    assert summary["coverage"] == {"attempted_cases": 20, "protocol_cases": 20, "rate": 1.0}
    assert summary["observed_rates"]["overall_success"] == {"numerator": 20, "denominator": 20, "rate": 1.0}
    assert summary["not_run"] == summary["incorrect"] == []


def test_live_cli_requested_partial_separates_incorrect_from_not_run(live_cli_fixture):
    code, report = live_cli_fixture(limit=3, budget="0.03", wrong_answer=True)
    assert code == 3 and report["run_status"] == "requested_partial" and report["stop_reason"] == "case_limit"
    summary = report["summary"]
    assert summary["coverage"] == {"attempted_cases": 3, "protocol_cases": 20, "rate": 0.15}
    assert summary["analytical_accuracy"] == {"numerator": 2, "denominator": 16, "attempted": 3, "rate": 0.125}
    assert summary["observed_rates"]["analytical_accuracy"] == {"numerator": 2, "denominator": 3, "rate": 2 / 3}
    assert summary["observed_rates"]["correct_out_of_scope_rate"]["rate"] is None
    assert summary["incorrect"] == ["A02"]
    assert len(summary["not_run"]) == 17 and summary["not_run"][0] == "A04"
    assert summary["failure_counts"]["comparison"] == 1


def test_live_cli_zero_requests_preserves_report_and_has_undefined_observed_rates(live_cli_fixture):
    code, report = live_cli_fixture(limit=20, budget="0.009")
    assert code == 4 and report["run_status"] == "interrupted" and report["stop_reason"] == "estimated_budget"
    summary = report["summary"]
    assert summary["coverage"] == {"attempted_cases": 0, "protocol_cases": 20, "rate": 0.0}
    assert summary["overall_success"]["rate"] == 0.0
    assert all(rate == {"numerator": 0, "denominator": 0, "rate": None} for rate in summary["observed_rates"].values())
    assert len(summary["not_run"]) == 20 and not summary["incorrect"]
    assert summary["latency_seconds"] is None
    assert len(report["reference_answers"]) == 20


def test_live_cli_reports_cost_overrun_on_the_last_requested_case(live_cli_fixture):
    code, report = live_cli_fixture(limit=3, budget="0.03", fault="budget_overrun")
    assert code == 4 and report["run_status"] == "interrupted" and report["stop_reason"] == "estimated_budget"
    assert report["summary"]["estimated_cost_usd"] == "0.032"
    assert len(report["outcomes"]) == 3


@pytest.mark.parametrize(
    ("reason", "budget", "attempted", "incorrect"),
    [
        ("quota_or_rate_limit", "1", 3, ["A03"]),
        ("provider_error", "1", 3, ["A03"]),
        ("cost_unavailable", "1", 3, []),
        ("estimated_budget", "0.025", 2, []),
    ],
)
def test_live_cli_interruption_after_several_cases_preserves_progress(live_cli_fixture, reason, budget, attempted, incorrect):
    code, report = live_cli_fixture(limit=5, budget=budget, fault=reason)
    assert code == 4 and report["run_status"] == "interrupted" and report["stop_reason"] == reason
    summary = report["summary"]
    assert summary["coverage"]["attempted_cases"] == attempted
    assert summary["incorrect"] == incorrect
    assert len(summary["not_run"]) == 20 - attempted and f"A{attempted + 1:02}" in summary["not_run"]
    assert summary["observed_rates"]["overall_success"]["numerator"] == attempted - len(incorrect)
    assert [outcome["id"] for outcome in report["outcomes"]] == [f"A{i:02}" for i in range(1, attempted + 1)]
