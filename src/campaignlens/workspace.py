"""Streamlit presentation for the dashboard and the query report."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from html import escape

import pandas as pd
import streamlit as st

from campaignlens.analysis import AnalysisResult
from campaignlens.charts import CHANNEL_LIMIT, channel_chart, channel_totals, result_chart, spend_over_time
from campaignlens.explanations import describe_result
from campaignlens.metrics import calculate_kpis
from campaignlens.presentation import (
    METRICS,
    format_value,
    partial_month_note,
    present_result,
    result_column_labels,
    result_table,
    source_table,
)
from campaignlens.report import Report
from campaignlens.sql_validator import MAX_RESULT_ROWS

OVERVIEW = "Resumen"
COMPARE = "Comparar"
QUALITY = "Calidad"
QUESTIONS = "Consultas con IA"

_UNIT_COSTS = {"cpc", "cpm", "cpl", "cpa"}
_CHART_CONFIG = {"displayModeBar": False, "scrollZoom": False}


def filter_key(name: str) -> str:
    """Give the browser fresh controls when the active dataset changes."""
    return f"{name}_{st.session_state.get('dataset_revision', 0)}"


def show_note(text: str) -> None:
    """Render secondary text at the workspace's verified contrast."""
    st.html(f'<p class="workspace-note">{escape(text)}</p>')


def navigation(*, api_configured: bool) -> str:
    st.html(
        '<div class="brand"><div class="brand-sign" aria-hidden="true">'
        '<i></i><i></i><i></i></div><strong class="brand-name">CampaignLens <span>AI</span></strong></div>',
        width="content",
    )
    return st.segmented_control(
        "Sección", (OVERVIEW, COMPARE, QUALITY, QUESTIONS), default=OVERVIEW, required=True,
        key="workspace_view", label_visibility="collapsed", wrap=True,
        format_func=lambda view: "Consultas" if view == QUESTIONS and not api_configured else view,
    ) or OVERVIEW


def show_page_title(section: str) -> None:
    title = {
        OVERVIEW: "Rendimiento de campañas", COMPARE: "Comparar rendimiento",
        QUALITY: "Calidad de datos", QUESTIONS: "Consultas de campañas",
    }
    st.html(f'<h1 class="page-title">{title[section]}</h1>', width="content")


def quantity(count: int, singular: str, plural: str) -> str:
    return f"{format_value(count)} {singular if count == 1 else plural}"


def show_dataset(data: pd.DataFrame, source: str, *, synthetic: bool) -> str:
    start, end = data["date"].min(), data["date"].max()
    period = f"{format_value(start)} – {format_value(end)}"
    with st.container(key="dataset_context"):
        status = "Datos sintéticos" if synthetic else "CSV validado"
        origin = "" if synthetic and source == "Demostración" else f'<span class="source-filename">{escape(source)}</span>'
        st.html(
            '<div class="dataset-ledger">'
            f'<span class="source-status">{status}</span>{origin}'
            f'<span>{period}</span>'
            f"<span>{quantity(data['date'].nunique(), 'fecha', 'fechas')} con datos</span>"
            f"<span>{quantity(len(data), 'registro', 'registros')}</span>"
            f"<span>{quantity(data['campaign'].nunique(), 'campaña', 'campañas')}</span>"
            f"<span>{quantity(data['channel'].nunique(), 'canal', 'canales')}</span>"
            "</div>"
        )
    return period


def _metric_pair(key: str, value: int | float | None) -> str:
    metric = METRICS[key]
    if key in _UNIT_COSTS:
        metric = replace(metric, unit="€")
    return f"<dt>{metric.label}</dt><dd>{escape(format_value(value, metric))}</dd>"


def _show_priority_metrics(data: pd.DataFrame, kpis: dict[str, int | float | None]) -> None:
    dates = data["date"].drop_duplicates().sort_values().tail(14)
    recent = data.loc[data["date"].isin(dates)]
    daily = [calculate_kpis(group) for _, group in recent.groupby("date", sort=True)]

    def figure(key: str) -> str:
        values = [day[key] for day in daily]
        peak = max((value or 0) for value in values)
        bars = ""
        if peak and len(values) > 1:
            columns = "".join(
                '<i class="missing"></i>' if value is None else
                f'<i style="height:{100 * (value / peak):.3f}%"></i>'
                for value in values
            )
            bars = f'<span class="mini-series" aria-hidden="true">{columns}</span>'
        return f'<div class="priority-stat priority-{key}">{_metric_pair(key, kpis[key])}{bars}</div>'

    with st.container(key="priority_metrics", gap="xsmall"):
        st.html(
            '<div class="priority-layout">'
            f'<dl class="priority-finance">{figure("spend")}{figure("revenue")}</dl>'
            f'<dl class="priority-ratios">{figure("roas")}{figure("ctr")}</dl>'
            "</div>"
        )
        if len(daily) > 1 and (kpis["spend"] or kpis["revenue"] or kpis["ctr"]):
            show_note(
                f"Totales y ratios del periodo completo. Minigráficos de las últimas {len(daily)} fechas "
                "con datos, con escala propia por indicador."
            )


def show_dashboard(data: pd.DataFrame, period: str) -> Report:
    kpis = calculate_kpis(data)
    _show_priority_metrics(data, kpis)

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
            show_note("Euros por mes con registros" if monthly else "Euros por fecha observada · sin imputar días ausentes")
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
            totals = channel_totals(data)
            limited = len(totals) > CHANNEL_LIMIT
            description = (
                f"{CHANNEL_LIMIT} de {format_value(len(totals))} canales con mayor inversión en euros"
                if limited else "Euros acumulados en el periodo"
            )
            show_note(description)
            st.plotly_chart(
                channel_chart(totals), height=max(275, 34 * min(len(totals), CHANNEL_LIMIT) + 60),
                theme=None, config=_CHART_CONFIG, key="channel_spend",
                alt=f"Canales ordenados de mayor a menor inversión. {description}.",
            )
            if limited:
                with st.expander("Ver todos los canales", icon=":material/table_view:"):
                    st.dataframe(
                        totals.rename(columns={"channel": "Canal", "spend": "Inversión (€)"}),
                        hide_index=True, key="all_channels", height="auto",
                        alt="Inversión de cada canal del CSV ordenada de mayor a menor.",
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
            source_table(data), key="source_data", hide_index=True,
            alt="Filas y columnas canónicas del conjunto activo.",
        )

    span = (data["date"].max().date() - data["date"].min().date()).days + 1
    return Report(
        title="Rendimiento de campañas", period=period,
        coverage=(
            f"{format_value(data['date'].nunique())} de {quantity(span, 'día', 'días')} con registros. "
            f"{quantity(len(data), 'fila', 'filas')} · {quantity(data['campaign'].nunique(), 'campaña', 'campañas')} · "
            f"{quantity(data['channel'].nunique(), 'canal', 'canales')}."
        ),
        a=kpis,
    )


def show_report(
    result: AnalysisResult, question: str, source: str, period: str, *,
    dataset_start: date, dataset_end: date, guided: bool = False,
) -> None:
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

        if guided and explanation.subject:
            show_note("Se muestra un único grupo. En caso de empate, el SQL elige el primero por nombre.")
        if note := partial_month_note(view, dataset_start, dataset_end):
            show_note(note)
        if result.columns:
            with st.container(key="report_table_tools", horizontal=True, horizontal_alignment="distribute",
                              vertical_alignment="center", gap="xsmall"):
                original = st.toggle(
                    "Ver valores originales", key="guided_original" if guided else "show_original", persist_state="session",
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
                st.plotly_chart(
                    chart, theme=None, config=_CHART_CONFIG, key="query_chart",
                    alt="Comparación gráfica de las filas de la tabla de resultados.",
                )
        if result.sql is not None:
            label = "SQL predefinido" if guided else "SQL generado"
            if result.status == "error":
                label += " · ejecución fallida"
            with st.expander(label, key="generated_sql", icon=":material/code:"):
                st.code(result.sql, language="sql")
