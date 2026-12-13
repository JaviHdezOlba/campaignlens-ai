"""Data quality diagnostics stay descriptive, bounded and bound to the active selection."""

from datetime import date
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from campaignlens import llm_client
from campaignlens.data_loader import get_data_quality_warnings, load_campaign_csv
from campaignlens.metrics import calculate_kpis
from campaignlens.quality import inspect_quality
from campaignlens.quality_view import _calendar

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "data/demo_campaigns.csv"
EXAMPLE = ROOT / "docs/examples/quality-review.csv"


def test_full_demo_has_intermittent_observations_and_no_flagged_rows():
    report = inspect_quality(load_campaign_csv(DEMO))
    assert (report.start, report.end) == (date(2026, 1, 1), date(2026, 11, 9))
    assert (report.rows, len(report.daily_rows), report.calendar_days) == (840, 105, 313)
    assert (report.only_elsewhere, report.without_records) == (0, 208)
    assert report.measurement_rows == report.repeats == 0
    assert report.findings.empty and not report.undefined
    html, detail = _calendar(report, 2026)
    assert html.count('class="observed"') == 105 and html.count('class="absent"') == 208
    assert len(detail) == 313 and detail["Filas de la selección"].sum() == 840


def test_overlapping_alerts_are_counted_once_per_record_and_never_deleted():
    data = load_campaign_csv(EXAMPLE)
    before = data.copy(deep=True)
    totals = calculate_kpis(data)
    report = inspect_quality(data)
    assert report.rows == 8 and len(report.daily_rows) == 6 and report.calendar_days == 7
    assert report.repeats == 1 and report.measurement_rows == 2
    assert report.findings["record"].tolist() == [3, 4]
    assert report.findings["over_clicks"].all() and report.findings["over_conversions"].all()
    assert pd.isna(report.findings.iloc[0]["matches"])
    assert report.findings.iloc[1]["matches"] == 3
    assert len(get_data_quality_warnings(data)) == 2
    assert calculate_kpis(data) == totals and totals["spend"] == pytest.approx(290.70)
    pd.testing.assert_frame_equal(data, before)


def test_group_dates_partition_the_file_and_distinguish_zero_from_absence():
    data = load_campaign_csv(EXAMPLE)
    report = inspect_quality(data, "channel", "Search")
    assert report.daily_rows == {date(2026, 3, 1): 2, date(2026, 3, 4): 1, date(2026, 3, 6): 1}
    assert (report.only_elsewhere, report.without_records) == (3, 1)
    assert report.rows == 4 and report.findings.empty
    html, detail = _calendar(report, 2026)
    assert html.count('class="elsewhere"') == 3 and 'class="qc-days"' in html
    assert detail["Presencia"].tolist()[1:4] == [
        "Solo en otros grupos", "Sin registros en el CSV", "En la selección",
    ]
    assert len(report.daily_rows) + report.only_elsewhere + report.without_records == report.calendar_days


def test_repeats_are_based_on_all_normalized_fields_and_first_original_record(minimal_csv):
    payload = minimal_csv.replace(b"revenue\n", b"revenue,source\n").replace(
        b"500.0\n", b"500.0,one\n"
    ).replace(b"80.0\n", b"80.0,one\n")
    payload += (
        b"2026-01-03,Other,Social,300,12,100,2,1,150,two\n"
        b"2026-01-01, Brand ,Search,1000,100,200,20,5,500,two\n"
        b"2026-01-01,Brand,Search,1000,100,200.0,20,5,500.0,three\n"
        b"2026-01-01,Brand,Search,1000,100,200.0,20,5,500.01,three\n"
    )
    frame = load_campaign_csv(payload)
    frame.index = [1] * len(frame)
    report = inspect_quality(frame, "campaign", "Brand")
    assert report.repeats == 2 and report.measurement_rows == 0
    assert report.findings[["record", "matches"]].values.tolist() == [[4, 1], [5, 1]]
    assert report.rows == 5 and report.only_elsewhere == 1


def test_large_counts_preserve_integer_identity(minimal_frame):
    row = minimal_frame.iloc[[0]].assign(impressions=2**53)
    data = pd.concat([row, row.assign(impressions=2**53 + 1), row])
    report = inspect_quality(data)
    assert report.repeats == 1 and report.findings["record"].tolist() == [3]
    assert report.calendar_days == 1 and report.daily_rows[date(2026, 1, 1)] == 3


def test_no_rows_in_a_recent_window_have_no_aggregate_or_false_alerts(minimal_frame):
    extra = minimal_frame.iloc[[0]].assign(date=pd.Timestamp("2026-01-30"), channel="Social")
    data = pd.concat([minimal_frame, extra])
    report = inspect_quality(data, "channel", "Search", 7)
    assert (report.start, report.end) == (date(2026, 1, 24), date(2026, 1, 30))
    assert report.rows == len(report.daily_rows) == 0
    assert report.only_elsewhere == 1 and report.without_records == 6
    assert not report.undefined and not report.zero_bases and report.findings.empty


@pytest.mark.parametrize(("dimension", "name", "days"), [
    ("date", "Search", 7), ("channel", None, 7), (None, "Brand", 7), (None, None, 14),
])
def test_invalid_filter_contract(minimal_frame, dimension, name, days):
    with pytest.raises(ValueError):
        inspect_quality(minimal_frame, dimension, name, days)


def test_undefined_ratios_use_aggregate_totals_and_keep_real_zeroes(minimal_frame):
    frame = minimal_frame.assign(clicks=0, spend=0, leads=0, conversions=0, revenue=0)
    report = inspect_quality(frame)
    assert set(report.undefined) == {"cpc", "cpl", "cpa", "click_to_lead_rate", "lead_to_conversion_rate", "roas"}
    assert report.zero_bases == ("clicks", "spend", "leads", "conversions")
    assert report.daily_rows and not report.findings.size
    assert not inspect_quality(pd.concat([frame, minimal_frame])).undefined
    extreme = inspect_quality(minimal_frame.assign(spend=1e-300, revenue=1e100))
    assert extreme.undefined == ("roas",) and not extreme.zero_bases


def test_calendar_handles_leap_year_and_bounds_a_sparse_multiyear_interval(minimal_frame):
    data = minimal_frame.assign(date=pd.to_datetime(["1800-01-01", "2200-01-01"]))
    report = inspect_quality(data)
    assert report.calendar_days > 140000
    for year, length in [(2024, 366), (2025, 365), (2200, 1)]:
        html, detail = _calendar(report, year)
        assert len(detail) == length and ("29/02/2024" in html) == (year == 2024)
        assert len(html) < 80000


@pytest.fixture
def app(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    provider = Mock(side_effect=AssertionError("Diagnostics should never contact OpenAI."))
    monkeypatch.setattr(llm_client, "OpenAI", provider)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()
    app.segmented_control(key="workspace_view").set_value("Calidad").run()
    assert app.button(key="start_demo").label == "Revisar la demo"
    app.button(key="start_demo").click().run()
    assert not app.exception
    yield app
    assert not app.exception
    provider.assert_not_called()


def _html(app):
    return "".join(node.value for node in app.get("html") if "<style>" not in node.value)


def _control(widgets, label):
    return next(widget for widget in widgets if widget.label == label)


def _upload(app, payload):
    widget = next(w for w in app.get("file_uploader") if w.key == "campaign_csv")
    widget.upload("review.csv", payload).run()
    assert not app.exception


def test_quality_filters_survive_navigation_and_reset_on_example_change(app):
    assert "105</strong> de 313 días" in _html(app) and len(app.dataframe) == 1
    _control(app.segmented_control, "Revisar").set_value("Campaña").run()
    _control(app.selectbox, "Campaña").set_value("Brand - Display").run()
    _control(app.selectbox, "Periodo").set_value("Últimos 7 días").run()
    assert "3</strong> de 7 días" in _html(app) and "cero en conversiones" in app.info[0].value
    app.segmented_control(key="workspace_view").set_value("Resumen").run()
    assert "194.493,48 €" in _html(app)
    app.segmented_control(key="workspace_view").set_value("Comparar").run()
    assert "105 días en común" in _html(app)
    app.segmented_control(key="workspace_view").set_value("Calidad").run()
    assert "3</strong> de 7 días" in _html(app)
    scope_key = _control(app.segmented_control, "Revisar").key
    window_key = _control(app.selectbox, "Periodo").key
    app.button(key="use_review").click().run()
    assert _control(app.segmented_control, "Revisar").key != scope_key
    assert _control(app.selectbox, "Periodo").key != window_key
    assert _control(app.segmented_control, "Revisar").value == "Todo el CSV"
    assert _control(app.selectbox, "Periodo").value == "Todo el periodo"
    assert "Ejemplo con avisos" in _html(app) and len(app.dataframe) == 2
    assert app.dataframe[1].value["Registro"].tolist() == [3, 4]
    assert app.dataframe[1].value["Clics > impresiones"].tolist() == ["24 > 20", "24 > 20"]
    assert app.dataframe[1].value["Conversiones > leads"].tolist() == ["4 > 3", "4 > 3"]
    assert not app.warning
    app.button(key="use_demo").click().run()
    assert len(app.dataframe) == 1 and "Ejemplo con avisos" not in _html(app)


def test_uploaded_groups_escaped_and_restored_after_example(app, minimal_csv):
    _upload(app, minimal_csv.replace(b"Brand", b"<b>A&B</b>"))
    _control(app.segmented_control, "Revisar").set_value("Campaña").run()
    assert "&lt;b&gt;A&amp;B&lt;/b&gt;" in _html(app) and "<b>A&B" not in _html(app)
    app.button(key="use_review").click().run()
    assert "Ejemplo con avisos" in _html(app)
    app.button(key="use_upload").click().run()
    assert "review.csv" in _html(app) and "Ejemplo con avisos" not in _html(app)
    assert "2</strong> de 2 días" in _html(app)


def test_multiyear_detail_never_changes_totals_and_empty_window_is_explained(app, minimal_csv):
    _upload(app, minimal_csv + b"2027-01-01,Other,Social,100,10,20,4,0,0\n")
    assert len(app.dataframe[0].value) == 1
    _control(app.selectbox, "Año del calendario").set_value(2026).run()
    assert len(app.dataframe[0].value) == 365 and "3</strong> de 366 días" in _html(app)
    _control(app.segmented_control, "Revisar").set_value("Canal").run()
    _control(app.selectbox, "Canal").set_value("Search").run()
    _control(app.selectbox, "Periodo").set_value("Últimos 7 días").run()
    assert "no tiene registros" in app.info[0].value and 'class="qc-checks"' not in _html(app)
    assert "0</strong> de 7 días" in _html(app)


def test_example_switch_clears_previous_guided_sql_and_keeps_real_rows(app):
    app.segmented_control(key="workspace_view").set_value("Consultas con IA").run()
    app.button(key="run_guided").click().run()
    assert len(app.dataframe[0].value) == 8 and app.code
    app.button(key="use_review").click().run()
    assert not app.dataframe and not app.code
    app.button(key="run_guided").click().run()
    assert len(app.dataframe[0].value) == 2 and len(app.warning) == 2
    app.segmented_control(key="workspace_view").set_value("Resumen").run()
    assert "290,70 €" in _html(app) and len(app.dataframe[0].value) == 8


def test_many_alerts_are_paginated_and_retain_source_numbers(app, minimal_csv):
    header = minimal_csv.splitlines()[0] + b"\n"
    row = b"2026-02-01,Creative,Video,1,2,12,10,2,45\n"
    _upload(app, header + row * 405)
    assert len(app.dataframe[1].value) == 200 and "405 registros en 3 páginas" in _html(app)
    assert app.dataframe[1].value["Conversiones > leads"].iloc[0] == "—"
    page_key = app.number_input[0].key
    app.number_input[0].set_value(3).run()
    records = app.dataframe[1].value
    assert records["Registro"].tolist() == [401, 402, 403, 404, 405]
    assert records["Coincide con"].tolist() == [1] * 5
    _control(app.segmented_control, "Revisar").set_value("Campaña").run()
    assert app.number_input[0].key != page_key
    assert app.number_input[0].value == 1
    assert app.dataframe[1].value["Registro"].iloc[0] == 1
    app.button(key="use_demo").click().run()
    assert not app.number_input and len(app.dataframe) == 1
