"""Dashboard and guarded natural-language campaign analysis."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from campaignlens.analysis import analyze_question
from campaignlens.charts import spend_by_channel, spend_over_time
from campaignlens.data_loader import (
    DatasetValidationError,
    get_data_quality_warnings,
    load_campaign_csv,
)
from campaignlens.llm_client import EXAMPLE_QUESTIONS, MAX_QUESTION_LENGTH, has_api_key
from campaignlens.metrics import calculate_kpis

DATASET = Path(__file__).parent / "data" / "demo_campaigns.csv"

st.set_page_config(page_title="CampaignLens AI", page_icon="📊", layout="wide")
st.title("CampaignLens AI")
st.caption("MVP · analítica de campañas digitales · datos sintéticos")
st.write(
    "Carga un CSV de campañas o utiliza la demostración para explorar KPIs "
    "calculados a partir de datos reales del archivo (no generados por IA)."
)

uploaded = st.file_uploader("CSV de campañas (UTF-8; máximo 10 MB)", type=["csv"])
if st.button("Usar dataset sintético de demostración"):
    st.session_state["demo_selected"] = True

source = uploaded if uploaded is not None else (DATASET if st.session_state.get("demo_selected") else None)
if source is None:
    st.info("Selecciona un CSV o pulsa «Usar dataset sintético de demostración».")
    st.stop()

try:
    data = load_campaign_csv(source.getvalue() if uploaded is not None else source)
except (DatasetValidationError, OSError) as exc:
    st.error(f"Error de validación: {exc}")
    st.stop()

st.success(f"Dataset válido: {len(data):,} filas y {len(data.columns)} columnas canónicas.")
for note in get_data_quality_warnings(data):
    st.warning(note)

k = calculate_kpis(data)

def display_float(key: str, suffix: str = "", percentage: bool = False) -> str:
    value = k[key]
    if value is None:
        return "N/D"
    return f"{value * (100 if percentage else 1):,.2f}{suffix}"

st.subheader("Indicadores agregados")
metrics = [
    ("Inversión", display_float("spend", " €")),
    ("Impresiones", f"{k['impressions']:,}"),
    ("Clics", f"{k['clicks']:,}"),
    ("Leads", f"{k['leads']:,}"),
    ("Conversiones", f"{k['conversions']:,}"),
    ("Ingresos", display_float("revenue", " €")),
    ("CTR", display_float("ctr", "%", True)),
    ("CPC", display_float("cpc", " €")),
    ("CPM", display_float("cpm", " €")),
    ("CPL", display_float("cpl", " €")),
    ("CPA", display_float("cpa", " €")),
    ("ROAS", display_float("roas", "x")),
    ("Clic → lead", display_float("click_to_lead_rate", "%", True)),
    ("Lead → conversión", display_float("lead_to_conversion_rate", "%", True)),
]
for start in range(0, len(metrics), 4):
    columns = st.columns(4)
    for (name, value), col in zip(metrics[start:start + 4], columns):
        col.metric(name, value)

st.caption("Ratios calculados como cociente de sumas. Si el denominador es cero: N/D.")
st.subheader("Visualización")
left, right = st.columns(2)
with left:
    st.plotly_chart(spend_over_time(data), alt="Evolución de la inversión diaria en euros.")
with right:
    st.plotly_chart(spend_by_channel(data), alt="Canales ordenados por inversión total en euros.")

with st.expander("Vista previa del dataset y contrato"):
    st.dataframe(data.head(20), alt="Primeras veinte filas y columnas canónicas del CSV.")
    st.caption("Formato: date, campaign, channel, impressions, clicks, spend, leads, conversions, revenue")

st.divider()
st.subheader("Consultas con IA")
st.caption("La pregunta se envía a OpenAI. Usa datos sintéticos y evita incluir información sensible en el texto.")
api_configured = has_api_key()
if not api_configured:
    st.info("Configura OPENAI_API_KEY en el entorno del servidor para habilitar las consultas con IA.")


def use_example() -> None:
    example = st.session_state["analysis_example"]
    if example is not None:
        st.session_state["analysis_question"] = example


st.pills(
    "Preguntas de ejemplo", EXAMPLE_QUESTIONS, key="analysis_example",
    on_change=use_example, disabled=not api_configured,
)
with st.form("campaign_analysis"):
    question = st.text_input(
        "Pregunta sobre las campañas", key="analysis_question",
        max_chars=MAX_QUESTION_LENGTH, disabled=not api_configured,
    )
    submitted = st.form_submit_button("Ejecutar consulta", disabled=not api_configured, type="primary")

if submitted and api_configured:
    with st.spinner("Generando y ejecutando la consulta…"):
        result = analyze_question(question, data)

    if result.status == "error":
        st.error(result.message)
    elif result.message:
        st.info(result.message)

    if result.columns:
        names = result.columns
        if len(set(names)) != len(names):
            names = tuple(f"{name} ({index})" for index, name in enumerate(names, 1))
        table = pd.DataFrame(result.rows, columns=names, dtype=object)
        for name in table:
            if any(type(value) is int and abs(value) >= 2**53 for value in table[name]):
                # Preserve integers outside the JavaScript safe integer range.
                table[name] = table[name].astype("string")
        st.dataframe(table, hide_index=True, placeholder="N/D", alt="Resultados de la consulta sobre las campañas.")

    if result.sql is not None:
        with st.expander("SQL generado"):
            st.code(result.sql, language="sql")
