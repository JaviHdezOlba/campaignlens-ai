from pathlib import Path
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
    app.button[0].click().run()
    assert not app.exception


def test_dashboard_runs_without_openai_key(app):
    _load_demo(app)
    assert len(app.metric) == 14
    assert len(app.get("plotly_chart")) == 2
    assert any("OPENAI_API_KEY" in info.value for info in app.info)
    assert app.button[-1].proto.disabled
    llm_client.OpenAI.assert_not_called()


def test_example_prefills_and_only_submit_runs_the_mocked_query(app, monkeypatch):
    sql = "SELECT COUNT(*) AS records, SUM(clicks) / 0 AS undefined FROM campaigns"
    generate = Mock(return_value=SQLGenerationResult(status="sql", sql=sql, reason=None))
    monkeypatch.setattr(analysis, "generate_sql", generate)
    monkeypatch.setenv("OPENAI_API_KEY", "mock-unused-key")
    _load_demo(app)
    generate.assert_not_called()

    app.get("pills")[0].set_value(EXAMPLE_QUESTIONS[0]).run()
    assert app.text_input(key="analysis_question").value == EXAMPLE_QUESTIONS[0]
    generate.assert_not_called()

    question = "¿Cuántos registros hay?"
    app.text_input(key="analysis_question").set_value(question)
    app.button[-1].click().run()
    assert not app.exception and not app.error
    generate.assert_called_once_with(question, client=None)
    assert app.dataframe[-1].value.to_dict("records") == [{"records": 840, "undefined": None}]
    assert app.dataframe[-1].proto.placeholder == "N/D"
    assert app.expander[-1].label == "SQL generado"
    assert app.code[-1].value == sql

    app.run()
    generate.assert_called_once()


def test_provider_failure_keeps_the_dashboard_available(app, monkeypatch):
    generate = Mock(side_effect=LLMError("No se pudo conectar con OpenAI."))
    monkeypatch.setattr(analysis, "generate_sql", generate)
    monkeypatch.setenv("OPENAI_API_KEY", "mock-unused-key")
    _load_demo(app)

    app.text_input(key="analysis_question").set_value("¿Cuánto se invirtió?")
    app.button[-1].click().run()
    assert not app.exception
    assert len(app.metric) == 14 and len(app.dataframe) == 1
    assert any("No se pudo conectar" in error.value for error in app.error)
