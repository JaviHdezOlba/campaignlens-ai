from __future__ import annotations

import pandas as pd

from campaignlens.charts import spend_by_channel, spend_over_time


def test_spend_by_channel_aggregates_correctly(minimal_frame):
    fig = spend_by_channel(minimal_frame)
    assert len(fig.data) == 1
    assert list(fig.data[0].y) == ["Search"]
    assert list(fig.data[0].x) == [250.0]
    assert fig.data[0].orientation == "h"
    assert fig.layout.xaxis.rangemode == "tozero"
    assert fig.data[0].text == ("250,00 €",)


def test_spend_over_time_preserves_daily_totals(minimal_frame):
    fig = spend_over_time(minimal_frame)
    assert len(fig.data) == 1
    assert list(fig.data[0].y) == [200.0, 50.0]


def test_monthly_display_marks_boundary_months_and_preserves_every_observed_euro():
    frame = pd.DataFrame({
        "date": pd.to_datetime(["2026-01-02", "2026-02-04", "2026-02-04", "2026-04-10"]),
        "spend": [12.0, 8.0, 10.0, 20.0],
    })
    trace = spend_over_time(frame, monthly=True).data[0]
    assert pd.to_datetime(trace.x).month.tolist() == [1, 2, 4]
    assert list(trace.y) == [12, 18, 20] and sum(trace.y) == frame["spend"].sum()
    assert trace.text == ("Parcial", "", "Parcial")
    assert trace.marker.pattern.shape == ("/", "", "/")
    assert trace.customdata[1][2] == "1 de 28 días con registros"


def test_leap_month_uses_its_calendar_end_for_partial_status():
    frame = pd.DataFrame({"date": pd.to_datetime(["2024-02-01", "2024-02-29"]), "spend": [1.0, 3.0]})
    trace = spend_over_time(frame, monthly=True).data[0]
    assert trace.text == ("",)
    assert trace.customdata[0][2] == "2 de 29 días con registros"
