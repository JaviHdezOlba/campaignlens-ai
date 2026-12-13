from json import loads
from pathlib import Path
from re import findall
from unittest.mock import Mock

import pytest
from streamlit.testing.v1 import AppTest

from campaignlens import analysis, llm_client
from campaignlens.llm_client import EXAMPLE_QUESTIONS, LLMError, SQLGenerationResult

APP = Path(__file__).resolve().parents[1] / "app.py"


@pytest.fixture
def app(monkeypatch):
    # Fail immediately if a Streamlit test ever reaches the real SDK constructor.
    monkeypatch.setattr(llm_client, "OpenAI", Mock(side_effect=AssertionError("Live calls are forbidden.")))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    return AppTest.from_file(str(APP), default_timeout=10)


def _load_demo(app):
    app.run()
    assert not app.get("plotly_chart")
    app.button(key="start_demo").click().run()
    assert not app.exception


def test_campaign_terms_and_upload_unit_match_the_csv(app):
    app.run()
    assert any("Inversión, impresiones y conversiones" in item.value for item in app.get("html"))
    uploader = next(widget for widget in app.get("file_uploader") if widget.key == "campaign_csv")
    assert "10 MiB" in uploader.label
    app.button(key="start_demo").click().run()
    assert "Impresiones, clics y costes" in [item.value for item in app.subheader]
    llm_client.OpenAI.assert_not_called()


def test_dashboard_runs_without_openai_key(app):
    _load_demo(app)
    priority = next(element.value for element in app.get("html") if 'class="priority-layout"' in element.value)
    assert findall(r"<dt>([^<]+)</dt><dd>([^<]+)</dd>", priority) == [
        ("Inversión", "194.493,48 €"), ("Ingresos", "628.462,49 €"), ("ROAS", "3,23x"), ("CTR", "2,44 %"),
    ]
    secondary = "".join(element.value for element in app.get("html") if 'class="secondary-metrics"' in element.value)
    assert dict(findall(r"<dt>([^<]+)</dt><dd>([^<]+)</dd>", secondary)) == {
        "Impresiones": "6.083.460",
        "Clics": "148.585",
        "Coste por clic": "1,31 €",
        "Coste por mil impresiones": "31,97 €",
        "Leads": "18.651",
        "Conversiones": "5.078",
        "Coste por lead": "10,43 €",
        "Coste por conversión": "38,30 €",
        "Clic a lead": "12,55 %",
        "Lead a conversión": "27,23 %",
    }
    assert len(app.get("plotly_chart")) == 2
    assert len(app.dataframe) == 1
    assert len(app.dataframe[0].value) == 840
    app.segmented_control(key="workspace_view").set_value("Consultas con IA").run()
    assert any("OPENAI_API_KEY" in info.value for info in app.info)
    assert app.button(key="run_analysis").proto.disabled
    assert app.text_area(key="analysis_question").proto.disabled
    llm_client.OpenAI.assert_not_called()


def test_example_prefills_and_only_submit_runs_the_mocked_query(app, monkeypatch):
    sql = "SELECT COUNT(*) AS records, SUM(clicks) / 0 AS undefined FROM campaigns"
    generate = Mock(return_value=SQLGenerationResult(status="sql", sql=sql, reason=None))
    monkeypatch.setattr(analysis, "generate_sql", generate)
    monkeypatch.setenv("OPENAI_API_KEY", "mock-unused-key")
    _load_demo(app)
    app.segmented_control(key="workspace_view").set_value("Consultas con IA").run()
    generate.assert_not_called()

    examples = next(pill for pill in app.get("pills") if pill.key == "analysis_example")
    for example in EXAMPLE_QUESTIONS:
        examples.set_value(example).run()
        assert app.text_area(key="analysis_question").value == example
        examples = next(pill for pill in app.get("pills") if pill.key == "analysis_example")
    generate.assert_not_called()

    question = "¿Cuántos registros hay?"
    app.text_area(key="analysis_question").set_value(question)
    app.button(key="run_analysis").click().run()
    assert not app.exception and not app.error
    generate.assert_called_once_with(question, client=None)
    assert len(app.dataframe) == 1
    table = app.dataframe[0]
    assert table.value.to_dict("records") == [{"records": 840, "undefined": None}]
    assert table.proto.placeholder == "N/D"
    assert any(expander.label == "SQL generado" for expander in app.expander)
    assert app.code[0].value == sql

    app.run()
    generate.assert_called_once()


def test_provider_failure_keeps_the_dashboard_available(app, monkeypatch):
    generate = Mock(side_effect=LLMError("No se pudo conectar con OpenAI."))
    monkeypatch.setattr(analysis, "generate_sql", generate)
    monkeypatch.setenv("OPENAI_API_KEY", "mock-unused-key")
    _load_demo(app)
    app.segmented_control(key="workspace_view").set_value("Consultas con IA").run()

    app.text_area(key="analysis_question").set_value("¿Cuánto se invirtió?")
    app.button(key="run_analysis").click().run()
    assert not app.exception
    assert not app.dataframe
    assert any("No se pudo conectar" in error.value for error in app.error)
    app.segmented_control(key="workspace_view").set_value("Resumen").run()
    assert len(app.get("plotly_chart")) == 2 and len(app.dataframe) == 1
    generate.assert_called_once()


def test_monthly_chart_is_local_and_selection_survives_view_changes(app):
    _load_demo(app)
    assert app.segmented_control(key="spend_period").value == "Diario"
    app.segmented_control(key="spend_period").set_value("Mensual").run()
    assert not app.exception
    monthly = loads(app.get("plotly_chart")[0].proto.spec)["data"][0]
    assert len(monthly["x"]) == 11
    assert monthly["marker"]["pattern"]["shape"] == [""] * 10 + ["/"]
    assert "mes parcial" in monthly["customdata"][-1][0]
    app.segmented_control(key="workspace_view").set_value("Consultas con IA").run()
    app.segmented_control(key="workspace_view").set_value("Resumen").run()
    assert app.segmented_control(key="spend_period").value == "Mensual"
    app.segmented_control(key="spend_period").set_value("Diario").run()
    daily = loads(app.get("plotly_chart")[0].proto.spec)["data"][0]
    assert len(daily["x"]) == 105 and daily["line"]["shape"] == "linear"
    llm_client.OpenAI.assert_not_called()
