from json import loads
from pathlib import Path
from unittest.mock import Mock

import pytest
from streamlit.testing.v1 import AppTest

from campaignlens import analysis, llm_client
from campaignlens.demo_queries import DEMO_QUERIES
from campaignlens.llm_client import EXAMPLE_QUESTIONS, SQLGenerationResult
from campaignlens.sql_validator import MAX_RESULT_ROWS

APP = Path(__file__).resolve().parents[1] / "app.py"


@pytest.fixture
def configured_app(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "mock-unused-key")
    monkeypatch.setattr(llm_client, "OpenAI", Mock(side_effect=AssertionError("Live calls are forbidden.")))
    generate = Mock(return_value=SQLGenerationResult(
        status="sql", sql=DEMO_QUERIES["mayor_inversion"], reason=None,
    ))
    monkeypatch.setattr(analysis, "generate_sql", generate)
    app = AppTest.from_file(str(APP), default_timeout=10).run()
    app.button(key="use_demo").click().run()
    app.segmented_control(key="workspace_view").set_value("Consultas con IA").run()
    assert not app.exception
    generate.assert_not_called()
    return app, generate


def _ask(app):
    app.text_area(key="analysis_question").set_value(EXAMPLE_QUESTIONS[0])
    app.button(key="run_analysis").click().run()
    assert not app.exception


def _upload(app, payload):
    loader = next(widget for widget in app.get("file_uploader") if widget.key == "campaign_csv")
    loader.upload("sintetico.csv", payload).run()


def _shows_record_count(app, count):
    return any(f"{count} registros" in status.value for status in app.get("html"))


def _dashboard_ready(app):
    priority = next((element.value for element in app.get("html") if 'class="priority-layout"' in element.value), "")
    secondary = "".join(element.value for element in app.get("html") if 'class="secondary-metrics"' in element.value)
    return secondary.count("<dd>") == 10 and priority.count("<dd>") == 4 and len(app.get("plotly_chart")) == 2


def test_result_survives_reruns_and_tracks_question(configured_app):
    app, generate = configured_app
    _ask(app)
    finding = next(element.value for element in app.get("html") if 'class="finding"' in element.value)
    assert '<p class="finding-subject">Brand - Search</p>' in finding
    assert '<p class="finding-value">59.450,79 €</p>' in finding
    table = app.dataframe[0]
    assert "59.450,79 €".encode() in table.proto.arrow_data.styler.display_values
    labels = loads(table.proto.columns)
    assert labels["campaign"]["label"] == "Campaña"
    assert labels["total_spend"]["label"] == "Inversión total (€)"
    assert not app.get("plotly_chart")
    sql = app.code[0].value
    app.run()
    assert app.code[0].value == sql

    app.toggle(key="show_original").set_value(True).run()
    assert app.dataframe[0].value.iloc[0]["total_spend"].startswith("59450.79")
    assert set(loads(app.dataframe[0].proto.columns)).isdisjoint({"campaign", "total_spend"})
    app.segmented_control(key="workspace_view").set_value("Resumen").run()
    assert _dashboard_ready(app) and not app.code
    app.segmented_control(key="workspace_view").set_value("Consultas con IA").run()
    assert app.text_area(key="analysis_question").value == EXAMPLE_QUESTIONS[0]
    assert app.toggle(key="show_original").value
    assert app.code[0].value == sql
    generate.assert_called_once()

    app.text_area(key="analysis_question").set_value("Otra pregunta").run()
    assert not app.code
    assert not app.dataframe
    app.segmented_control(key="workspace_view").set_value("Resumen").run()
    app.segmented_control(key="workspace_view").set_value("Consultas con IA").run()
    assert app.text_area(key="analysis_question").value == "Otra pregunta"
    assert not app.code
    app.get("pills")[0].set_value(EXAMPLE_QUESTIONS[1]).run()
    assert not app.code
    generate.assert_called_once()


def test_switching_files_with_the_same_name_invalidates_result(configured_app, minimal_csv):
    app, generate = configured_app
    _ask(app)
    _upload(app, minimal_csv)
    assert not app.exception and not app.code
    assert _shows_record_count(app, 2)
    app.segmented_control(key="workspace_view").set_value("Resumen").run()
    assert _dashboard_ready(app)
    assert len(app.dataframe[0].value) == 2
    app.segmented_control(key="workspace_view").set_value("Consultas con IA").run()

    _ask(app)
    assert app.dataframe[0].value.iloc[0]["total_spend"] == 250.0
    _upload(app, minimal_csv.replace(b"200.0", b"210.0"))
    assert not app.exception and not app.code
    assert not app.dataframe
    assert generate.call_count == 2

    app.button(key="use_demo").click().run()
    assert _shows_record_count(app, 840)
    assert not app.code
    app.button(key="use_upload").click().run()
    assert _shows_record_count(app, 2)
    assert not app.code
    assert generate.call_count == 2


def test_invalid_upload_clears_previous_result_without_calling_the_provider(configured_app, minimal_csv):
    app, generate = configured_app
    _ask(app)
    invalid_csv = minimal_csv.replace(b",Brand,", b',"Brand\nSearch",', 1)
    invalid_csv = invalid_csv.replace(b",100,1,50.0,", b",9223372036854775808.0,1,50.0,")
    _upload(app, invalid_csv)
    assert not app.exception and not app.code
    assert any(
        "Error de validación" in element.value and "impressions" in element.value
        and "Registros de datos incorrectos: 2." in element.value for element in app.error
    )
    assert not app.get("plotly_chart") and not app.dataframe
    app.segmented_control(key="workspace_view").set_value("Resumen").run()
    assert not app.get("plotly_chart") and app.error

    app.button(key="use_demo").click().run()
    assert _dashboard_ready(app) and not app.code
    generate.assert_called_once()


def test_out_of_scope_stays_visible_without_repeating_request(configured_app):
    app, generate = configured_app
    generate.return_value = SQLGenerationResult(status="out_of_scope", sql=None, reason="Predicción")
    app.text_area(key="analysis_question").set_value("¿Cuánto facturaremos mañana?")
    app.button(key="run_analysis").click().run()
    assert any("fuera del alcance" in info.value for info in app.info)
    assert not app.dataframe and not app.code
    app.run()
    assert any("fuera del alcance" in info.value for info in app.info)
    app.segmented_control(key="workspace_view").set_value("Resumen").run()
    assert _dashboard_ready(app)
    generate.assert_called_once()


def test_multirow_result_has_table_and_chart(configured_app):
    app, generate = configured_app
    generate.return_value = SQLGenerationResult(
        status="sql", sql=DEMO_QUERIES["inversion_por_mes"], reason=None,
    )
    app.text_area(key="analysis_question").set_value("¿Cómo evoluciona la inversión por mes?")
    app.button(key="run_analysis").click().run()
    assert not app.exception
    assert len(app.get("plotly_chart")) == 1
    assert len(app.dataframe[0].value) == 11
    assert any("11/2026 es un mes parcial. El CSV llega hasta el 09/11/2026." in element.value
               for element in app.get("html"))
    assert all('class="finding"' not in element.value for element in app.get("html"))
    assert app.code[0].value.strip() == DEMO_QUERIES["inversion_por_mes"].strip()
    generate.assert_called_once()


@pytest.mark.parametrize("complete_month", [False, True], ids=["cutoff-month-excluded", "month-end"])
def test_monthly_result_omits_note_without_a_partial_last_month(configured_app, minimal_csv, complete_month):
    app, generate = configured_app
    sql = DEMO_QUERIES["inversion_por_mes"]
    if complete_month:
        _upload(app, minimal_csv.replace(b"2026-01-02", b"2026-02-28"))
    else:
        sql = sql.replace("FROM campaigns", "FROM campaigns WHERE date < DATE '2026-11-01'")
    generate.return_value = SQLGenerationResult(status="sql", sql=sql, reason=None)
    app.text_area(key="analysis_question").set_value("¿Cómo evoluciona la inversión por mes?")
    app.button(key="run_analysis").click().run()
    assert not app.exception
    assert len(app.get("plotly_chart")) == 1
    assert len(app.dataframe[0].value) == (2 if complete_month else 10)
    assert all("es un mes parcial" not in element.value for element in app.get("html"))
    generate.assert_called_once()


def test_empty_result_keeps_columns_and_sql_without_a_chart(configured_app):
    app, generate = configured_app
    sql = "SELECT campaign FROM campaigns WHERE clicks < 0"
    generate.return_value = SQLGenerationResult(status="sql", sql=sql, reason=None)
    _ask(app)
    assert any("no devolvió filas" in info.value for info in app.info)
    table = app.dataframe[0]
    assert table.value.empty and list(table.value.columns) == ["campaign"]
    assert not app.get("plotly_chart")
    assert app.code[0].value == sql
    generate.assert_called_once()


@pytest.mark.parametrize(
    ("input_count", "limit", "returned"),
    [
        (MAX_RESULT_ROWS - 1, "", MAX_RESULT_ROWS - 1),
        (MAX_RESULT_ROWS, "", MAX_RESULT_ROWS),
        (MAX_RESULT_ROWS + 1, "", MAX_RESULT_ROWS),
        (MAX_RESULT_ROWS + 1, " LIMIT 5", 5),
        (MAX_RESULT_ROWS + 1, " LIMIT 0", 0),
    ],
)
def test_report_warns_only_at_the_global_row_limit(configured_app, minimal_csv, input_count, limit, returned):
    app, generate = configured_app
    header, row, _ = minimal_csv.splitlines(keepends=True)
    _upload(app, header + row * input_count)
    sql = f"SELECT spend FROM campaigns ORDER BY date{limit}"
    generate.return_value = SQLGenerationResult(status="sql", sql=sql, reason=None)
    _ask(app)

    assert app.dataframe[0].value["spend"].tolist() == [200.0] * returned
    assert app.code[0].value == sql
    notices = [info.value for info in app.info if "límite" in info.value]
    if returned == MAX_RESULT_ROWS:
        assert notices == ["La consulta alcanzó el límite de 1.000 filas. Podría haber más registros."]
    else:
        assert notices == []
    generate.assert_called_once()


def test_blank_submission_never_calls_provider_and_new_result_resets_format(configured_app):
    app, generate = configured_app
    app.button(key="run_analysis").click().run()
    assert any("Escribe una pregunta" in warning.value for warning in app.warning)
    generate.assert_not_called()
    _ask(app)
    app.toggle(key="show_original").set_value(True).run()
    _ask(app)
    assert not app.toggle(key="show_original").value
    assert generate.call_count == 2


def test_blocked_sql_keeps_error_without_presenting_results(configured_app):
    app, generate = configured_app
    generate.return_value = SQLGenerationResult(status="sql", sql="SELECT age FROM campaigns", reason=None)
    _ask(app)
    assert any("bloqueó el SQL" in error.value for error in app.error)
    assert not app.dataframe and not app.code and not app.get("plotly_chart")
    generate.assert_called_once()


def test_finding_renders_untrusted_campaign_name_as_text(configured_app, minimal_csv):
    app, generate = configured_app
    _upload(app, minimal_csv.replace(b",Brand,", b",<em>Brand</em>,"))
    _ask(app)
    finding = next(element.value for element in app.get("html") if 'class="finding"' in element.value)
    assert "&lt;em&gt;Brand&lt;/em&gt;" in finding
    assert "<em>Brand</em>" not in finding
    assert app.dataframe[0].value.iloc[0]["campaign"] == "<em>Brand</em>"
    generate.assert_called_once()
