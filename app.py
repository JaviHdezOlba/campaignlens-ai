"""CampaignLens AI prototype — F0/F1 only, no LLM or SQL execution yet."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from campaignlens.charts import spend_by_channel, spend_over_time
from campaignlens.data_loader import (
    DatasetValidationError,
    get_data_quality_warnings,
    load_campaign_csv,
)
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
    st.plotly_chart(spend_over_time(data), use_container_width=True)
with right:
    st.plotly_chart(spend_by_channel(data), use_container_width=True)

with st.expander("Vista previa del dataset y contrato"):
    st.dataframe(data.head(20), use_container_width=True)
    st.caption("Formato: date, campaign, channel, impressions, clicks, spend, leads, conversions, revenue")

st.divider()
st.subheader("Consultas con IA")
st.info("Pendiente de implementar en F2: LLM → SQL validado → DuckDB. Esta fase no ejecuta IA.")
