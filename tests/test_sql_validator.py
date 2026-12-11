from __future__ import annotations

import pytest

from campaignlens.sql_validator import MAX_SQL_LENGTH, SQLValidationError, validate_sql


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
