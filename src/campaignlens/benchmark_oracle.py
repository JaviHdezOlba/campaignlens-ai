"""Independent Pandas reference answers for the frozen benchmark."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import pandas as pd

RATIOS = {
    "ctr": ("clicks", "impressions"),
    "roas": ("revenue", "spend"),
    "cpc": ("spend", "clicks"),
    "cpl": ("spend", "leads"),
    "cpa": ("spend", "conversions"),
    "lead_to_conversion_rate": ("conversions", "leads"),
}
COUNTS = frozenset({"impressions", "clicks", "conversions", "row_count"})


@dataclass(frozen=True)
class Case:
    id: str
    question: str
    category: str
    known: bool = False
    metric: str | None = None
    dimension: str | None = None
    start: str | None = None
    end: str | None = None
    channel: str | None = None
    order: str | None = None
    reason: str | None = None

    @property
    def columns(self) -> tuple[str, ...]:
        if self.metric is None:
            return ()
        return (self.dimension, self.metric) if self.dimension else (self.metric,)


def load_reference_data(path: Path, expected_sha256: str) -> tuple[pd.DataFrame, bytes]:
    raw = path.read_bytes()
    canonical = raw.replace(b"\r\n", b"\n")
    if sha256(canonical).hexdigest() != expected_sha256:
        raise ValueError("El SHA-256 del CSV no coincide con el dataset congelado.")
    return pd.read_csv(BytesIO(canonical), parse_dates=["date"]), raw


def _number(value: object, metric: str) -> int | float | None:
    if pd.isna(value):
        return None
    return int(value) if metric in COUNTS else float(value)


def reference_rows(case: Case, frame: pd.DataFrame) -> tuple[tuple[object, ...], ...]:
    metric = case.metric
    if metric is None:
        return ()

    data = frame
    if case.start is not None:
        data = data.loc[data["date"] >= pd.Timestamp(case.start)]
    if case.end is not None:
        data = data.loc[data["date"] < pd.Timestamp(case.end)]
    if case.channel is not None:
        data = data.loc[data["channel"] == case.channel]
    if metric == "row_count":
        return ((len(data),),)
    if case.dimension is None:
        return ((_number(data[metric].sum(min_count=1), metric),),)

    key = case.dimension
    groups = data["date"].dt.to_period("M").dt.to_timestamp().dt.date.rename(key) if key == "month" else key
    grouped = data.groupby(groups, sort=True)
    if metric in RATIOS:
        numerator, denominator = RATIOS[metric]
        totals = grouped[[numerator, denominator]].sum(min_count=1)
        values = totals[numerator] / totals[denominator].where(totals[denominator] != 0)
    else:
        values = grouped[metric].sum(min_count=1)

    if case.order:
        ranked = values.rename(metric).reset_index().sort_values(
            [metric, key], ascending=[case.order == "top_asc", True], na_position="last",
        )
        if case.order.startswith("top_"):
            ranked = ranked.dropna(subset=[metric]).head(1)
        return tuple((label, _number(value, metric)) for label, value in ranked.itertuples(index=False, name=None))
    return tuple((label, _number(value, metric)) for label, value in values.items())
