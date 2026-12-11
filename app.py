"""Dashboard and guarded natural-language campaign analysis."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import streamlit as st

from campaignlens.analysis import analyze_question
from campaignlens.charts import result_chart, spend_by_channel, spend_over_time
from campaignlens.data_loader import (
    DatasetValidationError,
    get_data_quality_warnings,
    load_campaign_csv,
)
from campaignlens.explanations import explain_result
from campaignlens.llm_client import EXAMPLE_QUESTIONS, MAX_QUESTION_LENGTH, has_api_key
from campaignlens.metrics import calculate_kpis
from campaignlens.presentation import METRICS, format_value, present_result, result_table

DATASET = Path(__file__).parent / "data" / "demo_campaigns.csv"
KPI_GROUPS = (
    ("Inversión y retorno", ("spend", "revenue", "roas", "cpm")),
    ("Alcance y tráfico", ("impressions", "clicks", "ctr", "cpc")),
    ("Captación y conversión", ("leads", "conversions", "cpl", "cpa", "click_to_lead_rate", "lead_to_conversion_rate")),
)


def select_uploaded_csv() -> None:
    if st.session_state.get("campaign_csv") is not None:
        st.session_state["dataset_source"] = "upload"


def use_example() -> None:
    example = st.session_state["analysis_example"]
    if example is not None:
        st.session_state["analysis_question"] = example


st.set_page_config(page_title="CampaignLens AI", page_icon=":material/monitoring:", layout="wide")
st.title("CampaignLens AI")
st.caption("Analiza inversión, rendimiento y conversiones de tus campañas digitales.")

with st.container(border=True):
    st.header("Datos")
    uploaded = st.file_uploader(
        "CSV de campañas (UTF-8, hasta 10 MB)", type=["csv"],
        key="campaign_csv", on_change=select_uploaded_csv,
    )
    with st.container(horizontal=True):
        if st.button("Usar dataset sintético de demostración", key="use_demo", icon=":material/science:"):
            st.session_state["demo_selected"] = True
            st.session_state["dataset_source"] = "demo"
        if uploaded is not None and st.session_state.get("dataset_source") == "demo":
            if st.button("Usar CSV cargado", key="use_upload"):
                st.session_state["dataset_source"] = "upload"

    use_upload = uploaded is not None and st.session_state.get("dataset_source") != "demo"
    use_demo = not use_upload and st.session_state.get("demo_selected", False)
    if not (use_upload or use_demo):
        st.session_state.pop("last_analysis", None)
        st.info("Carga un CSV o usa la demostración con datos sintéticos.")
        st.stop()

    try:
        payload = uploaded.getvalue() if use_upload else DATASET.read_bytes()
        dataset_id = ("upload" if use_upload else "demo", sha256(payload).digest())
        if st.session_state.get("dataset_id") != dataset_id:
            st.session_state.pop("last_analysis", None)
            st.session_state["dataset_id"] = dataset_id
        data = load_campaign_csv(payload)
    except (DatasetValidationError, OSError) as exc:
        st.session_state.pop("last_analysis", None)
        st.error(f"Error de validación: {exc}")
        st.stop()

    if use_demo:
        st.badge("Demostración con datos sintéticos", color="blue", icon=":material/science:")
    else:
        st.text(f"Origen: {uploaded.name}")
    st.success(f"CSV válido · {format_value(len(data))} registros", icon=":material/check_circle:")
    start, end = data["date"].min(), data["date"].max()
    st.caption(
        f"{format_value(data['campaign'].nunique())} campañas · "
        f"{format_value(data['channel'].nunique())} canales · "
        f"Del {format_value(start)} al {format_value(end)}"
    )
    for note in get_data_quality_warnings(data):
        st.warning(note)


dashboard, questions = st.tabs(["Resumen", "Consultas con IA"], key="main_tabs")
with dashboard:
    st.header("Indicadores agregados")
    kpis = calculate_kpis(data)
    for section, keys in KPI_GROUPS:
        st.subheader(section)
        grid = st.grid(columns=min(4, len(keys)), min_column_width=165, gap="small")
        for key in keys:
            metric = METRICS[key]
            grid.metric(metric.label, format_value(kpis[key], metric), border=True, height="stretch")
    st.caption("Los ratios se calculan como cocientes de sumas. N/D indica un valor indefinido.")

    st.header("Inversión por fecha y canal")
    left, right = st.columns(2, gap="medium")
    with left:
        st.plotly_chart(
            spend_over_time(data).update_layout(separators=",."), alt="Evolución de la inversión diaria en euros.",
        )
    with right:
        st.plotly_chart(
            spend_by_channel(data).update_layout(separators=",."), alt="Canales ordenados por inversión total en euros.",
        )

    with st.expander("Datos originales del CSV", icon=":material/table_view:"):
        st.dataframe(data, hide_index=True, alt="Filas y columnas canónicas del conjunto activo.")

with questions:
    st.header("Consultas con IA")
    st.caption("OpenAI recibe la pregunta. Usa datos sintéticos y evita incluir información sensible en el texto.")
    api_configured = has_api_key()
    if not api_configured:
        st.info("Configura OPENAI_API_KEY en el entorno del servidor para habilitar las consultas con IA.")

    with st.container(border=True):
        st.pills(
            "Preguntas de ejemplo", EXAMPLE_QUESTIONS, key="analysis_example",
            on_change=use_example, disabled=not api_configured,
        )
        question = st.text_input(
            "Pregunta sobre las campañas", key="analysis_question",
            max_chars=MAX_QUESTION_LENGTH, disabled=not api_configured,
        ).strip()
        submitted = st.button(
            "Ejecutar consulta", key="run_analysis", disabled=not api_configured,
            type="primary", icon=":material/play_arrow:",
        )

    if submitted and api_configured:
        if question:
            st.session_state.pop("show_original", None)
            with st.spinner("Generando y ejecutando la consulta…"):
                result = analyze_question(question, data)
            st.session_state["last_analysis"] = (dataset_id, question, result)
        else:
            st.warning("Escribe una pregunta antes de ejecutar la consulta.")

    saved = st.session_state.get("last_analysis")
    if saved and saved[:2] == (dataset_id, question):
        result = saved[2]
        view = present_result(result)
        st.subheader("Resultado del análisis")
        st.text(question)
        explanation = explain_result(view)
        if result.status == "error":
            st.error(explanation)
        elif result.status in {"empty", "out_of_scope"}:
            st.info(explanation)
        else:
            st.text(explanation)

        if result.columns:
            original = st.toggle("Ver valores originales", key="show_original")
            st.dataframe(
                result_table(view, original=original), hide_index=True, placeholder="N/D",
                alt="Resultados de DuckDB para la pregunta mostrada.",
            )
            if (chart := result_chart(view)) is not None:
                st.plotly_chart(chart, alt="Comparación gráfica de las filas de la tabla de resultados.")

        if result.sql is not None:
            with st.expander("SQL generado", icon=":material/code:"):
                st.code(result.sql, language="sql")
