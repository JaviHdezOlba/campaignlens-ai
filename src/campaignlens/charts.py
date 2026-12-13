"""Small set of transparent deterministic dashboard charts."""

from __future__ import annotations

from datetime import date, datetime
from html import escape

import pandas as pd
import plotly.graph_objects as go

from campaignlens.presentation import METRICS, ResultView, format_value, is_numeric, result_label

CHANNEL_LIMIT = 10
_AQUA = "#53E6D1"
_LILAC = "#A699FF"
_GRID = "#2A3A54"
_AXIS = "#40516B"
_HOVER = "%{customdata[0]}<br><b>%{customdata[1]}</b><extra></extra>"
_MONTH_HOVER = "%{customdata[0]}<br><b>%{customdata[1]}</b><br>%{customdata[2]}<extra></extra>"


def _style_chart(figure: go.Figure) -> go.Figure:
    figure.update_layout(
        template="plotly_dark", separators=",.", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin={"l": 8, "r": 8, "b": 8, "t": 10}, showlegend=False,
        font={"family": "system-ui, sans-serif", "color": "#B6C5DE", "size": 12},
        hoverlabel={"bgcolor": "#111D34", "bordercolor": "#586D8C", "align": "left",
                    "font": {"color": "#FFFFFF", "size": 13}},
    )
    figure.update_xaxes(
        automargin=True, gridcolor=_GRID, griddash="dot", zerolinecolor=_AXIS, nticks=5,
        ticklabelstandoff=6, ticks="", title_font_color="#D3E3FA",
    )
    figure.update_yaxes(
        automargin=True, gridcolor=_GRID, griddash="dot", zerolinecolor=_AXIS, nticks=5,
        ticklabelstandoff=6, ticks="", title_font_color="#D3E3FA",
    )
    return figure


def _spend_hover(dimensions, values):
    return [[escape(format_value(dimension)), format_value(value, METRICS["spend"])]
            for dimension, value in zip(dimensions, values)]


def _monthly_spend_chart(frame: pd.DataFrame) -> go.Figure:
    months = frame["date"].dt.to_period("M")
    grouped = frame.groupby(months, sort=True).agg(spend=("spend", "sum"), observed=("date", "nunique"))
    periods = pd.PeriodIndex(grouped.index, freq="M")
    start, end = frame["date"].min(), frame["date"].max()
    partial = tuple(start > month.start_time or end < month.end_time.normalize() for month in periods)
    hover = [
        [
            f'{month.strftime("%m/%Y")}{" · mes parcial" if flag else ""}',
            format_value(spend, METRICS["spend"]),
            f"{observed} de {month.days_in_month} días con registros",
        ]
        for month, spend, observed, flag in zip(periods, grouped["spend"], grouped["observed"], partial)
    ]
    figure = go.Figure(go.Bar(
        x=periods.to_timestamp(), y=grouped["spend"], width=21 * 86_400_000,
        marker={
            "color": ["#123F49" if flag else _AQUA for flag in partial],
            "line": {"color": _AQUA, "width": 1},
            "pattern": {"shape": ["/" if flag else "" for flag in partial], "fgcolor": _AQUA},
        },
        text=["Parcial" if flag else "" for flag in partial], textposition="outside",
        constraintext="none", cliponaxis=False,
        textfont={"size": 11, "color": "#D3E3FA"}, customdata=hover, hovertemplate=_MONTH_HOVER,
    ))
    figure.update_layout(
        bargap=0.28, barcornerradius=3,
        xaxis={"type": "date", "tickformat": "%m/%Y", "showgrid": False, "tickmode": "array",
               "tickvals": _date_ticks(periods.to_timestamp().date, 4)},
        yaxis={"rangemode": "tozero", "tickformat": ",.0f"},
    )
    return _style_chart(figure)


def _date_ticks(dates, limit: int) -> list:
    """Label actual dates, including the endpoints, without repeated intraday ticks."""
    if len(dates) < 3:
        return list(dates)
    # Nearby observations can be a pixel apart in an otherwise sparse series.
    gap = (dates[-1] - dates[0]) / (limit - 1)
    ticks = [dates[0]]
    for stamp in dates[1:-1]:
        if stamp - ticks[-1] >= gap and dates[-1] - stamp >= gap * 0.65:
            ticks.append(stamp)
    return [*ticks, dates[-1]]


def _regular_steps(values, kind: str = "date") -> bool:
    """Monthly and coarser series need calendar steps, not elapsed seconds."""
    dates = [value.date() if isinstance(value, datetime) else value for value in values]
    if len(dates) < 2:
        return False
    if kind in {"month", "quarter", "year"}:
        step = {"month": 1, "quarter": 3, "year": 12}[kind]
        months = [d.year * 12 + d.month for d in dates]
        return all(b - a == step for a, b in zip(months, months[1:]))
    gaps = {(b - a).days for a, b in zip(dates, dates[1:])}
    return gaps == {1} or (len(dates) >= 3 and len(gaps) == 1 and 0 not in gaps)


def spend_over_time(frame: pd.DataFrame, *, monthly: bool = False) -> go.Figure:
    if monthly:
        return _monthly_spend_chart(frame)
    daily = frame.groupby("date", as_index=False, sort=True)["spend"].sum()
    dates = daily["date"].dt.date.to_list()
    regular = _regular_steps(dates)
    multi_year = dates[0].year != dates[-1].year
    figure = go.Figure(go.Scatter(
        x=daily["date"], y=daily["spend"], mode="lines+markers" if regular else "markers",
        line={"color": _AQUA, "width": 2, "shape": "linear"}, marker={"size": 5 if len(daily) < 60 else 3},
        fill="tozeroy" if regular else "none", fillcolor="rgba(83,230,209,0.10)",
        customdata=_spend_hover(daily["date"], daily["spend"]), hovertemplate=_HOVER,
    ))
    figure.update_layout(
        xaxis={"type": "date", "tickformat": "%d/%m/%Y" if multi_year else "%d/%m",
               "showgrid": False, "tickangle": 0, "tickmode": "array",
               "tickvals": _date_ticks(dates, 3 if multi_year else 5)},
        yaxis={"rangemode": "tozero", "tickformat": ",.0f"},
    )
    figure = _style_chart(figure)
    figure.update_xaxes(ticklabeloverflow="allow")
    figure.update_layout(margin_r=38 if multi_year else 22)
    return figure


def channel_totals(frame: pd.DataFrame) -> pd.DataFrame:
    return (frame.groupby("channel", as_index=False)["spend"].sum()
            .sort_values(["spend", "channel"], ascending=[False, True]))


def spend_by_channel(frame: pd.DataFrame) -> go.Figure:
    return channel_chart(channel_totals(frame))


def channel_chart(totals: pd.DataFrame) -> go.Figure:
    channels = totals.head(CHANNEL_LIMIT)
    names = [escape(str(name)) for name in channels["channel"]]
    tick_labels = [escape(name if len(name) <= 16 else name[:15] + "…")
                   for name in channels["channel"]]
    if len(set(tick_labels)) != len(tick_labels):
        tick_labels = [f"{i} · {name}" for i, name in enumerate(tick_labels, 1)]
    hover = _spend_hover(channels["channel"], channels["spend"])
    peak = channels["spend"].max()
    labels = [value for _, value in hover]
    positions = ["inside" if value and value >= 0.4 * peak else "outside" for value in channels["spend"]]
    figure = go.Figure(go.Bar(
        x=channels["spend"], y=names, orientation="h", marker_color=_LILAC,
        text=labels, textposition=positions, cliponaxis=False,
        insidetextanchor="end", insidetextfont={"color": "#0A1020", "size": 12},
        outsidetextfont={"color": "#E4EAFF", "size": 12},
        customdata=hover, hovertemplate=_HOVER,
    ))
    figure.update_layout(
        bargap=0.49, barcornerradius=5, uniformtext={"minsize": 10, "mode": "hide"},
        xaxis={"rangemode": "tozero", "tickformat": ",.0f"},
        yaxis={"type": "category", "categoryorder": "array", "categoryarray": names,
               "autorange": "reversed", "tickmode": "array", "tickvals": names,
               "ticktext": tick_labels, "showgrid": False},
    )
    return _style_chart(figure)


def result_chart(view: ResultView) -> go.Figure | None:
    """Plot an unambiguous pair of dimension and value columns."""
    result = view.result
    if result.status != "success" or len(result.columns) != 2 or len(result.rows) < 2:
        return None

    left, right = zip(*result.rows)
    if all(isinstance(value, (str, date)) for value in left):
        x_index, y_index = 0, 1
        dimensions, values = left, right
    elif all(isinstance(value, (str, date)) for value in right):
        x_index, y_index = 1, 0
        dimensions, values = right, left
    else:
        return None

    if len(set(dimensions)) != len(dimensions) or len({type(value) for value in dimensions}) != 1:
        return None
    defined = tuple(value for value in values if value is not None)
    if len(defined) < 2 or not all(is_numeric(value) for value in defined):
        return None
    if any(type(value) is int and abs(value) >= 2**53 for value in defined):
        return None

    temporal = isinstance(dimensions[0], date)
    if not temporal and len(dimensions) > 30:
        return None
    points = list(zip(dimensions, values))
    if temporal:
        points.sort(key=lambda point: point[0])
    elif view.query is None or view.query.args.get("order") is None:
        points.sort(key=lambda point: (point[1] is None, -(point[1] or 0), point[0]))
    x_values, y_values = zip(*points)

    dimension, measure = view.measures[x_index], view.measures[y_index]
    x_label = escape(result_label(view, x_index) or result.columns[x_index])
    if x_values != dimensions:
        x_label += " (orden cronológico)" if temporal else " (por valor descendente)"
    axis = {"title": escape(result_label(view, y_index) or result.columns[y_index])}
    if measure and measure.kind == "fraction":
        axis["tickformat"] = ".1%"
    elif measure and measure.kind == "money":
        axis["tickformat"] = ",~f"
    hover = [
        [escape(format_value(x, dimension)), format_value(y, measure)] for x, y in points
    ]
    if temporal:
        regular = _regular_steps(x_values, dimension.kind if dimension else "date")
        figure = go.Figure(go.Scatter(
            x=x_values, y=y_values, mode="lines+markers" if regular else "markers", connectgaps=False,
            line={"color": _AQUA, "width": 2}, marker={"size": 5},
            customdata=hover, hovertemplate=_HOVER,
        ))
        x_axis = {"title": x_label, "type": "date", "showgrid": False, "tickmode": "array",
                  "tickvals": _date_ticks(x_values, 4), "tickformat": "%d/%m/%Y"}
        if dimension and dimension.kind in {"month", "year"}:
            x_axis["tickformat"] = "%m/%Y" if dimension.kind == "month" else "%Y"
        figure.update_layout(xaxis=x_axis, yaxis=axis)
    else:
        categories = tuple(escape(str(value)) for value in x_values)
        figure = go.Figure(go.Bar(
            x=y_values, y=categories, orientation="h", marker_color=_LILAC,
            customdata=hover, hovertemplate=_HOVER,
        ))
        figure.update_layout(
            xaxis={**axis, "rangemode": "tozero"},
            yaxis={
                "title": x_label, "type": "category", "categoryorder": "array",
                "categoryarray": categories, "autorange": "reversed", "showgrid": False,
            },
            height=max(300, 30 * len(points) + 70),
        )
    return _style_chart(figure)
