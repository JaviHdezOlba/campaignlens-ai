"""Small set of transparent deterministic dashboard charts."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def spend_over_time(frame: pd.DataFrame) -> go.Figure:
    daily = frame.groupby("date", as_index=False, sort=True)["spend"].sum()
    return px.line(daily, x="date", y="spend", markers=True,
                   labels={"date": "Fecha", "spend": "Inversión (€)"})


def spend_by_channel(frame: pd.DataFrame) -> go.Figure:
    channels = (frame.groupby("channel", as_index=False)["spend"].sum()
                .sort_values("spend", ascending=False))
    return px.bar(channels, x="channel", y="spend",
                  labels={"channel": "Canal", "spend": "Inversión (€)"})
