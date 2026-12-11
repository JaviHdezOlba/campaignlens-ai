"""Small set of transparent deterministic dashboard charts."""

from __future__ import annotations

from datetime import date
from html import escape

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from campaignlens.presentation import ResultView, format_value, is_numeric

_ACCENT = "#155E75"


def spend_over_time(frame: pd.DataFrame) -> go.Figure:
    daily = frame.groupby("date", as_index=False, sort=True)["spend"].sum()
    return px.line(daily, x="date", y="spend", markers=True,
                   labels={"date": "Fecha", "spend": "Inversión (€)"})


def spend_by_channel(frame: pd.DataFrame) -> go.Figure:
    channels = (frame.groupby("channel", as_index=False)["spend"].sum()
                .sort_values("spend", ascending=False))
    return px.bar(channels, x="channel", y="spend",
                  labels={"channel": "Canal", "spend": "Inversión (€)"})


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
    else:
        points.sort(key=lambda point: (point[1] is None, -(point[1] or 0), point[0]))
    x_values, y_values = zip(*points)

    dimension, measure = view.measures[x_index], view.measures[y_index]
    x_label = escape(dimension.label if dimension else result.columns[x_index])
    y_label = escape(measure.label if measure else result.columns[y_index])
    unit = f" ({measure.unit})" if measure and measure.unit else ""
    axis = {"title": y_label + unit}
    if measure and measure.kind == "fraction":
        axis["tickformat"] = ".1%"
    hover = [
        [escape(format_value(x, dimension)), format_value(y, measure)] for x, y in points
    ]
    template = "%{customdata[0]}<br>%{customdata[1]}<extra></extra>"
    if temporal:
        figure = go.Figure(go.Scatter(
            x=x_values, y=y_values, mode="lines+markers", connectgaps=False,
            line_color=_ACCENT, customdata=hover, hovertemplate=template,
        ))
        x_axis = {"title": x_label, "type": "date"}
        if dimension and dimension.kind in {"month", "year"}:
            x_axis["tickformat"] = "%m/%Y" if dimension.kind == "month" else "%Y"
        figure.update_layout(xaxis=x_axis, yaxis=axis)
    else:
        figure = go.Figure(go.Bar(
            x=y_values, y=x_values, orientation="h", marker_color=_ACCENT,
            customdata=hover, hovertemplate=template,
        ))
        figure.update_layout(
            xaxis={**axis, "rangemode": "tozero"},
            yaxis={
                "title": x_label, "type": "category", "categoryorder": "array",
                "categoryarray": x_values, "autorange": "reversed",
            },
            height=max(300, 30 * len(points) + 70),
        )
    figure.update_layout(separators=",.", margin={"l": 12, "r": 18, "b": 12, "t": 15})
    return figure
