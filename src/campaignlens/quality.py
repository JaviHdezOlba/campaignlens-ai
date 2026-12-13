"""Read-only diagnostics on canonical campaign records."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

import pandas as pd

from campaignlens.data_loader import measurement_flags
from campaignlens.metrics import calculate_kpis
from campaignlens.periods import window_bounds
from campaignlens.schema import REQUIRED_COLUMNS


@dataclass(frozen=True)
class QualityReport:
    start: date
    end: date
    rows: int
    file_dates: frozenset[date]
    daily_rows: dict[date, int]
    findings: pd.DataFrame
    undefined: tuple[str, ...]
    zero_bases: tuple[str, ...]

    @property
    def calendar_days(self) -> int:
        return (self.end - self.start).days + 1

    @property
    def only_elsewhere(self) -> int:
        return len(self.file_dates) - len(self.daily_rows)

    @property
    def without_records(self) -> int:
        return self.calendar_days - len(self.file_dates)

    @property
    def repeats(self) -> int:
        return int(self.findings["matches"].notna().sum())

    @property
    def measurement_rows(self) -> int:
        return int((self.findings["over_clicks"] | self.findings["over_conversions"]).sum())


def _flagged_records(rows: pd.DataFrame) -> pd.DataFrame:
    # Numbers identify CSV records before filtering, with the header excluded.
    numbers = pd.Series(rows.index + 1, index=rows.index, dtype="Int64")
    keys = [rows[column] for column in REQUIRED_COLUMNS]
    first = numbers.groupby(keys, sort=False).transform("min")
    other = first.where(first != numbers)
    clicks, conversions = measurement_flags(rows)
    flagged = other.notna() | clicks | conversions
    return rows.loc[flagged].assign(
        record=numbers[flagged],
        matches=other[flagged],
        over_clicks=clicks[flagged],
        over_conversions=conversions[flagged],
    )


def inspect_quality(
    frame: pd.DataFrame,
    dimension: Literal["campaign", "channel"] | None = None,
    name: str | None = None,
    days: int | None = None,
) -> QualityReport:
    """Inspect one CSV slice. Group and window filters never modify the original data."""
    if dimension not in (None, "channel", "campaign") or (dimension is None) != (name is None):
        raise ValueError("Selecciona una dimensión y un grupo válidos.")
    start, end = window_bounds(frame, days)
    source = frame.reset_index(drop=True)
    scope = source.loc[source["date"] >= pd.Timestamp(start)]
    selected = scope if dimension is None else scope.loc[scope[dimension] == name]
    file_dates = frozenset(scope["date"].drop_duplicates().dt.date)
    daily_rows = selected["date"].dt.date.value_counts(sort=False).to_dict()
    totals = calculate_kpis(selected) if not selected.empty else {}
    undefined = tuple(key for key, value in totals.items() if value is None)
    bases = ("impressions", "clicks", "spend", "leads", "conversions")
    return QualityReport(
        start=start,
        end=end,
        rows=len(selected),
        file_dates=file_dates,
        daily_rows=daily_rows,
        findings=_flagged_records(selected),
        undefined=undefined,
        zero_bases=tuple(key for key in bases if totals.get(key) == 0),
    )
