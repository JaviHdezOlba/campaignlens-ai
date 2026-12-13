"""Streamlit controls for comparisons of groups and successive periods."""

from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

from campaignlens.comparison import Dimension, Period, compare_groups, compare_periods
from campaignlens.periods import WINDOWS
from campaignlens.presentation import METRICS, format_value
from campaignlens.report import GROUPS, Report
from campaignlens.workspace import filter_key, quantity, show_note


def _picker_key(field: str) -> str:
    return f"compare_{field}_{st.session_state.get('comparison_version', 0)}"


def _reset_pair() -> None:
    # A new control identity keeps the browser in sync when its option list changes.
    for field in ("a", "b"):
        st.session_state.pop(_picker_key(field), None)
    st.session_state["comparison_version"] = st.session_state.get("comparison_version", 0) + 1


def reset_comparison() -> None:
    _reset_pair()
    for key in ("compare_kind", "compare_window", "period_scope", "period_days", "period_channel", "period_campaign"):
        st.session_state.pop(filter_key(key), None)


def _row(key: str, report: Report) -> str:
    assert report.b is not None
    metric = METRICS[key]
    left, right = report.a[key], report.b[key]
    highest = max(left or 0, right or 0)

    def cell(value: int | float | None, side: str) -> str:
        # The two bars in each row share a zero origin. Missing is distinct from zero.
        track = ""
        if report.comparable and value is not None and left is not None and right is not None and highest:
            width = 100 * (value / highest)
            track = f'<span aria-hidden="true" class="track"><i style="width:{width:.4f}%"></i></span>'
        return (
            f'<td class="value-{side}"><span class="mobile-label" aria-hidden="true">{side}</span>'
            f'{escape(format_value(value, metric))}{track}</td>'
        )

    return (
        f'<tr><th scope="row">{metric.label}</th>{cell(left, "A")}{cell(right, "B")}'
        f'<td class="difference"><span class="mobile-label" aria-hidden="true">B − A</span>{report.delta(key)}</td></tr>'
    )


def _table(report: Report) -> None:
    rows = "".join(
        f'<tbody><tr class="group"><th colspan="4" scope="rowgroup">{heading}</th></tr>'
        + "".join(_row(key, report) for key in keys) + "</tbody>"
        for heading, keys in GROUPS.items()
    )
    st.html(
        f'<table class="comparison" aria-label="{escape(report.title)}">'
        f'<thead><tr><th scope="col">Indicador</th><th scope="col" class="value-A">A · {escape(report.label_a)}</th>'
        f'<th scope="col" class="value-B">B · {escape(report.label_b)}</th><th scope="col">B − A</th></tr></thead>'
        f'{rows}</table>'
    )
    show_note(
        "N/D indica que falta una base válida. Las diferencias se calculan antes de redondear "
        "y las tasas se restan en puntos porcentuales (pp). La comparación es descriptiva."
    )


def _dates(period: Period) -> str:
    return f"{format_value(period.start)} – {format_value(period.end)}"


def _period_card(label: str, interval: Period) -> str:
    marks = "".join(
        '<i class="recorded"></i>' if day in interval.observed else "<i></i>"
        for day in range(interval.days)
    )
    value = format_value(interval.kpis["spend"], METRICS["spend"]) if interval.kpis else "Sin datos"
    return (
        f'<section><h3>{label}</h3><p>{_dates(interval)}</p>'
        f'<div><strong>{value}</strong><span>Inversión</span></div>'
        f'<div class="period-strip" aria-hidden="true">{marks}</div>'
        f'<p>{len(interval.observed)} de {interval.days} días con registros</p></section>'
    )


def _period_controls(data: pd.DataFrame) -> tuple[Dimension | None, str | None, int]:
    scope = st.selectbox(
        "Analizar", ("Todo el CSV", "Canal", "Campaña"), key=filter_key("period_scope"), persist_state="session",
    )
    dimension: Dimension | None = None
    name = None
    if scope in ("Canal", "Campaña"):
        dimension = "channel" if scope == "Canal" else "campaign"
        name = st.selectbox(
            scope, sorted(data[dimension].unique()), key=filter_key(f"period_{dimension}"), persist_state="session",
        )
    days = st.selectbox(
        "Duración de cada periodo", (7, 30, 90), index=1, key=filter_key("period_days"),
        format_func=lambda value: f"{value} días", persist_state="session",
    )
    return dimension, name, days


def _period_report(
    data: pd.DataFrame, dimension: Dimension | None, name: str | None, days: int,
) -> Report | None:
    result = compare_periods(data, days, dimension, name)
    if result is None:
        span = (data["date"].max().date() - data["date"].min().date()).days + 1
        history = quantity(span, "día natural", "días naturales")
        action = "Prueba con 7 días." if span >= 14 else "Carga un archivo con al menos 14 días de historial."
        st.info(f"El CSV abarca {history}. Dos periodos de {days} días requieren {2 * days}. {action}")
        return None
    a, b = result.previous, result.current
    st.html(
        '<div class="period-pair">'
        f'{_period_card("A · Anterior", a)}{_period_card("B · Actual", b)}</div>'
    )
    if a.kpis is None or b.kpis is None:
        st.info("Faltan registros en al menos un periodo. Cambia de grupo o amplía la duración.")
        return None
    scope = "Todo el CSV" if dimension is None else f"{'Canal' if dimension == 'channel' else 'Campaña'} · {name}"
    coverage = f"Cada periodo tiene datos en {len(a.observed)} de {days} días. Coinciden las posiciones de los días observados."
    if result.comparable:
        show_note(
            "Cada marca alta representa un día con registros. Las posiciones coinciden en los dos periodos. "
            "B termina en la última fecha del CSV."
        )
        if result.changed_days:
            unit = "día con datos" if len(a.observed) == 1 else "días con datos"
            notice = (
                f"En {result.changed_days} de {len(a.observed)} {unit} cambian las combinaciones "
                "de campaña y canal. Las diferencias pueden reflejar ese cambio de composición."
            )
            coverage += " " + notice
            st.warning(notice)
    else:
        why = "Los días con datos ocupan posiciones distintas. Se muestran los valores observados sin calcular diferencias."
        coverage = f"A tiene datos en {len(a.observed)} de {days} días y B en {len(b.observed)} de {days}. {why}"
        st.info(why)
    return Report(
        title=f"Comparación de periodos · {scope}",
        period=f"A · {_dates(a)}   /   B · {_dates(b)}",
        coverage=coverage, a=a.kpis, label_a="Anterior", b=b.kpis, label_b="Actual",
        comparable=result.comparable, file_tag=f"periodos-{days}d",
    )


def _group_report(
    data: pd.DataFrame, dimension: Dimension, a: str, b: str, window: str,
) -> Report | None:
    if not a or not b or window not in WINDOWS:
        st.warning("Vuelve a elegir los grupos y el periodo de comparación.")
        return None
    if a == b:
        st.info("Elige dos grupos diferentes para comparar sus resultados.")
        return None
    result = compare_groups(data, dimension, a, b, WINDOWS[window])
    day_label = "día en común" if result.common_days == 1 else "días en común"
    span = "día natural" if result.calendar_days == 1 else "días naturales"
    st.html(
        '<div class="coverage">'
        f'<strong>{format_value(result.common_days)} {day_label}</strong>'
        f'<span>{format_value(result.start)} – {format_value(result.end)}</span>'
        f'<span>{format_value(result.calendar_days)} {span}</span>'
        f'<span>Solo A · {format_value(result.only_a)}</span><span>Solo B · {format_value(result.only_b)}</span>'
        '</div>'
    )
    if result.a is None or result.b is None:
        st.info("No hay fechas con registros de ambos grupos. Amplía el periodo o cambia la selección.")
        return None
    show_note(
        "Se comparan las fechas compartidas hasta el último día del CSV. "
        "Las barras tienen la misma escala dentro de cada fila."
    )
    grouping = "campanas" if dimension == "campaign" else "canales"
    duration = f"{WINDOWS[window]}d" if WINDOWS[window] else "total"
    return Report(
        file_tag=f"{grouping}-{duration}",
        title="Comparación de campañas" if dimension == "campaign" else "Comparación de canales",
        period=f"{format_value(result.start)} – {format_value(result.end)}",
        coverage=(
            f"{result.common_days} {day_label} de {result.calendar_days} {span}. "
            f"Se excluyen las fechas exclusivas de A ({result.only_a}) y B ({result.only_b})."
        ),
        a=result.a, label_a=a, b=result.b, label_b=b,
    )


def show_comparison(data: pd.DataFrame) -> Report | None:
    with st.container(key="compare_filters"), st.container(
        key="compare_controls", horizontal=True, vertical_alignment="bottom", gap="medium",
    ):
        kind = st.segmented_control(
            "Comparar por", ("Canales", "Campañas", "Periodos"), default="Canales", required=True,
            key=filter_key("compare_kind"), on_change=_reset_pair, persist_state="session", wrap=True,
        )
        if kind == "Periodos":
            options = _period_controls(data)
        else:
            dimension: Dimension = "campaign" if kind == "Campañas" else "channel"
            names = (data.groupby(dimension, sort=True)["spend"].sum()
                     .sort_values(ascending=False, kind="stable").index.tolist())
            if len(names) < 2:
                st.info("Se necesitan dos grupos distintos. Cambia la dimensión o carga un CSV con más grupos.")
                return None
            a = st.selectbox("Grupo A", names, key=_picker_key("a"), persist_state="session")
            b = st.selectbox("Grupo B", names, index=1, key=_picker_key("b"), persist_state="session")
            window = st.selectbox("Periodo", list(WINDOWS), key=filter_key("compare_window"), persist_state="session")
            if a not in names or b not in names:
                st.warning("Vuelve a elegir los grupos de comparación.")
                return None

    if kind == "Periodos":
        report = _period_report(data, *options)
    else:
        report = _group_report(data, dimension, a, b, window)
    if report:
        _table(report)
    return report
