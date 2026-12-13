"""Descriptive comparisons between groups or successive calendar intervals."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

import pandas as pd

from campaignlens.metrics import calculate_kpis
from campaignlens.periods import window_bounds

Dimension = Literal["channel", "campaign"]
Kpis = dict[str, int | float | None]


@dataclass(frozen=True)
class Comparison:
    start: date
    end: date
    common_days: int
    only_a: int
    only_b: int
    a: Kpis | None
    b: Kpis | None

    @property
    def calendar_days(self) -> int:
        return (self.end - self.start).days + 1


def compare_groups(
    frame: pd.DataFrame, dimension: Dimension, a: str, b: str, days: int | None = None,
) -> Comparison:
    """Keep every observation on shared dates, with the window anchored to the CSV."""
    if dimension not in ("channel", "campaign") or a == b:
        raise ValueError("Selecciona dos grupos distintos de la misma dimensión.")
    start, end = window_bounds(frame, days)
    scope = frame.loc[frame["date"] >= pd.Timestamp(start)]
    left, right = (scope.loc[scope[dimension] == name] for name in (a, b))
    dates_a, dates_b = (pd.Index(group["date"].unique()) for group in (left, right))
    common = dates_a.intersection(dates_b)

    def totals(group: pd.DataFrame) -> Kpis | None:
        if common.empty:
            return None
        return calculate_kpis(group.loc[group["date"].isin(common)])

    return Comparison(
        start, end, len(common), len(dates_a) - len(common), len(dates_b) - len(common),
        totals(left), totals(right),
    )


@dataclass(frozen=True)
class Period:
    start: date
    end: date
    observed: frozenset[int]
    kpis: Kpis | None

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1


@dataclass(frozen=True)
class PeriodComparison:
    previous: Period
    current: Period
    changed_days: int | None

    @property
    def comparable(self) -> bool:
        """Equal counts alone don't imply equally spaced observations."""
        return bool(self.previous.observed) and self.previous.observed == self.current.observed


def compare_periods(
    frame: pd.DataFrame, days: int, dimension: Dimension | None = None, name: str | None = None,
) -> PeriodComparison | None:
    """Compare adjacent equal windows, anchored before filtering. Never shorten one side."""
    if days not in (7, 30, 90):
        raise ValueError("Elige 7, 30 o 90 días.")
    if dimension not in (None, "channel", "campaign") or (dimension is None) != (name is None):
        raise ValueError("Selecciona una dimensión y un grupo válidos.")
    first, end = window_bounds(frame, None)
    if (end - first).days + 1 < 2 * days:
        return None
    selection = frame if dimension is None else frame.loc[frame[dimension] == name]

    def period(last: date) -> tuple[Period, dict[int, set[tuple[str, str]]]]:
        start = last - timedelta(days=days - 1)
        rows = selection.loc[selection["date"].between(pd.Timestamp(start), pd.Timestamp(last))]
        # Compare the distinct campaign/channel pairs on each observed day.
        # Multiplicity affects totals, never the presence of a group.
        groups: dict[int, set[tuple[str, str]]] = {}
        pairs = rows[["date", "campaign", "channel"]].drop_duplicates()
        for stamp, campaign, channel in pairs.itertuples(index=False, name=None):
            index = (stamp.date() - start).days
            groups.setdefault(index, set()).add((campaign, channel))
        return Period(start, last, frozenset(groups), calculate_kpis(rows) if groups else None), groups

    previous, left = period(end - timedelta(days=days))
    current, right = period(end)
    changed = None
    if left and left.keys() == right.keys():
        changed = sum(left[day] != right[day] for day in left)
    return PeriodComparison(previous, current, changed)
