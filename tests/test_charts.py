from __future__ import annotations

from campaignlens.charts import spend_by_channel, spend_over_time


def test_spend_by_channel_aggregates_correctly(minimal_frame):
    fig = spend_by_channel(minimal_frame)
    assert len(fig.data) == 1
    assert list(fig.data[0].x) == ["Search"]
    assert list(fig.data[0].y) == [250.0]


def test_spend_over_time_preserves_daily_totals(minimal_frame):
    fig = spend_over_time(minimal_frame)
    assert len(fig.data) == 1
    assert list(fig.data[0].y) == [200.0, 50.0]
