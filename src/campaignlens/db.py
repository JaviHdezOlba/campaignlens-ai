"""Execute validated campaign queries in a fresh DuckDB connection."""

from __future__ import annotations

from dataclasses import dataclass

import duckdb
import pandas as pd

from campaignlens.schema import REQUIRED_COLUMNS
from campaignlens.sql_validator import SQLValidationError, validate_sql

_DUCKDB_CONFIG = {
    "enable_external_access": "false",
    "python_enable_replacements": "false",
    "autoinstall_known_extensions": "false",
    "autoload_known_extensions": "false",
    "lock_configuration": "true",
    "temp_directory": "",
    "max_temp_directory_size": "0B",
    "max_execution_time": "5000",
    "memory_limit": "256MB",
    "threads": "1",
    "ieee_floating_point_ops": "false",
    "error_on_division_by_zero": "false",
}


class QueryExecutionError(RuntimeError):
    """DuckDB could not execute a query that passed validation."""


@dataclass(frozen=True)
class QueryResult:
    columns: tuple[str, ...]
    rows: tuple[tuple[object, ...], ...]


def execute_query(frame: pd.DataFrame, sql: str) -> QueryResult:
    """Run a query on a validated DataFrame; SQL NULL is returned as None."""
    canonical_sql = validate_sql(sql)
    if frame.columns.has_duplicates or not set(REQUIRED_COLUMNS).issubset(frame.columns):
        raise ValueError("Se requiere un DataFrame validado con las columnas canónicas.")

    try:
        with duckdb.connect(":memory:", config=_DUCKDB_CONFIG) as connection:
            connection.register("campaigns", frame.loc[:, list(REQUIRED_COLUMNS)])
            statements = connection.extract_statements(canonical_sql)
            if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
                raise SQLValidationError("DuckDB debe reconocer una única sentencia SELECT.")

            result = connection.execute(statements[0])
            columns = tuple(column[0] for column in result.description)
            return QueryResult(columns, tuple(result.fetchall()))
    except duckdb.InterruptException:
        raise QueryExecutionError("La consulta superó el tiempo máximo de ejecución en DuckDB.") from None
    except duckdb.Error:
        raise QueryExecutionError("DuckDB no pudo ejecutar la consulta sobre campaigns.") from None
