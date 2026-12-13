"""Streamlit presentation for the dashboard and the query report."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from html import escape

import pandas as pd
import streamlit as st

from campaignlens.analysis import AnalysisResult
from campaignlens.charts import result_chart, spend_by_channel, spend_over_time
from campaignlens.explanations import describe_result
from campaignlens.metrics import calculate_kpis
from campaignlens.presentation import (
    METRICS,
    format_value,
    partial_month_note,
    present_result,
    result_column_labels,
    result_table,
)
from campaignlens.sql_validator import MAX_RESULT_ROWS

OVERVIEW = "Resumen"
QUESTIONS = "Consultas con IA"

_UNIT_COSTS = {"cpc", "cpm", "cpl", "cpa"}
_CHART_CONFIG = {"displayModeBar": False, "scrollZoom": False}


def show_note(text: str) -> None:
    """Render secondary text at the workspace's verified contrast."""
    st.html(f'<p class="workspace-note">{escape(text)}</p>')


def navigation() -> str:
    with st.container(
        key="workspace_nav", horizontal=True, horizontal_alignment="distribute",
        vertical_alignment="center", gap="small",
    ):
        st.html(
            '<div class="brand"><div class="brand-sign" aria-hidden="true">'
            '<i></i><i></i><i></i></div><strong class="brand-name">CampaignLens AI</strong></div>',
            width="content",
        )
        return st.segmented_control(
            "Sección", (OVERVIEW, QUESTIONS), default=OVERVIEW, required=True,
            key="workspace_view", label_visibility="collapsed", wrap=False,
        ) or OVERVIEW


def show_page_title(section: str) -> None:
    title = "Rendimiento de campañas" if section == OVERVIEW else "Preguntas sobre campañas"
    st.html(f'<h1 class="page-title">{title}</h1>', width="content")


def show_dataset(data: pd.DataFrame, source: str, *, synthetic: bool) -> str:
    start, end = data["date"].min(), data["date"].max()
    period = f"{format_value(start)} – {format_value(end)}"
    with st.container(key="dataset_context"):
        status = "Datos sintéticos" if synthetic else "CSV validado"
        origin = "" if synthetic else f'<span class="source-filename">{escape(source)}</span>'
        st.html(
            '<div class="dataset-ledger">'
            f'<span class="source-status">{status}</span>{origin}'
            f'<span>{period}</span>'
            f"<span>{format_value(len(data))} registros</span>"
            f"<span>{format_value(data['campaign'].nunique())} campañas</span>"
            f"<span>{format_value(data['channel'].nunique())} canales</span>"
            "</div>"
        )
    return period


def _metric_pair(key: str, value: int | float | None) -> str:
    metric = METRICS[key]
    if key in _UNIT_COSTS:
        metric = replace(metric, unit="€")
    return f"<dt>{metric.label}</dt><dd>{escape(format_value(value, metric))}</dd>"


def _show_priority_metrics(kpis: dict[str, int | float | None]) -> None:
    def figure(key: str) -> str:
        return f'<div class="priority-stat priority-{key}">{_metric_pair(key, kpis[key])}</div>'

    with st.container(key="priority_metrics"):
        st.html(
            '<div class="priority-layout">'
            f'<dl class="priority-finance">{figure("spend")}{figure("revenue")}</dl>'
            f'<dl class="priority-ratios">{figure("roas")}{figure("ctr")}</dl>'
            "</div>"
        )


def show_dashboard(data: pd.DataFrame) -> None:
    kpis = calculate_kpis(data)
    _show_priority_metrics(kpis)

    with st.container(key="investment_charts"):
        with st.container(key="chart_daily"):
            with st.container(key="chart_time_header", horizontal=True, horizontal_alignment="distribute",
                              vertical_alignment="center", gap="xsmall"):
                st.header("Inversión en el tiempo", width="content")
                monthly = st.segmented_control(
                    "Granularidad de la inversión", ("Diario", "Mensual"), default="Diario",
                    required=True, key="spend_period", label_visibility="collapsed",
                    persist_state="session",
                ) == "Mensual"
            show_note("Euros por mes con registros" if monthly else "Euros por día con registros")
            st.plotly_chart(
                spend_over_time(data, monthly=monthly), height=275, theme=None, config=_CHART_CONFIG,
                key="daily_spend",
                alt=("Inversión en euros por mes. Las barras rayadas indican meses parciales."
                     if monthly else "Inversión en euros por fecha del conjunto activo."),
            )
            if monthly:
                show_note("El rayado señala los meses cortados por las fechas del CSV. No se imputan los días sin registros.")
        with st.container(key="chart_channel"):
            with st.container(key="chart_channel_header", horizontal=True,
                              vertical_alignment="center", gap="xsmall"):
                st.header("Inversión por canal", width="content")
            show_note("Euros acumulados en el periodo")
            st.plotly_chart(
                spend_by_channel(data), height=275, theme=None, config=_CHART_CONFIG,
                key="channel_spend", alt="Canales ordenados de mayor a menor inversión en euros.",
            )

    st.header("Desglose de indicadores")
    groups = (
        ("traffic", "Impresiones, clics y costes", ("impressions", "clicks", "cpc", "cpm")),
        ("conversion", "Captación y conversión", (
            "leads", "conversions", "cpl", "cpa", "click_to_lead_rate", "lead_to_conversion_rate",
        )),
    )
    with st.container(key="metric_breakdown"):
        for group, label, keys in groups:
            with st.container(key=f"kpi_{group}"):
                st.subheader(label)
                rows = "".join(f"<div>{_metric_pair(key, kpis[key])}</div>" for key in keys)
                st.html(f'<dl class="secondary-metrics">{rows}</dl>')
    with st.expander("Cómo se calculan los ratios", icon=":material/functions:"):
        st.write(
            "Se dividen los totales del conjunto activo. N/D indica un valor indefinido. "
            "El CTR usa clics por impresión y el ROAS ingresos por euro invertido."
        )
        st.markdown(
            "- **CPC, CPL y CPA** · inversión por clic, lead y conversión, respectivamente.\n"
            "- **CPM** · inversión por mil impresiones.\n"
            "- **Clic a lead** · leads divididos por clics.\n"
            "- **Lead a conversión** · conversiones divididas por leads."
        )

    with st.expander("Datos originales del CSV", key="source_data_details", icon=":material/table_view:"):
        st.dataframe(
            data, key="source_data", hide_index=True,
            alt="Filas y columnas canónicas del conjunto activo.",
        )


def show_report(result: AnalysisResult, question: str, source: str, period: str, *, dataset_end: date) -> None:
    view = present_result(result)
    with st.container(key="query_report"):
        with st.container(gap="xsmall"):
            st.header("Resultado del análisis")
            st.html(f'<p class="report-question">{escape(question)}</p>')
            show_note(f"{source} · Periodo del CSV {period}")
        explanation = describe_result(view)
        if result.status == "error":
            st.error(explanation.text)
        elif result.status in {"empty", "out_of_scope"}:
            st.info(explanation.text)
        elif explanation.title:
            subject = f'<p class="finding-subject">{escape(explanation.subject)}</p>' if explanation.subject else ""
            st.html(
                f'<section class="finding" aria-label="{escape(explanation.text)}">'
                f'<div><h3>{escape(explanation.title)}</h3>{subject}</div>'
                f'<p class="finding-value">{escape(explanation.value)}</p></section>'
            )
        else:
            show_note(explanation.text)

        if result.columns:
            with st.container(key="report_table_tools", horizontal=True, horizontal_alignment="distribute",
                              vertical_alignment="center", gap="xsmall"):
                original = st.toggle(
                    "Ver valores originales", key="show_original", persist_state="session",
                )
                count = len(result.rows)
                st.text("1 fila devuelta" if count == 1 else f"{format_value(count)} filas devueltas")
            if count == MAX_RESULT_ROWS:
                st.info(
                    f"La consulta alcanzó el límite de {format_value(MAX_RESULT_ROWS)} filas. Podría haber más registros."
                )
            st.dataframe(
                result_table(view, original=original), key="analysis_table",
                column_config=None if original else result_column_labels(view),
                height=min(448, 38 + 34 * count) if count > 8 else "auto",
                hide_index=True, row_height=34, placeholder="N/D",
                alt="Resultados de DuckDB correspondientes a la pregunta enviada.",
            )
            if (chart := result_chart(view)) is not None:
                st.subheader("Visualización de los resultados")
                if note := partial_month_note(view, dataset_end):
                    show_note(note)
                st.plotly_chart(
                    chart, theme=None, config=_CHART_CONFIG, key="query_chart",
                    alt="Comparación gráfica de las filas de la tabla de resultados.",
                )
        if result.sql is not None:
            label = "SQL generado" if result.status != "error" else "SQL generado · ejecución fallida"
            with st.expander(label, key="generated_sql", icon=":material/code:"):
                st.code(result.sql, language="sql")
