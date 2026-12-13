"""Calendar bounds shared by comparisons and quality diagnostics."""

from datetime import date, timedelta

import pandas as pd

WINDOWS = {"Todo el periodo": None, "Últimos 90 días": 90, "Últimos 30 días": 30, "Últimos 7 días": 7}


def window_bounds(frame: pd.DataFrame, days: int | None) -> tuple[date, date]:
    """Anchor a window at the final date of the validated CSV, before filtering groups."""
    if days not in WINDOWS.values():
        raise ValueError("Selecciona un periodo disponible.")
    start, end = frame["date"].min().date(), frame["date"].max().date()
    if days is not None:
        start = end - timedelta(days=min(days - 1, (end - start).days))
    return start, end
