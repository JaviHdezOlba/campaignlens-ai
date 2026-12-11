"""Deterministic campaign KPI calculations: ratios of sums, not means of ratios."""

from __future__ import annotations

import pandas as pd


def safe_ratio(numerator: float, denominator: float) -> float | None:
    """Return None instead of misleading zero/infinity for a zero denominator."""
    return float(numerator / denominator) if denominator != 0 else None


def calculate_kpis(frame: pd.DataFrame) -> dict[str, int | float | None]:
    """Compute additive metrics and aggregate ratios on a validated dataset."""
    totals = {
        "impressions": int(frame["impressions"].sum()),
        "clicks": int(frame["clicks"].sum()),
        "spend": float(frame["spend"].sum()),
        "leads": int(frame["leads"].sum()),
        "conversions": int(frame["conversions"].sum()),
        "revenue": float(frame["revenue"].sum()),
    }
    i, c, s, l, v, r = (totals[k] for k in (
        "impressions", "clicks", "spend", "leads", "conversions", "revenue"
    ))
    return {
        **totals,
        "ctr": safe_ratio(c, i),
        "cpc": safe_ratio(s, c),
        "cpm": safe_ratio(1000 * s, i),
        "cpl": safe_ratio(s, l),
        "cpa": safe_ratio(s, v),
        "click_to_lead_rate": safe_ratio(l, c),
        "lead_to_conversion_rate": safe_ratio(v, l),
        "roas": safe_ratio(r, s),
    }
