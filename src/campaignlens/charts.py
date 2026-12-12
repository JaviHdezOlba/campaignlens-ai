"""Small set of transparent deterministic dashboard charts."""

from __future__ import annotations

from datetime import date
from html import escape

import pandas as pd
import plotly.graph_objects as go

from campaignlens.presentation import METRICS, ResultView, format_value, is_numeric, result_label

_INDIGO = "#3454C5"
_TEAL = "#087E74"
_GRID = "#DCE4EF"
_AXIS = "#A6B6CE"
_HOVER = "%{customdata[0]}<br><b>%{customdata[1]}</b><extra></extra>"
_MONTH_HOVER = "%{customdata[0]}<br><b>%{customdata[1]}</b><br>%{customdata[2]}<extra></extra>"


def _style_chart(figure: go.Figure) -> go.Figure:
    figure.update_layout(
        template="plotly_white", separators=",.", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FFFFFF",
        margin={"l": 8, "r": 8, "b": 8, "t": 10}, showlegend=False,
        font={"family": "system-ui, sans-serif", "color": "#526177", "size": 12},
        hoverlabel={"bgcolor": "#111F39", "bordercolor": "#111F39", "align": "left",
                    "font": {"color": "#FFFFFF", "size": 13}},
    )
    figure.update_xaxes(
        automargin=True, gridcolor=_GRID, griddash="dot", zerolinecolor=_AXIS, nticks=5,
        ticklabelstandoff=6, ticks="", title_font_color="#33465F",
    )
    figure.update_yaxes(
        automargin=True, gridcolor=_GRID, griddash="dot", zerolinecolor=_AXIS, nticks=5,
        ticklabelstandoff=6, ticks="", title_font_color="#33465F",
    )
    return figure


def _spend_hover(dimensions, values):
    return [[escape(format_value(dimension)), format_value(value, METRICS["spend"])]
            for dimension, value in zip(dimensions, values)]


def _monthly_spend_chart(frame: pd.DataFrame) -> go.Figure:
    months = frame["date"].dt.to_period("M")
    grouped = frame.groupby(months, sort=True).agg(spend=("spend", "sum"), observed=("date", "nunique"))
    start, end = frame["date"].min(), frame["date"].max()
    partial = tuple(start > month.start_time or end < month.end_time.normalize() for month in grouped.index)
    hover = [
        [
            f'{month.strftime("%m/%Y")}{" · mes parcial" if flag else ""}',
            format_value(row.spend, METRICS["spend"]),
            f"{row.observed} de {month.days_in_month} días con registros",
        ]
        for month, row, flag in zip(grouped.index, grouped.itertuples(), partial)
    ]
    figure = go.Figure(go.Bar(
        x=grouped.index.to_timestamp(), y=grouped["spend"],
        marker={
            "color": ["#E8EDFF" if flag else _INDIGO for flag in partial],
            "line": {"color": _INDIGO, "width": 1},
            "pattern": {"shape": ["/" if flag else "" for flag in partial], "fgcolor": _INDIGO},
        },
        text=["Parcial" if flag else "" for flag in partial], textposition="outside",
        constraintext="none", cliponaxis=False,
        textfont={"size": 11, "color": "#33465F"}, customdata=hover, hovertemplate=_MONTH_HOVER,
    ))
    figure.update_layout(
        bargap=0.28, barcornerradius=3,
        xaxis={"type": "date", "tickformat": "%m/%y", "showgrid": False},
        yaxis={"rangemode": "tozero", "tickformat": ",.0f"},
    )
    return _style_chart(figure)


def spend_over_time(frame: pd.DataFrame, *, monthly: bool = False) -> go.Figure:
    if monthly:
        return _monthly_spend_chart(frame)
    daily = frame.groupby("date", as_index=False, sort=True)["spend"].sum()
    figure = go.Figure(go.Scatter(
        x=daily["date"], y=daily["spend"], mode="lines+markers",
        line={"color": _INDIGO, "width": 2, "shape": "linear"}, marker={"size": 3},
        fill="tozeroy", fillcolor="rgba(52,84,197,0.06)",
        customdata=_spend_hover(daily["date"], daily["spend"]), hovertemplate=_HOVER,
    ))
    figure.update_layout(
        xaxis={"type": "date", "tickformat": "%d/%m", "showgrid": False, "tickangle": 0},
        yaxis={"rangemode": "tozero", "tickformat": ",.0f"},
    )
    return _style_chart(figure)


def spend_by_channel(frame: pd.DataFrame) -> go.Figure:
    channels = (frame.groupby("channel", as_index=False)["spend"].sum()
                .sort_values(["spend", "channel"], ascending=[False, True]))
    names = [escape(str(name)) for name in channels["channel"]]
    tick_labels = [escape(name if len(name) <= 16 else name[:15] + "…")
                   for name in channels["channel"]]
    hover = _spend_hover(channels["channel"], channels["spend"])
    # Keep labels legible without suppressing any channels or changing their values.
    peak = channels["spend"].max()
    labels = [value for _, value in hover] if len(channels) <= 10 else None
    positions = ["inside" if value and value >= 0.4 * peak else "outside" for value in channels["spend"]]
    figure = go.Figure(go.Bar(
        x=channels["spend"], y=names, orientation="h", marker_color=_TEAL,
        text=labels, textposition=positions if labels else "none", cliponaxis=False,
        insidetextanchor="end", insidetextfont={"color": "#FFFFFF", "size": 12},
        outsidetextfont={"color": "#111F39", "size": 12},
        customdata=hover, hovertemplate=_HOVER,
    ))
    figure.update_layout(
        bargap=0.40, barcornerradius=4, uniformtext={"minsize": 10, "mode": "hide"},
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
        figure = go.Figure(go.Scatter(
            x=x_values, y=y_values, mode="lines+markers", connectgaps=False,
            line={"color": _INDIGO, "width": 2}, marker={"size": 5},
            customdata=hover, hovertemplate=_HOVER,
        ))
        x_axis = {"title": x_label, "type": "date", "showgrid": False}
        if dimension and dimension.kind in {"month", "year"}:
            x_axis["tickformat"] = "%m/%Y" if dimension.kind == "month" else "%Y"
        figure.update_layout(xaxis=x_axis, yaxis=axis)
    else:
        figure = go.Figure(go.Bar(
            x=y_values, y=x_values, orientation="h", marker_color=_TEAL,
            customdata=hover, hovertemplate=_HOVER,
        ))
        figure.update_layout(
            xaxis={**axis, "rangemode": "tozero"},
            yaxis={
                "title": x_label, "type": "category", "categoryorder": "array",
                "categoryarray": x_values, "autorange": "reversed", "showgrid": False,
            },
            height=max(300, 30 * len(points) + 70),
        )
    return _style_chart(figure)
