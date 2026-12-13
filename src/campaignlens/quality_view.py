"""Calendar, diagnostics and original record references for one CSV selection."""

from __future__ import annotations

from calendar import monthrange
from datetime import date
from html import escape
from typing import Literal

import pandas as pd
import streamlit as st

from campaignlens.periods import WINDOWS, window_bounds
from campaignlens.presentation import METRICS, format_value, source_table
from campaignlens.quality import QualityReport, inspect_quality
from campaignlens.workspace import filter_key, show_note

_PAGE_SIZE = 200
_MONTHS = ("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")
_MARKS = {"observed": "En la selección", "elsewhere": "Solo en otros grupos", "absent": "Sin registros en el CSV"}


def _page_key() -> str:
    return f"quality_page_{st.session_state.get('quality_page_revision', 0)}"


def _first_page() -> None:
    st.session_state.pop(_page_key(), None)
    st.session_state["quality_page_revision"] = st.session_state.get("quality_page_revision", 0) + 1


def reset_quality() -> None:
    _first_page()
    for key in ("quality_scope", "quality_channel", "quality_campaign", "quality_window", "quality_year"):
        st.session_state.pop(filter_key(key), None)


def _calendar(report: QualityReport, year: int) -> tuple[str, pd.DataFrame]:
    """Build at most one calendar year, even when the file spans centuries."""
    rows, detail, tiles = [], [], []
    ticks = "".join(
        f'<th scope="col" aria-label="Día {n}">{n if n in (1, 5, 10, 15, 20, 25, 31) else ""}</th>'
        for n in range(1, 32)
    )
    for month, label in enumerate(_MONTHS, 1):
        if not (report.start.year, report.start.month) <= (year, month) <= (report.end.year, report.end.month):
            continue
        cells = []
        last = monthrange(year, month)[1]
        for n in range(1, 32):
            day = date(year, month, n) if n <= last else None
            if day is None or day < report.start or day > report.end:
                cells.append('<td aria-hidden="true"></td>')
                continue
            count = report.daily_rows.get(day, 0)
            state = "observed" if count else "elsewhere" if day in report.file_dates else "absent"
            text = _MARKS[state]
            stamp = format_value(day)
            info = f"{stamp} · {text}"
            if count:
                info += f" · {format_value(count)} " + ("registro" if count == 1 else "registros")
            cells.append(f'<td title="{info}" aria-label="{info}"><i class="{state}"></i></td>')
            detail.append((stamp, text, count))
            if report.calendar_days <= 10:
                value = f"{format_value(count)} " + ("fila" if count == 1 else "filas") if count else "—"
                tiles.append(
                    f'<li aria-label="{info}" title="{info}"><time datetime="{day.isoformat()}">'
                    f'{day.day:02d} {label.lower()}</time><i class="{state}"></i><span>{value}</span></li>'
                )
        rows.append(f'<tr><th scope="row">{label}</th>{"".join(cells)}</tr>')
    table = (
        f'<table class="qc-calendar" aria-label="Presencia de registros por día de {year}">'
        f'<thead><tr><th scope="col">Mes</th>{ticks}</tr></thead><tbody>{"".join(rows)}</tbody></table>'
    )
    if tiles:
        table = f'<ul class="qc-days">{"".join(tiles)}</ul>'
    return table, pd.DataFrame(detail, columns=["Fecha", "Presencia", "Filas de la selección"])


def _coverage(report: QualityReport, year: int, name: str | None) -> None:
    calendar, detail = _calendar(report, year)
    counts = (len(report.daily_rows), report.only_elsewhere, report.without_records)
    legend = "".join(
        f'<div><dt><i class="{kind}" aria-hidden="true"></i>{text}</dt><dd>{format_value(count)}</dd></div>'
        for (kind, text), count in zip(_MARKS.items(), counts, strict=True)
    )
    selection = escape(name if name is not None else "Todo el CSV")
    unit = "día" if report.calendar_days == 1 else "días"
    records = "registro" if report.rows == 1 else "registros"
    st.html(
        '<section class="qc-coverage" aria-label="Cobertura temporal">'
        '<div class="qc-summary"><h2>Cobertura temporal</h2>'
        f'<p class="qc-total"><strong>{format_value(len(report.daily_rows))}</strong>'
        f' de {format_value(report.calendar_days)} {unit}</p>'
        f'<p class="qc-period">{format_value(report.start)} – {format_value(report.end)}</p>'
        f'<dl>{legend}</dl></div>'
        '<div class="qc-matrix">'
        f'<div class="qc-caption"><h3>Calendario · {year}</h3>'
        f'<span>{selection} · {format_value(report.rows)} {records}</span></div>'
        f'{calendar}</div></section>'
    )
    show_note(
        "Un día con actividad cero cuenta si tiene registros. Los días sin filas pueden deberse "
        "a la frecuencia de exportación y se dejan sin imputar."
    )
    with st.expander(f"Detalle diario de {year}", icon=":material/calendar_month:"):
        st.dataframe(
            detail, key="quality_daily", hide_index=True, height="auto",
            alt="Estado y número de registros de la selección para cada día del calendario visible.",
        )


def _checks(report: QualityReport) -> None:
    if not report.rows:
        st.info("Este grupo no tiene registros en el periodo. Amplía la ventana o elige otro grupo.")
        return

    cards = (
        ("Filas repetidas", report.repeats, "Copias posteriores a la primera fila con los mismos nueve valores."),
        ("Avisos de medición", report.measurement_rows,
         "Filas con más clics que impresiones o más conversiones que leads."),
        ("Indicadores N/D", len(report.undefined), "Ratios que no se pueden calcular con los totales de la selección."),
    )
    tiles = "".join(
        f'<div class="qc-check{" qc-review" if count else ""}"><dt>{title}</dt>'
        f'<dd><strong>{format_value(count)}</strong><span>{note}</span></dd></div>'
        for title, count, note in cards
    )
    st.html(f'<dl class="qc-checks">{tiles}</dl>')

    if report.undefined:
        labels = ", ".join(METRICS[k].label for k in report.undefined)
        reasons = []
        if report.zero_bases:
            reasons.append("La selección suma cero en " + ", ".join(METRICS[k].label.lower() for k in report.zero_bases) + ".")
        reasons.append("Un denominador cero o un resultado no finito se muestra como N/D.")
        st.info(" ".join(reasons), title=labels)

    if not report.findings.empty:
        st.subheader("Registros para revisar")
        show_note(
            "El número de registro empieza en 1 después de la cabecera del CSV. "
            "Una fila puede tener varios avisos. Revisa la atribución y las columnas adicionales "
            "del archivo original antes de decidir si hay duplicados. Se conservan todas las filas."
        )
        records = report.findings
        if len(records) > _PAGE_SIZE:
            pages = (len(records) + _PAGE_SIZE - 1) // _PAGE_SIZE
            page = st.number_input(
                "Página de registros", min_value=1, max_value=pages, step=1,
                key=_page_key(), width=190,
            )
            show_note(
                f"{format_value(len(records))} registros en {format_value(pages)} páginas de hasta {_PAGE_SIZE} filas. "
                "La búsqueda y la descarga de la tabla se limitan a la página visible."
            )
            records = records.iloc[(page - 1) * _PAGE_SIZE:page * _PAGE_SIZE]
        records = records.copy()
        for flag, numerator, base in (
            ("over_clicks", "clicks", "impressions"), ("over_conversions", "conversions", "leads"),
        ):
            records[flag] = [
                f"{format_value(int(a))} > {format_value(int(b))}" if flagged else "—"
                for flagged, a, b in zip(records[flag], records[numerator], records[base], strict=True)
            ]
        labels = {
            "record": "Registro", "matches": "Coincide con", "over_clicks": "Clics > impresiones",
            "over_conversions": "Conversiones > leads", "date": "Fecha", "campaign": "Campaña", "channel": "Canal",
            **{k: METRICS[k].label for k in ("impressions", "clicks", "leads", "conversions", "spend", "revenue")},
        }
        st.dataframe(
            source_table(records)[list(labels)].rename(columns=labels), key="quality_records",
            hide_index=True, placeholder="—", column_config={"Fecha": st.column_config.DateColumn(format="DD/MM/YYYY")},
            alt="Filas señaladas, primera coincidencia y comprobaciones de medición por registro.",
        )


def show_quality(data: pd.DataFrame) -> None:
    with st.container(key="quality_controls", horizontal=True, vertical_alignment="bottom", gap="medium"):
        scope = st.segmented_control(
            "Revisar", ("Todo el CSV", "Canal", "Campaña"), default="Todo el CSV", required=True,
            key=filter_key("quality_scope"), persist_state="session", wrap=True, on_change=_first_page,
        )
        dimension: Literal["campaign", "channel"] | None = None
        name = None
        if scope in ("Canal", "Campaña"):
            dimension = "channel" if scope == "Canal" else "campaign"
            groups = sorted(str(value) for value in data[dimension].unique())
            name = st.selectbox(
                scope, groups,
                key=filter_key(f"quality_{dimension}"), persist_state="session", on_change=_first_page,
            )
        window = st.selectbox(
            "Periodo", list(WINDOWS), key=filter_key("quality_window"),
            persist_state="session", width=220, on_change=_first_page,
        )
        if window not in WINDOWS or (dimension and not name):
            st.warning("Vuelve a elegir el grupo y el periodo.")
            return
        start, end = window_bounds(data, WINDOWS[window])
        year = end.year
        if start.year != end.year:
            years = list(range(end.year, start.year - 1, -1))
            if st.session_state.get(filter_key("quality_year"), end.year) not in years:
                st.session_state.pop(filter_key("quality_year"), None)
            year = st.selectbox(
                "Año del calendario", years, key=filter_key("quality_year"), persist_state="session", width=180,
                help="Cambia el calendario y su detalle diario. Los totales cubren todo el periodo seleccionado.",
            ) or end.year
    report = inspect_quality(data, dimension, name, WINDOWS[window])
    _coverage(report, year, name)
    _checks(report)
