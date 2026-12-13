"""Localize SQL results without changing the values returned by DuckDB."""

from __future__ import annotations

from calendar import monthrange
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, localcontext
from functools import partial
from math import isfinite

import pandas as pd
import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from campaignlens.analysis import AnalysisResult
from campaignlens.schema import COUNT_COLUMNS


@dataclass(frozen=True)
class Measure:
    label: str
    kind: str
    unit: str = ""


METRICS = {
    "spend": Measure("Inversión", "money", "€"),
    "revenue": Measure("Ingresos", "money", "€"),
    "impressions": Measure("Impresiones", "number"),
    "clicks": Measure("Clics", "number"),
    "leads": Measure("Leads", "number"),
    "conversions": Measure("Conversiones", "number"),
    "ctr": Measure("CTR", "fraction", "%"),
    "cpc": Measure("Coste por clic", "money", "€/clic"),
    "cpm": Measure("Coste por mil impresiones", "money", "€/mil impresiones"),
    "cpl": Measure("Coste por lead", "money", "€/lead"),
    "cpa": Measure("Coste por conversión", "money", "€/conversión"),
    "click_to_lead_rate": Measure("Clic a lead", "fraction", "%"),
    "lead_to_conversion_rate": Measure("Lead a conversión", "fraction", "%"),
    "roas": Measure("ROAS", "ratio", "x"),
}
_DIMENSIONS = {
    "campaign": Measure("Campaña", "category"),
    "channel": Measure("Canal", "category"),
    "date": Measure("Fecha", "date"),
}
_PERIODS = {
    "day": Measure("Día", "date"),
    "week": Measure("Inicio de la semana", "date"),
    "month": Measure("Mes", "month"),
    "quarter": Measure("Trimestre", "quarter"),
    "year": Measure("Año", "year"),
}
_RATIOS = {
    ("clicks", "impressions", 1): "ctr",
    ("spend", "clicks", 1): "cpc",
    ("spend", "impressions", 1000): "cpm",
    ("spend", "leads", 1): "cpl",
    ("spend", "conversions", 1): "cpa",
    ("leads", "clicks", 1): "click_to_lead_rate",
    ("conversions", "leads", 1): "lead_to_conversion_rate",
    ("revenue", "spend", 1): "roas",
}


@dataclass(frozen=True)
class ResultView:
    result: AnalysisResult
    query: exp.Select | None
    measures: tuple[Measure | None, ...]


def is_numeric(value: object) -> bool:
    if isinstance(value, Decimal):
        return value.is_finite()
    return type(value) is int or (type(value) is float and isfinite(value))


def format_value(value: object, measure: Measure | None = None) -> str:
    """Return Spanish display text for a result cell or KPI."""
    kind = measure.kind if measure else ""
    if value is None or (isinstance(value, (float, Decimal)) and not is_numeric(value)):
        return "N/D"
    if isinstance(value, date):
        if kind == "month":
            return value.strftime("%m/%Y")
        if kind == "quarter":
            return f"T{(value.month - 1) // 3 + 1} {value.year}"
        if kind == "year":
            return str(value.year)
        if isinstance(value, datetime) and value.time() != datetime.min.time():
            return f"{value:%d/%m/%Y} {value.timetz().isoformat()}"
        return value.strftime("%d/%m/%Y")
    if type(value) is bool:
        return "Sí" if value else "No"
    if not is_numeric(value):
        return str(value)
    if kind in {"money", "fraction", "percent", "ratio"}:
        # Round the displayed decimal only. Source values stay available for inspection.
        with localcontext(rounding=ROUND_HALF_UP):
            decimal = Decimal(str(value))
            if kind == "fraction":
                decimal *= 100
            number = format(decimal, ",.2f")
    else:
        number = format(value, ",")
    number = number.translate(str.maketrans(",.", ".,"))
    if kind == "ratio":
        return f"{number}x"
    return f"{number} {measure.unit}" if measure and measure.unit else number


def unwrap_parentheses(node: exp.Expr) -> exp.Expr:
    while isinstance(node, exp.Paren):
        node = node.this
    return node


def projection_value(node: exp.Expr) -> exp.Expr:
    if isinstance(node, exp.Alias):
        node = node.this
    return unwrap_parentheses(node)


def _column_name(node: exp.Expr) -> str:
    node = unwrap_parentheses(node)
    return node.name.lower() if isinstance(node, exp.Column) else ""


def _sum_column(node: exp.Expr) -> str:
    node = unwrap_parentheses(node)
    return _column_name(node.this) if isinstance(node, exp.Sum) else ""


def _scale(node: exp.Expr) -> tuple[int, exp.Expr]:
    node = unwrap_parentheses(node)
    if isinstance(node, exp.Mul):
        for token, operand in ((node.this, node.expression), (node.expression, node.this)):
            if isinstance(token, exp.Literal) and token.is_number:
                # Only the contract's percent and per-thousand scale factors are supported.
                factor = {"100": 100, "100.0": 100, "1000": 1000, "1000.0": 1000}.get(token.this)
                if factor is not None:
                    return factor, unwrap_parentheses(operand)
    return 1, node


def _measure(node: exp.Expr) -> Measure | None:
    node = projection_value(node)
    while isinstance(node, exp.Round):
        node = unwrap_parentheses(node.this)
    if isinstance(node, exp.Column):
        name = _column_name(node)
        return METRICS.get(name) or _DIMENSIONS.get(name)
    if isinstance(node, (exp.Sum, exp.Avg, exp.Min, exp.Max)):
        # DuckDB's MIN(column, n) and MAX(column, n) return lists, not scalar amounts.
        if node.args.get("count") is not None:
            return None
        name = _column_name(node.this)
        return METRICS.get(name) or (_DIMENSIONS["date"] if name == "date" else None)
    if isinstance(node, exp.Count):
        return Measure("Recuento", "number")
    if isinstance(node, exp.Cast) and node.to.this == exp.DataType.Type.DATE:
        node = unwrap_parentheses(node.this)
        if _column_name(node) == "date":
            return _DIMENSIONS["date"]
    if isinstance(node, exp.TimestampTrunc) and _column_name(node.this) == "date":
        return _PERIODS.get(node.text("unit").lower())

    scale, division = _scale(node)
    if not isinstance(division, exp.Div):
        return None
    inner_scale, numerator = _scale(division.this)
    denominator = unwrap_parentheses(division.expression)
    factor = scale * inner_scale
    scaled_denominator = isinstance(denominator, exp.Div)
    if scaled_denominator:
        divisor = unwrap_parentheses(denominator.expression)
        if (
            factor != 1 or not isinstance(divisor, exp.Literal)
            or not divisor.is_number or divisor.this not in {"1000", "1000.0"}
        ):
            return None
        denominator = unwrap_parentheses(denominator.this)
    if isinstance(denominator, exp.Nullif):
        zero = denominator.expression
        if not isinstance(zero, exp.Literal) or not zero.is_number or zero.this not in {"0", "0.0"}:
            return None
        denominator = denominator.this
    columns = (_sum_column(numerator), _sum_column(denominator))
    if scaled_denominator:
        return METRICS["cpm"] if columns == ("spend", "impressions") else None
    metric = METRICS.get(_RATIOS.get((*columns, factor), ""))
    if factor == 100:
        base = METRICS.get(_RATIOS.get((*columns, 1), ""))
        if base and base.kind == "fraction":
            return Measure(base.label, "percent", "%")
    return metric


def present_result(result: AnalysisResult) -> ResultView:
    """Identify metric definitions from simple projections, independently of aliases."""
    if result.sql and result.status in {"success", "empty"}:
        try:
            query = sqlglot.parse_one(result.sql, read="duckdb")
        except (SqlglotError, RecursionError):
            query = None
        if isinstance(query, exp.Select) and len(query.expressions) == len(result.columns):
            return ResultView(result, query, tuple(map(_measure, query.expressions)))
    return ResultView(result, None, (None,) * len(result.columns))


def partial_month_note(view: ResultView, dataset_start: date, dataset_end: date) -> str | None:
    """Describe only CSV boundaries that occur in the returned month column."""
    columns = [i for i, measure in enumerate(view.measures) if measure and measure.kind == "month"]
    if len(columns) != 1:
        return None
    months = {
        (month.year, month.month) for row in view.result.rows
        if isinstance((month := row[columns[0]]), date)
    }
    start, end = (dataset_start.year, dataset_start.month), (dataset_end.year, dataset_end.month)
    first = start in months and dataset_start.day != 1
    last = end in months and dataset_end.day != monthrange(*end)[1]
    if first and last and start == end:
        return (
            f"{dataset_start:%m/%Y} es un mes parcial. El CSV abarca del "
            f"{format_value(dataset_start)} al {format_value(dataset_end)}."
        )
    notes = []
    if first:
        notes.append(f"{dataset_start:%m/%Y} es un mes parcial. El CSV empieza el {format_value(dataset_start)}.")
    if last:
        notes.append(f"{dataset_end:%m/%Y} es un mes parcial. El CSV llega hasta el {format_value(dataset_end)}.")
    return " ".join(notes) or None


def source_table(frame: pd.DataFrame) -> pd.DataFrame:
    """Keep integral counts exact when the browser cannot safely represent them."""
    large = {key: frame[key].astype(str) for key in COUNT_COLUMNS if frame[key].max() >= 2**53}
    return frame.assign(**large) if large else frame


def _original_value(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _table_fields(columns: tuple[str, ...]) -> tuple[str, ...]:
    if len(set(columns)) != len(columns):
        return tuple(f"{name} ({index})" for index, name in enumerate(columns, 1))
    return columns


_AGGREGATE_LABELS = {
    exp.Sum: ("Total", "Inversión total", "Ingresos totales"),
    exp.Avg: ("Media", "Inversión media", "Ingresos medios"),
    exp.Min: ("Mínimo", "Inversión mínima", "Ingresos mínimos"),
    exp.Max: ("Máximo", "Inversión máxima", "Ingresos máximos"),
}


def result_label(view: ResultView, index: int) -> str | None:
    """Derive a shared table and chart label from a recognized projection."""
    measure = view.measures[index]
    if measure is None or view.query is None:
        return None
    expression = projection_value(view.query.expressions[index])
    while isinstance(expression, exp.Round):
        expression = unwrap_parentheses(expression.this)
    label = measure.label
    if aggregate := _AGGREGATE_LABELS.get(type(expression)):
        operation, spend, revenue = aggregate
        if measure == METRICS["spend"]:
            label = spend
        elif measure == METRICS["revenue"]:
            label = revenue
        else:
            label = f"{operation} de {label.lower()}"
    return f"{label} ({measure.unit})" if measure.unit else label


def result_column_labels(view: ResultView) -> dict[str, str]:
    """Label verified projections without renaming the original table columns."""
    if view.query is None:
        return {}
    fields = _table_fields(view.result.columns)
    labels = [result_label(view, index) or field for index, field in enumerate(fields)]

    counts = Counter(labels)
    return {field: label for field, label in zip(fields, labels)
            if label != field and label not in fields and counts[label] == 1}


def result_table(view: ResultView, *, original: bool = False):
    """Build a display table while retaining the exact SQL columns and rows in the result."""
    fields = _table_fields(view.result.columns)
    if original:
        return pd.DataFrame(
            [tuple(map(_original_value, row)) for row in view.result.rows], columns=fields, dtype=object,
        )

    table = pd.DataFrame(view.result.rows, columns=fields, dtype=object)
    formatters = {}
    for name, measure in zip(fields, view.measures):
        values = table[name]
        # Arrow and the browser cannot safely carry every DuckDB HUGEINT as a number.
        if any(type(value) is int and abs(value) >= 2**53 for value in values):
            table[name] = values.map(partial(format_value, measure=measure))
        else:
            formatters[name] = partial(format_value, measure=measure)

    # Streamlit applies a cell cap to Styler. Wide results can use a display-only copy.
    if table.size > pd.options.styler.render.max_elements:
        for name, formatter in formatters.items():
            table[name] = table[name].map(formatter)
        return table
    return table.style.format(formatters, na_rep="N/D")
