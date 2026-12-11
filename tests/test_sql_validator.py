from __future__ import annotations

import pytest

from campaignlens.sql_validator import MAX_RESULT_ROWS, MAX_SQL_LENGTH, SQLValidationError, validate_sql


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO campaigns (campaign) VALUES ('Brand')",
        "UPDATE campaigns SET spend = 0",
        "DELETE FROM campaigns",
        "DROP TABLE campaigns",
        "CREATE TABLE summary AS SELECT campaign FROM campaigns",
        "ALTER TABLE campaigns ADD COLUMN extra INT",
        "COPY campaigns TO 'output.csv'",
        "ATTACH 'example.duckdb' AS other",
        "SET threads = 2",
        "PRAGMA version",
        "INSTALL httpfs",
        "LOAD httpfs",
        "SELECT spend INTO summary FROM campaigns",
    ],
)
def test_rejects_writes_ddl_and_administrative_commands(sql):
    with pytest.raises(SQLValidationError):
        validate_sql(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT spend FROM other",
        "SELECT spend FROM main.campaigns",
        "SELECT spend FROM memory.main.campaigns",
        "SELECT 1",
        "SELECT extra FROM campaigns",
        "SELECT campaign FROM campaigns WHERE extra = 'x'",
        "SELECT campaign FROM campaigns ORDER BY extra",
        "SELECT other.spend FROM campaigns",
        "SELECT * FROM campaigns",
        "SELECT campaigns.* FROM campaigns",
        "SELECT renamed FROM campaigns AS c(renamed)",
    ],
)
def test_rejects_other_sources_columns_and_projection_wildcards(sql):
    with pytest.raises(SQLValidationError):
        validate_sql(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT campaign FROM read_csv_auto('example.csv')",
        "SELECT campaign FROM 'example.parquet'",
        "SELECT * FROM duckdb_settings()",
        "SELECT getenv('EXAMPLE') FROM campaigns",
        "SELECT current_setting('threads') FROM campaigns",
        "SELECT RANDOM() FROM campaigns",
        "SELECT CURRENT_DATE FROM campaigns",
        "SELECT DATE_TRUNC('hour', date) FROM campaigns",
        "SELECT CAST(spend AS VARCHAR) FROM campaigns",
    ],
)
def test_rejects_external_system_and_unapproved_functions(sql):
    with pytest.raises(SQLValidationError):
        validate_sql(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT spend FROM campaigns; SELECT clicks FROM campaigns",
        "SELECT spend FROM campaigns; -- second statement\nDELETE FROM campaigns",
        "WITH totals AS (SELECT spend FROM campaigns) SELECT spend FROM totals",
        "SELECT spend FROM (SELECT spend FROM campaigns) AS totals",
        "SELECT (SELECT MAX(spend) FROM campaigns) FROM campaigns",
        "SELECT spend FROM campaigns WHERE spend IN (SELECT spend FROM campaigns)",
        "SELECT a.spend FROM campaigns a JOIN campaigns b ON a.campaign = b.campaign",
        "SELECT a.spend FROM campaigns a, campaigns b",
        "SELECT spend FROM campaigns UNION SELECT spend FROM campaigns",
        "SELECT SUM(spend) OVER () FROM campaigns",
        "SELECT spend FROM campaigns LIMIT 1 OFFSET 1",
        "SELECT spend FROM campaigns LIMIT 1 + 1",
        "SELECT spend FROM campaigns LIMIT -1",
        "SELECT spend FROM campaigns LIMIT NULL",
    ],
)
def test_rejects_disallowed_select_forms(sql):
    with pytest.raises(SQLValidationError):
        validate_sql(sql)


@pytest.mark.parametrize(
    "sql",
    ["", "-- comment only", "SELECT FROM campaigns", "SELECT (spend FROM campaigns", " " * MAX_SQL_LENGTH + "SELECT"],
)
def test_rejects_invalid_or_oversized_sql(sql):
    with pytest.raises(SQLValidationError):
        validate_sql(sql)


@pytest.mark.parametrize(
    "literal",
    [
        "9223372036854775808",
        "10000000000000000000",
        pytest.param("9" * 5_000, id="5000-digits"),
    ],
)
def test_rejects_limits_beyond_the_duckdb_bigint_range(literal):
    with pytest.raises(SQLValidationError, match="supera el máximo entero"):
        validate_sql(f"SELECT spend FROM campaigns LIMIT {literal}")


@pytest.mark.parametrize("literal", ["'10'", "1.5", "1e10", "1e5000"])
def test_rejects_limits_that_are_not_integer_literals(literal):
    with pytest.raises(SQLValidationError, match="LIMIT debe ser un entero no negativo"):
        validate_sql(f"SELECT spend FROM campaigns LIMIT {literal}")


@pytest.mark.parametrize(
    ("literal", "expected"),
    [
        ("9223372036854775807", MAX_RESULT_ROWS),
        pytest.param("0" * 5_000 + "2", 2, id="leading-zeros"),
    ],
)
def test_valid_integer_limits_are_normalized_and_capped(literal, expected):
    assert validate_sql(f"SELECT spend FROM campaigns LIMIT {literal}").endswith(f" LIMIT {expected}")
