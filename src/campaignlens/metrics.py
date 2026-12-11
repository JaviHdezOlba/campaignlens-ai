"""Deterministic campaign KPI calculations: ratios of sums, not means of ratios."""

from __future__ import annotations

from math import isfinite

import pandas as pd

from campaignlens.data_loader import sum_amounts


def safe_ratio(numerator: float, denominator: float) -> float | None:
    """Return None if the denominator is zero or the ratio is not finite."""
    if denominator == 0:
        return None
    ratio = float(numerator / denominator)
    return ratio if isfinite(ratio) else None


def calculate_kpis(frame: pd.DataFrame) -> dict[str, int | float | None]:
    """Compute additive metrics and aggregate ratios on a validated dataset."""
    totals = {
        "impressions": sum(map(int, frame["impressions"])),
        "clicks": sum(map(int, frame["clicks"])),
        "spend": sum_amounts(frame["spend"]),
        "leads": sum(map(int, frame["leads"])),
        "conversions": sum(map(int, frame["conversions"])),
        "revenue": sum_amounts(frame["revenue"]),
    }
    impressions, clicks, spend, leads, conversions, revenue = (totals[k] for k in (
        "impressions", "clicks", "spend", "leads", "conversions", "revenue"
    ))
    cpm = safe_ratio(1000 * spend, impressions)
    if cpm is None and impressions:
        # Scale the denominator if multiplying spend first overflowed.
        cpm = safe_ratio(spend, impressions / 1000)
    return {
        **totals,
        "ctr": safe_ratio(clicks, impressions),
        "cpc": safe_ratio(spend, clicks),
        "cpm": cpm,
        "cpl": safe_ratio(spend, leads),
        "cpa": safe_ratio(spend, conversions),
        "click_to_lead_rate": safe_ratio(leads, clicks),
        "lead_to_conversion_rate": safe_ratio(conversions, leads),
        "roas": safe_ratio(revenue, spend),
    }
