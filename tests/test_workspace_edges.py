"""Regression checks for transitions and uncommon but valid campaign data."""

from datetime import date
from json import loads
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest
from streamlit.delta_generator import DeltaGenerator
from streamlit.testing.v1 import AppTest

from campaignlens import llm_client
from campaignlens.charts import result_chart, spend_over_time
from campaignlens.comparison import compare_periods
from campaignlens.data_loader import DatasetValidationError, load_campaign_csv
from campaignlens.guided import QUESTIONS, run_guided
from campaignlens.metrics import calculate_kpis
from campaignlens.presentation import METRICS, format_value, present_result
from campaignlens.report import Report, difference, render_report

APP = Path(__file__).resolve().parents[1] / "app.py"


@pytest.fixture
def app(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    provider = Mock(side_effect=AssertionError("Unexpected provider call."))
    monkeypatch.setattr(llm_client, "OpenAI", provider)
    session = AppTest.from_file(str(APP), default_timeout=15).run()
    yield session
    assert not session.exception
    provider.assert_not_called()


def _upload(app, payload):
    app.get("file_uploader")[0].upload("sintetico.csv", payload).run()
    assert not app.exception


def _html(app):
    return "".join(node.value for node in app.get("html") if "<style>" not in node.value)


@pytest.mark.parametrize("button", ["use_demo", "use_review"])
def test_removing_active_upload_never_changes_to_a_sample(app, minimal_csv, button):
    app.button(key=button).click().run()
    _upload(app, minimal_csv)
    assert "CSV validado" in _html(app) and app.get("download_button")
    app.get("file_uploader")[0].clear().run()
    assert "dataset_id" not in app.session_state
    assert app.button(key="start_demo") and not app.get("download_button") and not app.dataframe
    app.run()
    assert not app.get("download_button")


def test_removing_an_inactive_file_keeps_selected_sample(app, minimal_csv):
    _upload(app, minimal_csv)
    app.button(key="use_review").click().run()
    app.get("file_uploader")[0].clear().run()
    assert "Ejemplo con avisos" in _html(app) and len(app.dataframe[0].value) == 8


def test_replacing_upload_discards_typed_questions_even_away_from_composer(app, minimal_csv, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "mock-unused-key")
    _upload(app, minimal_csv)
    section = "Consultas con IA"
    app.segmented_control(key="workspace_view").set_value(section).run()
    app.get("pills")[0].set_value(llm_client.EXAMPLE_QUESTIONS[0]).run()
    app.text_area(key="analysis_question").set_value("Campaña del fichero anterior").run()
    app.segmented_control(key="workspace_view").set_value("Resumen").run()
    _upload(app, minimal_csv.replace(b"Brand", b"Retargeting"))
    app.segmented_control(key="workspace_view").set_value(section).run()
    assert not app.text_area(key="analysis_question").value
    assert app.get("pills")[0].value is None and not app.code


@pytest.mark.parametrize(("field", "original"), [("spend", b"200.0"), ("revenue", b"500.0")])
def test_nonzero_amounts_cannot_silently_disappear(minimal_csv, field, original):
    with pytest.raises(DatasetValidationError, match=rf"{field}.*incorrectos: 1\."):
        load_campaign_csv(minimal_csv.replace(original, b"1e-500"))
    data = load_campaign_csv(minimal_csv.replace(original, b"-0.00e-20"))
    assert data[field].iloc[0] == 0


def test_null_bytes_are_rejected_before_csv_parsing(minimal_csv):
    with pytest.raises(DatasetValidationError, match="nulo"):
        load_campaign_csv(minimal_csv.replace(b"Brand", b"Brand\x00A"))


def test_nonfinite_roas_never_wins_the_prepared_ranking(minimal_frame):
    question = next(q for q, key in QUESTIONS.items() if key == "mayor_roas")
    frame = minimal_frame.assign(channel=["A", "B"], spend=[1e-308, 50.0])
    result = run_guided(frame, question)
    assert result.rows == (("B", 1.6),)
    result = run_guided(frame.assign(spend=1e-308), question)
    assert result.status == "empty" and not result.rows and "ROAS" in result.message


def _monthly(app, payload):
    _upload(app, payload)
    app.segmented_control(key="workspace_view").set_value("Consultas con IA").run()
    question = next(q for q, key in QUESTIONS.items() if key == "inversion_por_mes")
    app.selectbox(key="guided_question").set_value(question).run()
    app.button(key="run_guided").click().run()


def test_single_partial_month_is_explained_without_a_chart(app, minimal_csv):
    _monthly(app, minimal_csv.replace(b"2026-01-01", b"2026-01-20"))
    assert not app.get("plotly_chart")
    assert _html(app).count("es un mes parcial") == 1
    assert "02/01/2026" in _html(app) and "20/01/2026" in _html(app)


def test_partial_first_month_and_skipped_month_in_guided_series(app, minimal_csv):
    _monthly(app, minimal_csv.replace(b"2026-01-01", b"2026-03-31"))
    assert "01/2026 es un mes parcial" in _html(app) and "03/2026 es un mes parcial" not in _html(app)
    assert loads(app.get("plotly_chart")[0].proto.spec)["data"][0]["mode"] == "markers"


def test_even_valid_ranking_discloses_tie_break(app, minimal_csv):
    data = minimal_csv.replace(b",Brand,", b",Zulu,", 1).replace(b"200.0", b"50.0")
    _upload(app, data)
    app.segmented_control(key="workspace_view").set_value("Consultas con IA").run()
    app.selectbox(key="guided_question").set_value("¿Qué campaña tiene mayor inversión?").run()
    app.button(key="run_guided").click().run()
    assert "empate" in _html(app) and app.dataframe[0].value.campaign.tolist() == ["Brand"]


def test_categorical_result_treats_group_names_as_text(minimal_frame):
    data = minimal_frame.assign(campaign=["<b>Marca</b>", "Marca"])
    view = present_result(run_guided(data, next(iter(QUESTIONS))))
    chart = result_chart(view)
    assert chart is not None
    assert tuple(chart.data[0].y) == ("&lt;b&gt;Marca&lt;/b&gt;", "Marca")
    assert view.result.rows[0][0] == "<b>Marca</b>"


def test_irregular_observations_do_not_imply_continuous_spend(minimal_frame):
    extra = minimal_frame.iloc[[0]].assign(date=pd.Timestamp("2027-01-01"))
    chart = spend_over_time(pd.concat([minimal_frame, extra]))
    assert chart.data[0].mode == "markers" and chart.data[0].fill != "tozeroy"
    assert "%Y" in chart.layout.xaxis.tickformat and sum(chart.data[0].y) == 450
    assert tuple(chart.layout.xaxis.tickvals) == (date(2026, 1, 1), date(2027, 1, 1))


def test_many_channels_are_legible_without_changing_the_total_or_losing_the_tail(app, minimal_csv):
    rows = [f"2026-01-01,Campaign,Social networks {n},100,1,{n},1,1,1\n" for n in range(1, 21)]
    _upload(app, minimal_csv.splitlines()[0] + b"\n" + "".join(rows).encode())
    trace = loads(app.get("plotly_chart")[1].proto.spec)
    assert len(trace["data"][0]["y"]) == len(set(trace["layout"]["yaxis"]["ticktext"])) == 10
    assert "10 de 20 canales" in _html(app) and "210,00 €" in _html(app)
    assert app.dataframe[0].value["Canal"].tolist() == [f"Social networks {n}" for n in range(20, 0, -1)]
    assert len(app.dataframe[-1].value) == 20


def test_large_counts_travel_as_exact_text_in_both_source_views(app, minimal_csv):
    count = str(2**53 + 1)
    _upload(app, minimal_csv.replace(b"1000,100,", f"1000,{count},".encode()))
    assert app.dataframe[0].value["clicks"].iloc[0] == count
    app.segmented_control(key="workspace_view").set_value("Calidad").run()
    assert app.dataframe[-1].value["Clics"].iloc[0] == count


def test_half_cent_differences_round_consistently_in_both_directions():
    assert format_value(1.005, METRICS["spend"]) == "1,01 €"
    assert difference(.1, .105, METRICS["spend"]) == "+0,01 €"
    assert difference(.105, .1, METRICS["spend"]) == "-0,01 €"
    assert difference(.1, .10005, METRICS["ctr"]) == "+0,01 pp"
    assert difference(.1, .09999999, METRICS["ctr"]) == "0,00 pp"


def _composition_example():
    lines = [
        "date,campaign,channel,impressions,clicks,spend,leads,conversions,revenue",
        "2026-01-01,A,Search,2,1,1,1,1,5",
        "2026-01-07,B,Social,4,2,5,1,1,7",
        "2026-01-08,A,Social,2,1,1,1,1,5",
        "2026-01-14,B,Search,4,2,5,1,1,7",
    ]
    return "\n".join(lines).encode()


@pytest.fixture
def docs(monkeypatch):
    docs = []
    original = DeltaGenerator.download_button

    def capture(self, *args, **kwargs):
        docs.append(kwargs["data"].decode())
        return original(self, *args, **kwargs)

    monkeypatch.setattr(DeltaGenerator, "download_button", capture)
    return docs


def test_periods_warn_on_swapped_mix_with_identical_marginal_groups(app, docs):
    data = _composition_example()
    result = compare_periods(load_campaign_csv(data), 7)
    assert result and result.comparable and result.changed_days == 2
    _upload(app, data)
    app.segmented_control(key="workspace_view").set_value("Comparar").run()
    app.segmented_control(key="compare_kind_0").set_value("Periodos").run()
    app.selectbox(key="period_days_0").set_value(7).run()
    assert "2 de 2" in app.warning[0].value and "campaña y canal" in app.warning[0].value
    assert app.warning[0].value in docs[-1] and "<td>0,00 €</td>" in docs[-1]
    app.selectbox(key="period_scope_0").set_value("Campaña").run()
    assert "1 de 1" in app.warning[0].value and app.warning[0].value in docs[-1]
    app.selectbox(key="period_scope_0").set_value("Canal").run()
    assert not app.warning and "posiciones distintas" in docs[-1] and "<td>—</td>" in docs[-1]


def test_composition_tracks_presence_independent_of_row_counts_or_order():
    frame = load_campaign_csv(_composition_example())
    frame["channel"] = ["Search", "Social", "Search", "Social"]
    data = pd.concat([frame.iloc[[3, 0, 2, 1]], frame.iloc[[0]]])
    result = compare_periods(data, 7)
    assert result and result.comparable and result.changed_days == 0
    assert result.previous.kpis and result.previous.kpis["spend"] == 7


def test_repeated_record_notice_does_not_remove_or_double_count(app, minimal_csv, docs):
    _upload(app, minimal_csv + minimal_csv.splitlines(keepends=True)[1])
    for body in (_html(app), docs[-1]):
        assert "1 fila repetida" in body and "450,00 €" in body and "nueve campos" in body
    _upload(app, minimal_csv)
    assert "fila repetida" not in docs[-1] and "250,00 €" in docs[-1]


def test_report_never_calls_subcent_revenue_zero(minimal_frame):
    values = calculate_kpis(minimal_frame.assign(revenue=0.1))
    report = Report("Vista", "Fechas", "Cobertura", values)
    document = render_report(report, "upload", has_warnings=False, styles="").decode()
    assert "menos de 0,01 € de ingresos" in document


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_invalid_ratios_have_no_displayable_delta(value):
    assert difference(1, value, METRICS["roas"]) == "N/D"
    assert difference(value, 1, METRICS["ctr"]) == "N/D"


def test_invalid_upload_removal_cannot_recover_old_answer_or_download(app, minimal_csv):
    app.button(key="use_review").click().run()
    app.segmented_control(key="workspace_view").set_value("Consultas con IA").run()
    app.button(key="run_guided").click().run()
    assert app.code
    _upload(app, minimal_csv.replace(b"500.0", b"1e-500"))
    assert app.error and not app.code
    app.get("file_uploader")[0].clear().run()
    assert app.button(key="start_demo") and not app.get("download_button")
    app.button(key="start_demo").click().run()
    assert not app.code and "840 registros" in _html(app)


def test_same_content_keeps_selection_but_changed_source_type_drops_answer(app):
    app.button(key="use_review").click().run()
    app.segmented_control(key="workspace_view").set_value("Consultas con IA").run()
    app.button(key="run_guided").click().run()
    assert app.code
    data = (APP.parent / "docs/examples/quality-review.csv").read_bytes()
    _upload(app, data)
    assert not app.code and "CSV validado" in _html(app)
    app.button(key="run_guided").click().run()
    app.get("file_uploader")[0].upload("copia.csv", data).run()
    assert app.code and "copia.csv" in _html(app)
