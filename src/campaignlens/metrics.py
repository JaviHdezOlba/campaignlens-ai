"""Deterministic campaign KPI calculations: ratios of sums, not means of ratios."""

from __future__ import annotations

import pandas as pd


def safe_ratio(numerator: float, denominator: float) -> float | None:
    """Return None instead of misleading zero/infinity for a zero denominator."""
    return float(numerator / denominator) if denominator != 0 else None


def calculate_kpis(frame: pd.DataFrame) -> dict[str, int | float | None]:
    """Compute additive metrics and aggregate ratios on a validated dataset."""
    totals = {
        "impressions": sum(map(int, frame["impressions"])),
        "clicks": sum(map(int, frame["clicks"])),
        "spend": float(frame["spend"].sum()),
        "leads": sum(map(int, frame["leads"])),
        "conversions": sum(map(int, frame["conversions"])),
        "revenue": float(frame["revenue"].sum()),
    }
    impressions, clicks, spend, leads, conversions, revenue = (totals[k] for k in (
        "impressions", "clicks", "spend", "leads", "conversions", "revenue"
    ))
    return {
        **totals,
        "ctr": safe_ratio(clicks, impressions),
        "cpc": safe_ratio(spend, clicks),
        "cpm": safe_ratio(1000 * spend, impressions),
        "cpl": safe_ratio(spend, leads),
        "cpa": safe_ratio(spend, conversions),
        "click_to_lead_rate": safe_ratio(leads, clicks),
        "lead_to_conversion_rate": safe_ratio(conversions, leads),
        "roas": safe_ratio(revenue, spend),
    }
