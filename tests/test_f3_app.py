from pathlib import Path
from unittest.mock import Mock

import pytest
from streamlit.testing.v1 import AppTest

from campaignlens import analysis, llm_client
from campaignlens.demo_queries import DEMO_QUERIES
from campaignlens.llm_client import EXAMPLE_QUESTIONS, SQLGenerationResult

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
    assert not app.exception
    generate.assert_not_called()
    return app, generate


def _ask(app):
    app.text_input(key="analysis_question").set_value(EXAMPLE_QUESTIONS[0])
    app.button(key="run_analysis").click().run()
    assert not app.exception


def test_result_survives_reruns_and_tracks_question(configured_app):
    app, generate = configured_app
    _ask(app)
    assert any("Brand - Search" in element.value and "59.450,79 €" in element.value for element in app.text)
    assert "59.450,79 €".encode() in app.dataframe[-1].proto.arrow_data.styler.display_values
    assert len(app.get("plotly_chart")) == 2
    sql = app.code[-1].value
    app.run()
    assert app.code[-1].value == sql

    app.toggle(key="show_original").set_value(True).run()
    assert app.dataframe[-1].value.iloc[0]["total_spend"].startswith("59450.79")
    assert app.code[-1].value == sql
    generate.assert_called_once()

    app.text_input(key="analysis_question").set_value("Otra pregunta").run()
    assert not app.code
    assert len(app.dataframe) == 1
    app.get("pills")[0].set_value(EXAMPLE_QUESTIONS[1]).run()
    assert not app.code
    generate.assert_called_once()


def test_switching_files_with_the_same_name_invalidates_result(configured_app, minimal_csv):
    app, generate = configured_app
    _ask(app)
    app.get("file_uploader")[0].upload("sintetico.csv", minimal_csv).run()
    assert not app.exception and not app.code
    assert any("2 registros" in status.value for status in app.success)
    assert len(app.metric) == 14 and len(app.get("plotly_chart")) == 2

    _ask(app)
    assert app.dataframe[-1].value.iloc[0]["total_spend"] == 250.0
    app.get("file_uploader")[0].upload("sintetico.csv", minimal_csv.replace(b"200.0", b"210.0")).run()
    assert not app.exception and not app.code
    assert len(app.dataframe) == 1
    assert generate.call_count == 2

    app.button(key="use_demo").click().run()
    assert any("840 registros" in status.value for status in app.success)
    assert not app.code
    app.button(key="use_upload").click().run()
    assert any("2 registros" in status.value for status in app.success)
    assert not app.code
    assert generate.call_count == 2


def test_invalid_upload_clears_previous_result_without_calling_the_provider(configured_app, minimal_csv):
    app, generate = configured_app
    _ask(app)
    invalid_csv = minimal_csv.replace(b",1000,100,", b",9223372036854775808.0,100,")
    app.get("file_uploader")[0].upload("sintetico.csv", invalid_csv).run()
    assert not app.exception and not app.code
    assert any("Error de validación" in element.value and "impressions" in element.value for element in app.error)
    assert not app.metric

    app.button(key="use_demo").click().run()
    assert len(app.metric) == 14 and not app.code
    generate.assert_called_once()


def test_out_of_scope_stays_visible_without_repeating_request(configured_app):
    app, generate = configured_app
    generate.return_value = SQLGenerationResult(status="out_of_scope", sql=None, reason="Predicción")
    app.text_input(key="analysis_question").set_value("¿Cuánto facturaremos mañana?")
    app.button(key="run_analysis").click().run()
    assert any("fuera del alcance" in info.value for info in app.info)
    assert len(app.dataframe) == 1 and not app.code
    app.run()
    assert any("fuera del alcance" in info.value for info in app.info)
    assert len(app.metric) == 14
    generate.assert_called_once()


def test_multirow_result_has_table_and_chart(configured_app):
    app, generate = configured_app
    generate.return_value = SQLGenerationResult(
        status="sql", sql=DEMO_QUERIES["inversion_por_mes"], reason=None,
    )
    app.text_input(key="analysis_question").set_value("¿Cómo evoluciona la inversión por mes?")
    app.button(key="run_analysis").click().run()
    assert not app.exception
    assert len(app.get("plotly_chart")) == 3
    assert len(app.dataframe[-1].value) == 11
    generate.assert_called_once()
