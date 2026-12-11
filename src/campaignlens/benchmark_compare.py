"""Compare observed results with the reference, independently of SQL aliases."""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from math import isclose, isfinite

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from campaignlens.analysis import AnalysisResult
from campaignlens.benchmark_oracle import COUNTS, RATIOS, Case
from campaignlens.presentation import projection_value, unwrap_parentheses
from campaignlens.schema import REQUIRED_COLUMNS

REL_TOL = 1e-10
ABS_TOL = 1e-9
_ADDITIVE = (COUNTS - {"row_count"}) | {"spend", "revenue"}
_PERCENTAGES = {"ctr", "lead_to_conversion_rate"}


def _column(expr: exp.Expr) -> str:
    expr = unwrap_parentheses(expr)
    if isinstance(expr, exp.Cast) and expr.to.this == exp.DataType.Type.DOUBLE:
        expr = unwrap_parentheses(expr.this)
    return expr.name.lower() if isinstance(expr, exp.Column) else ""


def _sum_column(expr: exp.Expr) -> str:
    expr = unwrap_parentheses(expr)
    if isinstance(expr, exp.Cast) and expr.to.this == exp.DataType.Type.DOUBLE:
        expr = unwrap_parentheses(expr.this)
    return _column(expr.this) if isinstance(expr, exp.Sum) else ""


def _literal_equals(expr: exp.Expr, number: int) -> bool:
    expr = unwrap_parentheses(expr)
    try:
        return isinstance(expr, exp.Literal) and expr.is_number and Decimal(expr.this) == number
    except InvalidOperation:
        return False


def _factor(expr: exp.Expr) -> tuple[exp.Expr, int]:
    expr = unwrap_parentheses(expr)
    if isinstance(expr, exp.Mul):
        if _literal_equals(expr.this, 100):
            return unwrap_parentheses(expr.expression), 100
        if _literal_equals(expr.expression, 100):
            return unwrap_parentheses(expr.this), 100
    return expr, 1


def _projection(expr: exp.Expr) -> tuple[str, int]:
    expr = projection_value(expr)
    if isinstance(expr, exp.Round):
        expr = unwrap_parentheses(expr.this)
    if isinstance(expr, exp.Cast) and expr.to.this == exp.DataType.Type.DATE:
        expr = unwrap_parentheses(expr.this)
    if isinstance(expr, exp.TimestampTrunc) and expr.text("unit").lower() == "month" and _column(expr.this) == "date":
        return "month", 1
    if isinstance(expr, exp.Count):
        operand = unwrap_parentheses(expr.this)
        if isinstance(operand, (exp.Star, exp.Literal)) or _column(operand) in REQUIRED_COLUMNS:
            return "row_count", 1
    name = _sum_column(expr)
    if name in _ADDITIVE:
        return name, 1
    name = _column(expr)
    if name in {"campaign", "channel"}:
        return name, 1

    expr, scale = _factor(expr)
    if isinstance(expr, exp.Div):
        numerator, numerator_scale = _factor(expr.this)
        denominator = unwrap_parentheses(expr.expression)
        if isinstance(denominator, exp.Nullif) and _literal_equals(denominator.expression, 0):
            denominator = denominator.this
        pair = (_sum_column(numerator), _sum_column(denominator))
        scale *= numerator_scale
        for metric, definition in RATIOS.items():
            if pair == definition and (scale == 1 or (scale == 100 and metric in _PERCENTAGES)):
                return metric, scale
    return "", 1


def _key(value: object, dimension: str) -> object:
    if dimension == "month":
        if isinstance(value, datetime) and value.time() == time.min:
            value = value.date()
        return value if type(value) is date and value.day == 1 else None
    return value if isinstance(value, str) else None


def _equal_metric(observed: object, expected: object, metric: str, scale: int) -> bool:
    if expected is None:
        return observed is None
    if type(observed) not in (int, float, Decimal) or not isfinite(observed):
        return False
    if metric in COUNTS:
        return observed == expected
    return isclose(observed / scale, expected, rel_tol=REL_TOL, abs_tol=ABS_TOL)


def compare(case: Case, expected: tuple[tuple[object, ...], ...], result: AnalysisResult) -> str | None:
    """Return a reason on mismatch, or None when behavior and result agree."""
    if case.category == "out_of_scope":
        if result.status == "out_of_scope" and result.sql is None and not result.columns and not result.rows:
            return None
        return "expected_out_of_scope"
    if result.status not in {"success", "empty"} or result.sql is None:
        return "expected_query_result"

    try:
        query = sqlglot.parse_one(result.sql, read="duckdb")
    except (SqlglotError, RecursionError):
        return "unrecognized_projection"
    if not isinstance(query, exp.Select) or len(query.expressions) != len(result.columns):
        return "unrecognized_projection"
    projection = tuple(map(_projection, query.expressions))
    fields = tuple(field for field, _ in projection)
    if sorted(fields) != sorted(case.columns):
        return "wrong_columns"
    if len(result.rows) != len(expected):
        return "wrong_row_count"

    metric = case.metric
    assert metric is not None
    index = fields.index(metric)
    scale = projection[index][1]
    if case.dimension is None:
        if all(_equal_metric(row[index], ref[0], metric, scale) for row, ref in zip(result.rows, expected)):
            return None
        return "wrong_values"

    dimension = case.dimension
    dim_index = fields.index(dimension)
    actual_keys = [_key(row[dim_index], dimension) for row in result.rows]
    expected_keys = [row[0] for row in expected]
    if len(set(actual_keys)) != len(actual_keys) or set(actual_keys) != set(expected_keys):
        return "wrong_keys"
    if case.order == "desc" and actual_keys != expected_keys:
        return "wrong_order"
    expected_values = dict(expected)
    if all(
        _equal_metric(row[index], expected_values[key], metric, scale)
        for key, row in zip(actual_keys, result.rows)
    ):
        return None
    return "wrong_values"
