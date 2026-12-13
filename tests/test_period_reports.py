"""End-to-end consistency of consecutive periods and downloadable executive briefs."""

from datetime import date
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest
from streamlit.delta_generator import DeltaGenerator
from streamlit.testing.v1 import AppTest

from campaignlens import llm_client
from campaignlens.comparison import compare_periods
from campaignlens.data_loader import load_campaign_csv
from campaignlens.metrics import calculate_kpis
from campaignlens.presentation import METRICS
from campaignlens.report import Report, render_report

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "data/demo_campaigns.csv"
CSS = (ROOT / ".streamlit/report.css").read_text(encoding="utf-8")


@pytest.mark.parametrize(("days", "earlier", "later", "aligned"), [(7, 2, 3, False), (30, 10, 10, True), (90, 30, 30, True)])
def test_demo_observed_days_and_coverage(days, earlier, later, aligned):
    data = load_campaign_csv(DEMO)
    before = data.copy()
    result = compare_periods(data, days)
    assert result and result.previous.days == result.current.days == days
    assert (result.current.start - result.previous.end).days == 1
    assert result.current.end == date(2026, 11, 9)
    assert (len(result.previous.observed), len(result.current.observed)) == (earlier, later)
    assert result.comparable is aligned
    assert result.previous.kpis and result.current.kpis
    if days == 30:
        assert result.previous.start == date(2026, 9, 11)
        assert result.current.start == date(2026, 10, 11)
        assert result.previous.kpis["spend"] == pytest.approx(16475.01)
        assert result.current.kpis["spend"] == pytest.approx(20155.96)
    pd.testing.assert_frame_equal(data, before)


def test_same_number_of_observations_can_be_misaligned(minimal_frame):
    data = minimal_frame.assign(date=pd.to_datetime(["2026-01-01", "2026-01-14"]))
    result = compare_periods(data, 7)
    assert result and result.previous.observed == {0} and result.current.observed == {6}
    assert not result.comparable


def test_leap_day_full_boundaries_and_disjoint_rows(minimal_frame):
    # Intervals run from 23 to 29 February and from 1 to 7 March.
    earlier = minimal_frame.assign(date=pd.to_datetime(["2024-02-23", "2024-02-29"]))
    extra = earlier.iloc[[1]]
    later = earlier.assign(date=pd.to_datetime(["2024-03-01", "2024-03-07"]), conversions=0)
    data = pd.concat([extra, later, earlier, earlier.iloc[[0]].assign(date=pd.Timestamp("2024-02-22"))])
    result = compare_periods(data, 7)
    assert result and result.comparable and result.previous.observed == result.current.observed == {0, 6}
    assert result.previous.end == date(2024, 2, 29)
    a, b = result.previous.kpis, result.current.kpis
    assert a and b and a["spend"] == 300 and b["spend"] == 250
    assert a["ctr"] == pytest.approx(102 / 1200) and b["cpa"] is None


@pytest.mark.parametrize("dimension", ["campaign", "channel"])
def test_period_anchor_precedes_filter_and_zero_is_observed(minimal_frame, dimension):
    data = minimal_frame.assign(date=pd.to_datetime(["2026-12-25", "2027-01-07"]), spend=0.0)
    data[dimension] = ["A", "B"]
    result = compare_periods(data, 7, dimension, "A")
    assert result and result.current.end == date(2027, 1, 7)
    assert result.previous.kpis and result.previous.kpis["spend"] == 0
    assert result.previous.kpis["roas"] is None
    assert result.current.kpis is None and not result.comparable
    result = compare_periods(data, 7, dimension, "B")
    assert result and result.previous.kpis is None and result.current.kpis and not result.comparable


@pytest.mark.parametrize("days", [7, 30, 90])
def test_one_missing_day_must_not_shorten_the_baseline(minimal_frame, days):
    first = pd.Timestamp("2026-01-01")
    data = minimal_frame.assign(date=[first, first + pd.Timedelta(days=days * 2 - 2)])
    assert compare_periods(data, days) is None


@pytest.mark.parametrize(("days", "dimension", "name"), [
    (0, None, None), (8, None, None), (7, "clicks", "A"), (7, "channel", None), (30, None, "A"),
])
def test_invalid_period_selection(minimal_frame, days, dimension, name):
    with pytest.raises(ValueError):
        compare_periods(minimal_frame, days, dimension, name)


def test_report_escapes_all_external_text_and_uses_local_styles(minimal_frame):
    values = calculate_kpis(minimal_frame)
    label = '<b>"Grupo" & más</b>'
    report = Report(label, label, label, values, label, values, label)
    document = render_report(report, "upload", has_warnings=False, styles=CSS).decode()
    assert label not in document and document.count("&lt;b&gt;&quot;Grupo&quot; &amp; más&lt;/b&gt;") == 7
    assert "<script" not in document and " src=" not in document and " href=" not in document
    assert "default-src 'none'" in document and "@media print" in document and "@page" in document
    assert "CSV cargado" in document and "Brand" not in document and "Search" not in document
    assert document.count('scope="row"') == len(METRICS) == 14
    assert document.count("<small>Suma</small>") == 6 and "Inversión × 1.000 / impresiones" in document
    assert "0,00 pp" in document and "0,00x" in document and "0,00 €/clic" in document


def test_brief_omits_undefined_costs_and_distinguishes_one_conversion(minimal_frame):
    no_bases = calculate_kpis(minimal_frame.assign(conversions=0, spend=0.0))
    single = calculate_kpis(minimal_frame.assign(conversions=[0, 1]))
    report = Report("Vista", "Fechas", "Cobertura", no_bases)
    assert 'class="reading"' not in render_report(report, "upload", has_warnings=False, styles=CSS).decode()
    for a, b, text in [(single, no_bases, "1 conversión menos"), (no_bases, single, "1 conversión más")]:
        comparison = Report("Prueba", "Fechas", "Cobertura", a, "Primero", b, "Segundo")
        html = render_report(comparison, "upload", has_warnings=False, styles=CSS).decode()
        assert text in html and "Falta una base válida" in html and "N/D" in html


@pytest.fixture
def workspace(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    provider = Mock(side_effect=AssertionError("Reports must run without a provider."))
    monkeypatch.setattr(llm_client, "OpenAI", provider)
    downloads = []
    original = DeltaGenerator.download_button

    def capture(self, label, *args, **kwargs):
        downloads.append(kwargs)
        return original(self, label, *args, **kwargs)

    monkeypatch.setattr(DeltaGenerator, "download_button", capture)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()
    app.button(key="start_demo").click().run()

    def document():
        button, = app.get("download_button")
        doc = downloads[-1]
        assert doc["key"] == button.key == "download_" + sha256(doc["data"]).hexdigest()[:16]
        assert doc["mime"] == "text/html" and doc["on_click"] == "ignore"
        assert doc["file_name"].startswith("campaignlens-") and doc["file_name"].endswith(".html")
        if "Comparación de periodos" in doc["data"].decode():
            days = next(w.value for w in app.selectbox if w.label == "Duración de cada periodo")
            assert f"periodos-{days}d-" in doc["file_name"]
        return doc["data"].decode()

    yield app, document
    assert not app.exception
    provider.assert_not_called()


def _mode(app, value):
    next(widget for widget in app.segmented_control if widget.label == "Comparar por").set_value(value).run()
    assert not app.exception


def _html(app):
    return "".join(node.value for node in app.get("html") if "<style>" not in node.value)


def _select(app, label, value):
    next(widget for widget in app.selectbox if widget.label == label).set_value(value).run()
    assert not app.exception


def _section(app, label):
    app.segmented_control(key="workspace_view").set_value(label).run()
    assert not app.exception


def test_download_tracks_visible_scope_and_restores_after_navigation(workspace):
    app, document = workspace
    dashboard = document()
    assert "194.493,48 €" in dashboard and "105 de 313" in dashboard
    assert "3,23 € de ingresos por cada euro invertido" in dashboard
    assert "Datos sintéticos · Demostración" in dashboard and "B − A" not in dashboard.split("</style>")[1]
    _section(app, "Comparar")
    assert "105 días en común" in document() and "A · Search" in document() and "B · Social" in document()
    _mode(app, "Periodos")
    report = document()
    for text in ("11/09/2026 – 10/10/2026", "11/10/2026 – 09/11/2026", "+3.680,95 €", "+0,24x", "+94"):
        assert text in report and text in _html(app)
    assert _html(app).count('class="recorded"') == 20
    assert "94 conversiones más" in report and "41,39 € en A y de 40,97 € en B" in report
    _select(app, "Analizar", "Canal")
    _select(app, "Canal", "Social")
    selection = document()
    assert "Canal · Social" in selection and selection != report and "Todo el CSV" not in selection
    _section(app, "Calidad")
    assert not app.get("download_button")
    _section(app, "Comparar")
    assert document() == selection
    _select(app, "Analizar", "Campaña")
    assert "Campaña · Brand - Display" in document() and "Canal · Social" not in document()
    _section(app, "Resumen")
    assert document() == dashboard


def test_seven_days_with_partial_mismatched_positions_suppress_every_delta(workspace):
    app, document = workspace
    _section(app, "Comparar")
    _mode(app, "Periodos")
    _select(app, "Duración de cada periodo", 7)
    assert "posiciones distintas" in app.info[0].value
    assert 'class="track"' not in _html(app) and _html(app).count("—</td>") == 14
    assert document().count("<td>—</td>") == 14 and "sin calcular diferencias" in document()
    assert 'class="reading"' not in document()
    assert "3.511,52 €" in document() and "6.791,21 €" in document()
    _select(app, "Duración de cada periodo", 90)
    assert not app.info and 'class="track"' in _html(app) and "<td>—</td>" not in document()


def test_replacement_drops_old_export_and_short_example_does_not_invent_history(workspace):
    app, document = workspace
    _section(app, "Comparar")
    _mode(app, "Periodos")
    _select(app, "Analizar", "Canal")
    _select(app, "Canal", "Social")
    _select(app, "Duración de cada periodo", 90)
    previous = [widget.key for widget in app.selectbox]
    app.button(key="use_review").click().run()
    assert not app.get("download_button") and "0 días en común" in _html(app)
    _mode(app, "Periodos")
    assert "requieren 60" in app.info[0].value and not app.get("download_button")
    assert all(w.key not in previous for w in app.selectbox)
    _section(app, "Resumen")
    assert "290,70 €" in document() and "Ejemplo con avisos" in document() and "avisos de medición" in document()
    assert "Social" not in document() and "Descubrimiento" not in document()
    _section(app, "Consultas con IA")
    assert not app.get("download_button")


def test_single_record_has_correct_units_and_realistic_history_guidance(workspace, minimal_csv):
    app, document = workspace
    upload = next(w for w in app.get("file_uploader") if w.key == "campaign_csv")
    upload.upload("day.csv", b"\n".join(minimal_csv.splitlines()[:2])).run()
    assert "1 de 1 día con registros. 1 fila · 1 campaña · 1 canal." in document()
    assert "1 fecha con datos" in _html(app)
    _section(app, "Comparar")
    _mode(app, "Periodos")
    assert "1 día natural." in app.info[0].value and "al menos 14 días" in app.info[0].value
    assert not app.get("download_button")


def test_csv_filename_stays_private_and_empty_group_disables_download(workspace, minimal_csv):
    app, document = workspace
    payload = minimal_csv.replace(b"2026-01-02,Brand", b"2026-01-14,Later")
    upload = next(w for w in app.get("file_uploader") if w.key == "campaign_csv")
    upload.upload("private-customer.csv", payload).run()
    assert "private-customer" not in document() and "CSV cargado" in document()
    _section(app, "Comparar")
    assert not app.get("download_button")
    _mode(app, "Periodos")
    _select(app, "Duración de cada periodo", 7)
    assert "250,00 €" not in document()
    _select(app, "Analizar", "Campaña")
    assert "Faltan registros" in app.info[0].value and "Sin datos" in _html(app)
    assert not app.get("download_button") and 'class="comparison"' not in _html(app)
