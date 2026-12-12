from __future__ import annotations

from datetime import date
from math import inf
from pathlib import Path
from unittest.mock import MagicMock, Mock

import duckdb
import pandas as pd
import pytest

from campaignlens import db
from campaignlens.data_loader import load_campaign_csv
from campaignlens.db import QueryExecutionError, QueryResult, execute_query
from campaignlens.demo_queries import DEMO_QUERIES
from campaignlens.llm_client import CPM_SQL
from campaignlens.metrics import calculate_kpis
from campaignlens.sql_validator import MAX_RESULT_ROWS, SQLValidationError, validate_sql


@pytest.fixture(scope="module")
def demo_frame():
    return load_campaign_csv(Path(__file__).resolve().parents[1] / "data" / "demo_campaigns.csv")


def test_demo_top_campaign_matches_pandas(demo_frame):
    totals = demo_frame.groupby("campaign")["spend"].sum()
    result = execute_query(demo_frame, DEMO_QUERIES["mayor_inversion"])

    assert result.columns == ("campaign", "total_spend")
    assert len(result.rows) == 1
    campaign, spend = result.rows[0]
    assert campaign == totals.idxmax()
    assert spend == pytest.approx(totals.max())


@pytest.mark.parametrize(
    ("example", "numerator", "denominator", "metric"),
    [
        ("mejor_ctr", "clicks", "impressions", "ctr"),
        ("mayor_roas", "revenue", "spend", "roas"),
    ],
)
def test_demo_top_channel_matches_pandas(demo_frame, example, numerator, denominator, metric):
    totals = demo_frame.groupby("channel")[[numerator, denominator]].sum()
    ratios = (totals[numerator] / totals[denominator]).dropna()
    result = execute_query(demo_frame, DEMO_QUERIES[example])

    assert result.columns == ("channel", metric)
    assert len(result.rows) == 1
    channel, value = result.rows[0]
    assert channel == ratios.idxmax()
    assert value == pytest.approx(ratios.max())


def test_demo_cpl_by_campaign_matches_pandas(demo_frame):
    totals = demo_frame.groupby("campaign")[["spend", "leads"]].sum()
    result = execute_query(demo_frame, DEMO_QUERIES["cpl_por_campana"])

    assert result.columns == ("campaign", "cpl")
    assert [campaign for campaign, _ in result.rows] == totals.index.tolist()
    assert [value for _, value in result.rows] == pytest.approx(totals["spend"] / totals["leads"])


def test_demo_monthly_spend_matches_pandas(demo_frame):
    months = demo_frame["date"].dt.to_period("M")
    totals = demo_frame.groupby(months)["spend"].sum()
    result = execute_query(demo_frame, DEMO_QUERIES["inversion_por_mes"])

    assert result.columns == ("month", "total_spend")
    assert [month for month, _ in result.rows] == [
        date(period.year, period.month, 1) for period in totals.index
    ]
    assert [value for _, value in result.rows] == pytest.approx(totals.tolist())


def test_fixture_uses_ratio_of_sums(minimal_frame):
    result = execute_query(minimal_frame, DEMO_QUERIES["mejor_ctr"])
    assert result.rows == (("Search", pytest.approx(101 / 1100)),)
    assert result.rows[0][1] != pytest.approx((100 / 1000 + 1 / 100) / 2)


def test_tied_rankings_use_channel_name(minimal_frame):
    tied = pd.concat([minimal_frame, minimal_frame.assign(channel="Display")])
    assert execute_query(tied, DEMO_QUERIES["mejor_ctr"]).rows[0][0] == "Display"


def test_zero_denominators_return_none_or_exclude_undefined_rankings(minimal_frame):
    frame = minimal_frame.assign(impressions=0, spend=0, leads=0, clicks=0)
    assert execute_query(frame, DEMO_QUERIES["mejor_ctr"]).rows == ()
    assert execute_query(frame, DEMO_QUERIES["mayor_roas"]).rows == ()
    assert execute_query(frame, DEMO_QUERIES["cpl_por_campana"]).rows == (("Brand", None),)
    sql = "SELECT SUM(revenue) / SUM(spend) AS undefined, SUM(clicks) / 1 AS zero FROM campaigns"
    assert execute_query(frame, sql) == QueryResult(("undefined", "zero"), ((None, 0.0),))


def test_prompt_cpm_matches_the_dashboard_ratio_of_sums(minimal_frame):
    sql = f"SELECT {CPM_SQL} AS cpm FROM campaigns"
    assert validate_sql(sql).endswith(f"LIMIT {MAX_RESULT_ROWS}")
    expected = pytest.approx(250_000 / 1100)
    assert execute_query(minimal_frame, sql).rows == ((expected,),)
    assert calculate_kpis(minimal_frame)["cpm"] == expected


@pytest.mark.parametrize(
    ("spend", "impressions", "sql_cpm", "dashboard_cpm"),
    [
        (100.0, 0, None, None),
        (0.0, 100, 0.0, 0.0),
        (1e308, 10_000, 1e307, 1e307),
        (1e308, 1, inf, None),
        (5e-324, 1, 1000 * 5e-324, 1000 * 5e-324),
    ],
    ids=["zero-denominator", "zero-numerator", "intermediate-overflow", "nonfinite-result", "subnormal"],
)
def test_prompt_cpm_preserves_representable_values(minimal_csv, spend, impressions, sql_cpm, dashboard_cpm):
    header, row, _ = minimal_csv.splitlines(keepends=True)
    row = row.replace(b",1000,100,200.0,", f",{impressions},100,{spend},".encode())
    frame = load_campaign_csv(header + row)
    sql = f"SELECT {CPM_SQL} AS cpm FROM campaigns"
    expected = pytest.approx(sql_cpm, rel=1e-15, abs=0) if sql_cpm is not None else None
    expected_dashboard = pytest.approx(dashboard_cpm, rel=1e-15, abs=0) if dashboard_cpm is not None else None
    assert execute_query(frame, sql).rows == ((expected,),)
    assert calculate_kpis(frame)["cpm"] == expected_dashboard
    if spend == 1e308 and impressions == 10_000:
        previous = "SELECT 1000 * SUM(spend) / NULLIF(SUM(impressions), 0) AS cpm FROM campaigns"
        assert execute_query(frame, previous).rows == ((inf,),)


def test_empty_result_keeps_columns_and_empty_aggregate_keeps_null(minimal_frame):
    filtered = "FROM campaigns WHERE campaign = 'unknown'"
    assert execute_query(
        minimal_frame, f"SELECT campaign, spend {filtered}"
    ) == QueryResult(("campaign", "spend"), ())
    assert execute_query(
        minimal_frame, f"SELECT COUNT(*) AS rows_found, SUM(spend) AS total {filtered}"
    ) == QueryResult(("rows_found", "total"), ((0, None),))


def test_valid_syntax_with_table_alias_date_filter_and_comment(minimal_frame):
    sql = """
        SELECT c.spend, 'sql; text' AS label
        FROM "Campaigns" AS c
        WHERE c.date > DATE '2026-01-01'
        ORDER BY c.spend; -- a trailing comment
    """
    assert execute_query(minimal_frame, sql) == QueryResult(("spend", "label"), ((50.0, "sql; text"),))


@pytest.mark.parametrize(
    ("limit", "expected"),
    [("", MAX_RESULT_ROWS), ("LIMIT 999999", MAX_RESULT_ROWS), ("LIMIT 2", 2), ("LIMIT 0", 0)],
)
def test_enforces_maximum_rows_without_changing_smaller_limits(minimal_frame, limit, expected):
    frame = pd.concat([minimal_frame] * (MAX_RESULT_ROWS // len(minimal_frame) + 1))
    result = execute_query(frame, f"SELECT spend FROM campaigns ORDER BY spend {limit}")

    assert len(result.rows) == expected


def test_wraps_engine_error_for_wrong_expression_types(minimal_frame):
    with pytest.raises(QueryExecutionError, match="DuckDB no pudo ejecutar"):
        execute_query(minimal_frame, "SELECT SUM(campaign) FROM campaigns")


def test_duckdb_uses_a_five_second_execution_timeout():
    with duckdb.connect(":memory:", config=db._DUCKDB_CONFIG) as connection:
        assert connection.execute("SELECT current_setting('max_execution_time')").fetchone() == (5000,)


def test_duckdb_connection_disables_external_access_and_disk_spill():
    with duckdb.connect(":memory:", config=db._DUCKDB_CONFIG) as connection:
        settings = connection.execute(
            "SELECT current_setting('enable_external_access'), "
            "current_setting('python_enable_replacements'), current_setting('autoinstall_known_extensions'), "
            "current_setting('autoload_known_extensions'), current_setting('lock_configuration'), "
            "current_setting('temp_directory'), current_setting('threads')"
        ).fetchone()
    assert settings == (False, False, False, False, True, "", 1)


@pytest.mark.parametrize("repeat_column", [False, True])
def test_noncanonical_frame_is_rejected_before_connection(minimal_frame, monkeypatch, repeat_column):
    def fail_connect(*args, **kwargs):
        pytest.fail("A noncanonical frame must not reach DuckDB")

    monkeypatch.setattr(duckdb, "connect", fail_connect)
    frame = (
        pd.concat([minimal_frame, minimal_frame[["spend"]]], axis=1)
        if repeat_column else minimal_frame.drop(columns=["spend"])
    )
    with pytest.raises(ValueError, match="columnas canónicas"):
        execute_query(frame, "SELECT COUNT(*) FROM campaigns")


@pytest.mark.parametrize("types", [
    (),
    (duckdb.StatementType.SELECT, duckdb.StatementType.SELECT),
    (duckdb.StatementType.INSERT,),
])
def test_duckdb_statement_disagreement_stops_before_execution(minimal_frame, monkeypatch, types):
    connection = MagicMock()
    connection.extract_statements.return_value = [Mock(type=kind) for kind in types]
    connect = MagicMock()
    connect.return_value.__enter__.return_value = connection
    monkeypatch.setattr(duckdb, "connect", connect)
    proposal = "SELECT spend FROM campaigns"
    with pytest.raises(SQLValidationError, match="única sentencia SELECT"):
        execute_query(minimal_frame, proposal)
    canonical = validate_sql(proposal)
    assert canonical.endswith("LIMIT 1000")
    connection.extract_statements.assert_called_once_with(canonical)
    connection.execute.assert_not_called()


def test_execute_query_reports_a_native_timeout(minimal_frame, monkeypatch):
    frame = minimal_frame.loc[minimal_frame.index.repeat(250_000)].reset_index(drop=True)
    terms = " + ".join(f"(impressions % {divisor})" for divisor in range(3, 83))
    with monkeypatch.context() as config:
        config.setitem(db._DUCKDB_CONFIG, "max_execution_time", "10")
        with pytest.raises(QueryExecutionError, match="superó el tiempo máximo"):
            execute_query(frame, f"SELECT SUM({terms}) FROM campaigns")

    assert execute_query(minimal_frame, "SELECT COUNT(*) FROM campaigns").rows == ((2,),)
