"""Validate a small, read-only DuckDB dialect for campaign analytics."""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import ErrorLevel, SqlglotError

from campaignlens.schema import REQUIRED_COLUMNS

MAX_SQL_LENGTH = 8_192
MAX_RESULT_ROWS = 1_000
_MAX_LIMIT_VALUE = (1 << 63) - 1  # DuckDB LIMIT takes a signed BIGINT.

_SELECT_CLAUSES = {
    "expressions", "from_", "distinct", "where", "group", "having", "order", "limit",
}
_FUNCTIONS = {
    exp.Sum, exp.Avg, exp.Min, exp.Max, exp.Count, exp.Nullif, exp.Coalesce,
    exp.Round, exp.Abs, exp.TimestampTrunc, exp.Cast,
}
_NODES = {
    exp.Select, exp.From, exp.Table, exp.TableAlias, exp.Identifier, exp.Column,
    exp.Alias, exp.Distinct, exp.Where, exp.Group, exp.Having, exp.Order,
    exp.Ordered, exp.Limit, exp.Star, exp.Literal, exp.Boolean, exp.Null,
    exp.DataType, exp.Var, exp.Paren, exp.Add, exp.Sub, exp.Mul, exp.Div,
    exp.Mod, exp.Neg, exp.EQ, exp.NEQ, exp.GT, exp.GTE, exp.LT, exp.LTE,
    exp.And, exp.Or, exp.Not, exp.Is, exp.Between, exp.In, exp.Like,
} | _FUNCTIONS
_CAST_TYPES = {
    exp.DataType.Type.DATE, exp.DataType.Type.INT, exp.DataType.Type.BIGINT,
    exp.DataType.Type.DOUBLE,
}
_DATE_UNITS = {"DAY", "WEEK", "MONTH", "QUARTER", "YEAR"}


class SQLValidationError(ValueError):
    """The input is invalid SQL or falls outside the query policy."""


def _has_extra_args(node: exp.Expr, allowed: set[str]) -> bool:
    """Ignore empty parser defaults, but reject options outside the policy."""
    return any(value for name, value in node.args.items() if name not in allowed)


def _validate_select(query: exp.Select) -> None:
    if not query.expressions or _has_extra_args(query, _SELECT_CLAUSES):
        raise SQLValidationError("El SELECT contiene una cláusula no permitida.")

    source = query.args.get("from_")
    table = source.this if type(source) is exp.From else None
    if (
        type(table) is not exp.Table
        or _has_extra_args(source, {"this"})
        or type(table.this) is not exp.Identifier
        or table.name.lower() != "campaigns"
        or _has_extra_args(table, {"this", "alias"})
    ):
        raise SQLValidationError("La única tabla permitida es campaigns, sin esquema ni catálogo.")

    qualifier = table.alias_or_name.lower()
    aliases = {
        projection.alias.lower() for projection in query.expressions
        if type(projection) is exp.Alias
    }

    for node in query.walk():
        if type(node) not in _NODES:
            raise SQLValidationError("La consulta contiene sintaxis o funciones no permitidas.")
        if type(node) is exp.Column:
            if _has_extra_args(node, {"this", "table"}) or (
                node.table and node.table.lower() != qualifier
            ):
                raise SQLValidationError("La consulta contiene un calificador de columna no permitido.")
            if node.name.lower() in REQUIRED_COLUMNS:
                continue
            if not node.table and node.name.lower() in aliases and node.find_ancestor(exp.Order):
                continue
            raise SQLValidationError("La consulta contiene una columna fuera del contrato.")
        if type(node) is exp.TableAlias and _has_extra_args(node, {"this"}):
            raise SQLValidationError("No se permite renombrar las columnas de la tabla.")
        if type(node) is exp.Star and (
            type(node.parent) is not exp.Count
            or node is not node.parent.this
            or _has_extra_args(node, set())
        ):
            raise SQLValidationError("El comodín solo se admite en COUNT(*).")
        if type(node) is exp.DataType and (
            node.this not in _CAST_TYPES or _has_extra_args(node, {"this"})
        ):
            raise SQLValidationError("El tipo de dato solicitado no está permitido.")
        if type(node) is exp.Var and (
            type(node.parent) is not exp.TimestampTrunc
            or node.arg_key != "unit"
            or node.name.upper() not in _DATE_UNITS
        ):
            raise SQLValidationError("DATE_TRUNC requiere una unidad de fecha permitida.")


def _row_limit(query: exp.Select) -> int:
    limit = query.args.get("limit")
    if limit is None:
        return MAX_RESULT_ROWS

    if type(limit) is not exp.Limit or _has_extra_args(limit, {"expression"}):
        raise SQLValidationError("LIMIT debe ser un entero no negativo.")

    value = limit.expression
    if type(value) is not exp.Literal or value.is_string:
        raise SQLValidationError("LIMIT debe ser un entero no negativo.")

    digits = value.this
    if not isinstance(digits, str) or not digits.isascii() or not digits.isdecimal():
        raise SQLValidationError("LIMIT debe ser un entero no negativo.")

    digits = digits.lstrip("0") or "0"
    if len(digits) > len(str(_MAX_LIMIT_VALUE)):
        raise SQLValidationError("LIMIT supera el máximo entero admitido por DuckDB.")

    count = int(digits)
    if count > _MAX_LIMIT_VALUE:
        raise SQLValidationError("LIMIT supera el máximo entero admitido por DuckDB.")
    return min(MAX_RESULT_ROWS, count)


def validate_sql(sql: str) -> str:
    """Return canonical SQL with a row cap, or reject it before execution."""
    if not isinstance(sql, str) or not sql.strip() or len(sql) > MAX_SQL_LENGTH:
        raise SQLValidationError("La consulta está vacía o supera el límite de longitud.")

    try:
        statements = [
            statement for statement in sqlglot.parse(sql, read="duckdb")
            if statement is not None and type(statement) is not exp.Semicolon
        ]
        if len(statements) != 1 or type(statements[0]) is not exp.Select:
            raise SQLValidationError("Solo se admite una sentencia SELECT.")

        query = statements[0]
        _validate_select(query)
        query.limit(_row_limit(query), copy=False)
        return query.sql(
            dialect="duckdb", identify=True, comments=False, unsupported_level=ErrorLevel.RAISE,
        )
    except (SqlglotError, RecursionError):
        raise SQLValidationError("La consulta SQL no es válida o es demasiado compleja.") from None
