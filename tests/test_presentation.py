from datetime import date, datetime
from decimal import Decimal

import pandas as pd
import pytest

from campaignlens.analysis import AnalysisResult
from campaignlens.charts import result_chart
from campaignlens.db import execute_query
from campaignlens.demo_queries import DEMO_QUERIES
from campaignlens.explanations import describe_result, explain_result
from campaignlens.llm_client import CPM_SQL
from campaignlens.presentation import METRICS, format_value, present_result, result_column_labels, result_table


@pytest.mark.parametrize(
    ("value", "key", "expected"),
    [
        (59_450.79, "spend", "59.450,79 €"),
        (0.0571385, "ctr", "5,71 %"),
        (4.0105, "roas", "4,01x"),
        (Decimal("12.304"), "cpl", "12,30 €/lead"),
        (Decimal("0.001234567890123456789"), None, "0,001234567890123456789"),
        (123_456, "clicks", "123.456"),
        (0, "ctr", "0,00 %"),
        (None, "roas", "N/D"),
        (float("nan"), "spend", "N/D"),
        (float("inf"), None, "N/D"),
        (date(2026, 1, 5), None, "05/01/2026"),
        (datetime(2026, 1, 5, 14, 30, 2), None, "05/01/2026 14:30:02"),
    ],
)
def test_format_values(value, key, expected):
    assert format_value(value, METRICS.get(key)) == expected


def _view(frame, sql):
    result = execute_query(frame, sql)
    return present_result(AnalysisResult("success", sql, result.columns, result.rows))


def test_sql_expression_controls_units_and_alias_is_preserved(minimal_frame):
    view = _view(minimal_frame, "SELECT SUM(spend) AS facturacion, 0.125 AS ctr FROM campaigns")
    assert view.result.columns == ("facturacion", "ctr")
    assert view.measures == (METRICS["spend"], None)
    assert view.result.rows == ((250.0, Decimal("0.125")),)
    table = result_table(view)
    html = table.to_html()
    assert "250,00 €" in html and "0,125" in html
    assert "facturacion" in html and "ctr" in html and "12,50 %" not in html
    assert result_table(view, original=True).iloc[0].tolist() == ["250.0", "0.125"]


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("SUM(clicks) / NULLIF(SUM(impressions), 0)", "9,18 %"),
        ("ROUND(100.0 * SUM(clicks) / NULLIF(SUM(impressions), 0), 2)", "9,18 %"),
        ("1000 * SUM(spend) / NULLIF(SUM(impressions), 0)", "227,27 €/mil impresiones"),
        (CPM_SQL, "227,27 €/mil impresiones"),
        ("AVG(clicks)", "50,5"),
        ("SUM(spend) / NULLIF(SUM(revenue), 1)", "0,43103448275862066"),
    ],
)
def test_recognized_formulas_and_generic_values(minimal_frame, expression, expected):
    view = _view(minimal_frame, f"SELECT {expression} AS calculated FROM campaigns")
    assert format_value(view.result.rows[0][0], view.measures[0]) == expected


@pytest.mark.parametrize("expression", [
    CPM_SQL.replace("1000.0", "100.0"),
    CPM_SQL.replace("SUM(spend)", "SUM(clicks)"),
    f"100 * ({CPM_SQL})",
])
def test_cpm_units_are_used_only_for_the_recognized_formula(minimal_frame, expression):
    view = _view(minimal_frame, f"SELECT {expression} AS cpm FROM campaigns")
    assert view.measures == (None,)


def test_raw_inspection_keeps_large_integers_and_iso_dates(minimal_frame):
    view = _view(
        minimal_frame,
        "SELECT 9007199254740993 AS n, date, NULL AS sin_valor FROM campaigns ORDER BY date LIMIT 1",
    )
    assert "9.007.199.254.740.993" in result_table(view).to_html()
    assert "N/D" in result_table(view).to_html()
    assert result_table(view, original=True).iloc[0].tolist() == [
        "9007199254740993", "2026-01-01T00:00:00", None,
    ]
    assert view.result.rows[0][0] == 9007199254740993


def test_large_integers_remain_exact_in_the_plain_table_fallback(minimal_frame):
    view = _view(minimal_frame, "SELECT 9007199254740993 AS n, SUM(spend) AS cost FROM campaigns")
    with pd.option_context("styler.render.max_elements", 1):
        table = result_table(view)
    assert table.iloc[0].tolist() == ["9.007.199.254.740.993", "250,00 €"]
    assert result_table(view, original=True).iloc[0].tolist() == ["9007199254740993", "250.0"]
    assert view.result.rows == ((9007199254740993, 250.0),)


def test_duplicate_aliases_remain_distinguishable(minimal_frame):
    view = _view(minimal_frame, "SELECT SUM(spend) AS total, SUM(clicks) AS total FROM campaigns")
    assert list(result_table(view, original=True).columns) == ["total (1)", "total (2)"]
    assert view.result.columns == ("total", "total")


def test_semantic_headings_do_not_relabel_unknown_and_colliding_columns(minimal_frame):
    view = _view(minimal_frame, "SELECT SUM(spend) AS cost, SUM(clicks) + 1 AS spend, AVG(revenue) AS avg FROM campaigns")
    assert result_column_labels(view) == {"cost": "Inversión total (€)", "avg": "Ingresos medios (€)"}
    assert list(result_table(view, original=True).columns) == ["cost", "spend", "avg"]
    collision = _view(minimal_frame, "SELECT SUM(spend) AS first, SUM(spend) AS second FROM campaigns")
    assert result_column_labels(collision) == {}


@pytest.mark.parametrize(
    ("expression", "label", "value"),
    [
        ("SUM(spend)", "Inversión total (€)", 250),
        ("AVG(spend)", "Inversión media (€)", 125),
        ("MIN(spend)", "Inversión mínima (€)", 50),
        ("MAX(spend)", "Inversión máxima (€)", 200),
        ("SUM(revenue)", "Ingresos totales (€)", 580),
        ("ROUND(AVG(revenue), 2)", "Ingresos medios (€)", 290),
        ("MIN(revenue)", "Ingresos mínimos (€)", 80),
        ("MAX(revenue)", "Ingresos máximos (€)", 500),
        ("COUNT(spend)", "Recuento", 2),
        ("AVG(clicks)", "Media de clics", 50.5),
    ],
)
def test_aggregate_headings_follow_the_expression_not_the_alias(minimal_frame, expression, label, value):
    view = _view(minimal_frame, f"SELECT {expression} AS ctr FROM campaigns")
    assert result_column_labels(view) == {"ctr": label}
    assert view.result.rows == ((value,),)
    assert list(result_table(view, original=True).columns) == ["ctr"]
    if not expression.startswith("SUM"):
        assert not describe_result(view).title


@pytest.mark.parametrize("expression", ["AVG(spend + revenue)", "MIN(spend, 2)", "MAX(revenue, 2)"])
def test_unrecognized_aggregate_operand_gets_no_inferred_label_or_unit(minimal_frame, expression):
    view = _view(minimal_frame, f"SELECT {expression} AS inversion_media FROM campaigns")
    assert result_column_labels(view) == {}
    assert view.measures == (None,)
    assert "€" not in result_table(view).to_html()


def test_ranking_explanation_uses_result_and_ranking_expression(minimal_frame):
    spend = _view(minimal_frame, DEMO_QUERIES["mayor_inversion"])
    ctr = _view(minimal_frame, DEMO_QUERIES["mejor_ctr"])
    assert explain_result(spend) == (
        "La campaña Brand registra la mayor inversión del conjunto consultado, con 250,00 €."
    )
    assert explain_result(ctr) == (
        "Search presenta el CTR agregado más elevado entre los canales de la consulta (9,18 %)."
    )
    assert describe_result(spend).subject == "Brand"
    assert describe_result(ctr).value == "9,18 %"
    assert result_chart(spend) is None


def test_explanation_for_a_filtered_scalar_total(minimal_frame):
    view = _view(minimal_frame, "SELECT SUM(spend) AS total FROM campaigns WHERE date < DATE '2026-01-02'")
    assert explain_result(view) == "Inversión total del conjunto consultado: 200,00 €."
    assert describe_result(view).value == "200,00 €"
    assert not describe_result(view).subject
    assert result_chart(view) is None


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT campaign, SUM(spend) AS total FROM campaigns GROUP BY campaign",
        "SELECT campaign, SUM(spend) AS total FROM campaigns GROUP BY campaign ORDER BY campaign DESC LIMIT 1",
        "SELECT campaign, SUM(spend) AS total FROM campaigns GROUP BY campaign ORDER BY total ASC LIMIT 1",
        "SELECT campaign, MAX(spend) AS total FROM campaigns GROUP BY campaign ORDER BY total DESC LIMIT 1",
        "SELECT channel, ROUND(SUM(clicks) / SUM(impressions), 2) AS ctr FROM campaigns "
        "GROUP BY channel ORDER BY ctr DESC LIMIT 1",
    ],
)
def test_nonranking_explanation_is_neutral(minimal_frame, sql):
    view = _view(minimal_frame, sql)
    assert explain_result(view) == (
        "La consulta ha devuelto los resultados que se muestran en la tabla."
    )
    assert not describe_result(view).title


@pytest.mark.parametrize(
    ("status", "text"),
    [("empty", "no devolvió filas"), ("out_of_scope", "fuera del alcance"), ("error", "Error de prueba")],
)
def test_messages_for_unsuccessful_results(status, text):
    message = text if status == "error" else ""
    view = present_result(AnalysisResult(status, message=message))
    assert text in explain_result(view)
    assert result_chart(view) is None


def test_categorical_chart_uses_raw_values_and_deterministic_order(minimal_frame):
    data = pd.concat([minimal_frame, minimal_frame.assign(channel="Display", spend=200.0)])
    view = _view(data, "SELECT channel, SUM(spend) AS total FROM campaigns GROUP BY channel ORDER BY channel DESC")
    figure = result_chart(view)
    assert figure.data[0].type == "bar"
    assert list(figure.data[0].y) == ["Search", "Display"]
    assert list(figure.data[0].x) == [250.0, 400.0]
    assert list(figure.data[0].customdata[0]) == ["Search", "250,00 €"]
    assert figure.layout.xaxis.title.text == "Inversión total (€)"
    assert view.result.rows == (("Search", 250.0), ("Display", 400.0))


def test_temporal_chart_uses_ascending_dates_and_correct_units(minimal_frame):
    data = pd.concat([minimal_frame, minimal_frame.assign(date=pd.Timestamp("2026-02-01"))])
    view = _view(data, DEMO_QUERIES["inversion_por_mes"].replace("ORDER BY month", "ORDER BY month DESC"))
    figure = result_chart(view)
    assert figure.data[0].type == "scatter" and figure.data[0].connectgaps is False
    assert list(figure.data[0].x) == [date(2026, 1, 1), date(2026, 2, 1)]
    assert list(figure.data[0].y) == [250.0, 250.0]
    assert view.measures[0].label == "Mes"
    assert format_value(view.result.rows[0][0], view.measures[0]) == "02/2026"
    assert view.result.rows[0][0] == date(2026, 2, 1)
    assert "orden cronológico" in figure.layout.xaxis.title.text


@pytest.mark.parametrize(
    ("columns", "rows"),
    [
        (("spend", "clicks"), ((12, 3), (18, 5))),
        (("campaign", "spend", "clicks"), (("A", 12, 3), ("B", 18, 5))),
        (("campaign", "spend"), (("A", 12), ("A", 18))),
        (("campaign", "spend"), (("A", None), ("B", None))),
        (("campaign", "spend"), (("A", 3), ("B", None))),
        (("campaign", "spend"), (("A", 2**53 + 1), ("B", 2**53))),
        (("campaign", "spend"), tuple((str(i), i) for i in range(31))),
    ],
)
def test_ambiguous_or_unreadable_chart_is_omitted(columns, rows):
    assert result_chart(present_result(AnalysisResult("success", columns=columns, rows=rows))) is None
