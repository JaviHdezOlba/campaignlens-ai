"""Descriptive comparisons, offline questions and session isolation."""

from datetime import date
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from campaignlens import guided, llm_client
from campaignlens.comparison import compare_groups
from campaignlens.data_loader import load_campaign_csv
from campaignlens.db import QueryExecutionError
from campaignlens.demo_queries import DEMO_QUERIES
from campaignlens.guided import QUESTIONS, run_guided
from campaignlens.presentation import METRICS
from campaignlens.report import difference
from campaignlens.sample_preview import sample_preview
from campaignlens.sql_validator import SQLValidationError

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "data/demo_campaigns.csv"


def test_common_dates_retain_all_rows_and_ratios_of_sums(minimal_frame):
    # A has two observations on Jan 1. Jan 2 and Jan 3 are exclusive to A and B.
    extra = minimal_frame.iloc[[1]].assign(date=pd.Timestamp("2026-01-01"))
    other = minimal_frame.assign(channel="Social", campaign="Video", clicks=0, spend=0.0)
    other.loc[1, "date"] = pd.Timestamp("2026-01-03")
    frame = pd.concat([minimal_frame, extra, other], ignore_index=True)
    before = frame.copy()
    result = compare_groups(frame, "channel", "Search", "Social")
    assert (result.common_days, result.only_a, result.only_b, result.calendar_days) == (1, 1, 1, 3)
    assert result.a and result.b and set(result.a) == set(result.b) == set(METRICS)
    assert result.a["spend"] == 250.0 and result.b["spend"] == 0
    assert result.a["ctr"] == pytest.approx(101 / 1100)
    assert result.b["ctr"] == 0 and result.b["roas"] is None
    swapped = compare_groups(frame, "campaign", "Video", "Brand")
    assert (result.a, result.b) == (swapped.b, swapped.a)
    pd.testing.assert_frame_equal(frame, before)


def test_disjoint_dates_are_not_zero_filled(minimal_frame):
    frame = minimal_frame.assign(channel=["A", "B"])
    result = compare_groups(frame, "channel", "A", "B")
    assert (result.common_days, result.only_a, result.only_b) == (0, 1, 1)
    assert result.a is None and result.b is None


def test_window_uses_calendar_days_ending_at_csv_max_including_other_groups(minimal_frame):
    pair = minimal_frame.assign(date=pd.to_datetime(["2024-02-28", "2024-02-29"]))
    extra = pair.iloc[[0]].assign(channel="C", date=pd.Timestamp("2024-03-06"))
    frame = pd.concat([pair, pair.assign(channel="B"), extra])
    result = compare_groups(frame, "channel", "Search", "B", 7)
    assert result.start == date(2024, 2, 29) and result.end == date(2024, 3, 6)
    assert result.calendar_days == 7 and result.common_days == 1
    assert result.a and result.b and result.a["spend"] == result.b["spend"] == 50
    assert compare_groups(frame, "channel", "Search", "B", 90).calendar_days == 8


@pytest.mark.parametrize(("dimension", "b", "days"), [
    ("channel", "Search", 7), ("spend", "B", 7), ("channel", "B", 0),
])
def test_comparison_rejects_invalid_selections(minimal_frame, dimension, b, days):
    with pytest.raises(ValueError):
        compare_groups(minimal_frame, dimension, "Search", b, days)


@pytest.mark.parametrize(("key", "a", "b", "expected"), [
    ("ctr", .01, .025, "+1,50 pp"), ("roas", 2, 1, "-1,00x"), ("clicks", 2**53, 2**53 + 1, "+1"),
    ("cpa", None, 12, "N/D"), ("spend", .005, .006, "0,00 €"), ("spend", 20, 0, "-20,00 €"),
])
def test_absolute_differences_respect_units(key, a, b, expected):
    assert difference(a, b, METRICS[key]) == expected


def test_preview_is_derived_from_the_bundled_data(minimal_frame):
    preview = sample_preview(minimal_frame.assign(channel=["A & B", "Video"]))
    assert "A &amp; B" in preview and "80,0%" in preview and "20,0%" in preview
    assert "2,32x" in preview
    assert not sample_preview(minimal_frame.assign(spend=0.0))


@pytest.mark.parametrize("question", list(QUESTIONS))
def test_guided_library_uses_guarded_sql_without_generation(minimal_frame, monkeypatch, question):
    service = Mock(side_effect=AssertionError("Must not call a model."))
    monkeypatch.setattr(llm_client, "OpenAI", service)
    execute = Mock(wraps=guided.execute_query)
    monkeypatch.setattr(guided, "execute_query", execute)
    answer = run_guided(minimal_frame, question)
    query_id = QUESTIONS[question]
    expected = {
        "cpl_por_campana": (("Brand", 250 / 21),),
        "mayor_inversion": (("Brand", 250),),
        "mejor_ctr": (("Search", 101 / 1100),),
        "mayor_roas": (("Search", 580 / 250),),
        "inversion_por_mes": ((date(2026, 1, 1), 250),),
    }
    assert answer.status == "success" and answer.rows == expected[query_id]
    assert answer.sql == DEMO_QUERIES[query_id].strip()
    execute.assert_called_once_with(minimal_frame, answer.sql)
    service.assert_not_called()


def test_unlisted_question_never_reaches_duckdb(minimal_frame, monkeypatch):
    execute = Mock()
    monkeypatch.setattr(guided, "execute_query", execute)
    assert run_guided(minimal_frame, "SELECT spend FROM campaigns").status == "error"
    execute.assert_not_called()


def test_guided_handles_undefined_rankings_and_controlled_errors(minimal_frame, monkeypatch):
    question = next(q for q, key in QUESTIONS.items() if key == "mayor_roas")
    assert run_guided(minimal_frame.assign(spend=0.0), question).status == "empty"
    for error, stage in [(SQLValidationError("detail"), "validation"), (QueryExecutionError("timeout"), "execution")]:
        monkeypatch.setattr(guided, "execute_query", Mock(side_effect=error))
        result = run_guided(minimal_frame, question)
        assert result.status == "error" and result.error_stage == stage and not result.rows
        assert "detail" not in result.message


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    constructor = Mock(side_effect=AssertionError("Local features must not reach OpenAI."))
    monkeypatch.setattr(llm_client, "OpenAI", constructor)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()
    app.button(key="start_demo").click().run()
    assert not app.exception
    yield app
    constructor.assert_not_called()


def _select(app, name):
    app.segmented_control(key="workspace_view").set_value(name).run()
    assert not app.exception and not app.error


def _html(app):
    return "".join(node.value for node in app.get("html") if "<style>" not in node.value)


def _kind(app):
    return next(widget for widget in app.segmented_control if widget.label == "Comparar por")


def _period(app):
    return next(widget for widget in app.selectbox if widget.label == "Periodo")


def test_comparison_group_switches_refresh_both_widgets_and_table(offline):
    _select(offline, "Comparar")
    assert "105 días en común" in _html(offline) and "313 días naturales" in _html(offline)
    assert 'A · Search' in _html(offline) and 'B · Social' in _html(offline)
    assert "115.252,41 €" in _html(offline) and "-69.504,77 €" in _html(offline)
    initial = [box.key for box in offline.selectbox[:2]]
    _kind(offline).set_value("Campañas").run()
    first, second = offline.selectbox[:2]
    assert first.key != initial[0] and second.key != initial[1]
    assert f"A · {first.value}" in _html(offline) and f"B · {second.value}" in _html(offline)
    assert first.value == "Brand - Search" and second.value == "Prospecting - Search"
    _period(offline).set_value("Últimos 7 días").run()
    assert "3 días en común" in _html(offline) and "7 días naturales" in _html(offline)
    _select(offline, "Resumen")
    _select(offline, "Comparar")
    assert "3 días en común" in _html(offline) and "B · Prospecting - Search" in _html(offline)
    offline.selectbox[1].set_value(offline.selectbox[0].value).run()
    assert not offline.exception and offline.info and 'class="comparison"' not in _html(offline)


def test_replacing_data_clears_comparison_and_escapes_group_names(offline, minimal_csv):
    _select(offline, "Comparar")
    _kind(offline).set_value("Campañas").run()
    _period(offline).set_value("Últimos 7 días").run()
    kind_key, period_key = _kind(offline).key, _period(offline).key
    widget = next(w for w in offline.get("file_uploader") if w.key == "campaign_csv")
    content = minimal_csv + b"2026-01-01,Creative,<em>Video</em>,900,15,12,10,2,45\n"
    widget.upload("pair.csv", content).run()
    assert not offline.exception and "1 día en común" in _html(offline)
    assert "&lt;em&gt;Video&lt;/em&gt;" in _html(offline) and "<em>Video" not in _html(offline)
    assert _kind(offline).key != kind_key and _period(offline).key != period_key
    assert _kind(offline).value == "Canales"
    assert _period(offline).value == "Todo el periodo"
    assert "A · Search" in _html(offline) and "B · Social" not in _html(offline)


def test_navigation_only_advertises_ai_when_available(offline, monkeypatch):
    assert offline.segmented_control(key="workspace_view").options == ["Resumen", "Comparar", "Calidad", "Consultas"]
    monkeypatch.setenv("OPENAI_API_KEY", "mock-unused-key")
    offline.run()
    assert offline.segmented_control(key="workspace_view").options[-1] == "Consultas con IA"
    _select(offline, "Consultas con IA")
    assert not offline.button(key="run_analysis").proto.disabled
    assert "run_guided" not in [item.key for item in offline.button]


def test_guided_result_bound_to_selection_and_source(offline, minimal_csv):
    _select(offline, "Consultas con IA")
    assert not offline.code and offline.button(key="run_analysis").proto.disabled
    labels = offline.selectbox(key="guided_question").options
    assert len(set(labels)) == len(QUESTIONS) and "Coste por lead · Campañas" in labels
    offline.button(key="run_guided").click().run()
    assert not offline.exception and len(offline.dataframe[0].value) == 8
    assert offline.code[0].value == DEMO_QUERIES["cpl_por_campana"].strip()
    assert "SQL predefinido" in [box.label for box in offline.expander]
    offline.toggle(key="guided_original").set_value(True).run()
    assert offline.dataframe[0].value.columns.tolist() == ["campaign", "cpl"]
    offline.selectbox(key="guided_question").set_value("¿Qué campaña tiene mayor inversión?").run()
    assert not offline.code and not offline.dataframe
    offline.button(key="run_guided").click().run()
    assert "59.450,79 €" in _html(offline)
    widget = next(w for w in offline.get("file_uploader") if w.key == "campaign_csv")
    widget.upload("single.csv", minimal_csv).run()
    assert not offline.exception and not offline.code and not offline.dataframe
    offline.button(key="run_guided").click().run()
    assert "250,00 €" in _html(offline)
    _select(offline, "Comparar")
    assert offline.info and "Se necesitan dos grupos" in offline.info[0].value
    assert 'class="comparison"' not in _html(offline)


def test_zero_conversions_do_not_become_a_free_acquisition(offline):
    _select(offline, "Comparar")
    _kind(offline).set_value("Campañas").run()
    offline.selectbox[1].set_value("Brand - Display").run()
    _period(offline).set_value("Últimos 7 días").run()
    report = _html(offline)
    assert not offline.exception and "B · Brand - Display" in report
    row = report.split('>Coste por conversión</th>', 1)[1].split('</tr>', 1)[0]
    assert row.count("N/D") == 2 and 'class="track"' not in row


def test_disjoint_upload_replaces_the_table_with_a_coverage_message(offline, minimal_csv):
    _select(offline, "Comparar")
    widget = next(w for w in offline.get("file_uploader") if w.key == "campaign_csv")
    content = minimal_csv + b"2026-01-03,Video,Social,300,18,50,5,1,25\n"
    widget.upload("disjoint.csv", content).run()
    assert not offline.exception and "0 días en común" in _html(offline)
    assert "Solo A · 2" in _html(offline) and "Solo B · 1" in _html(offline)
    assert "No hay fechas" in offline.info[0].value and 'class="comparison"' not in _html(offline)


def test_demo_observations_do_not_imply_continuous_daily_data():
    frame = load_campaign_csv(DEMO)
    for window, observed in [(7, 3), (30, 10), (90, 30)]:
        result = compare_groups(frame, "channel", "Search", "Social", window)
        assert result.calendar_days == window and result.common_days == observed
