"""Reproducibly generate fictional campaign events (no confidential data)."""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

OUTPUT = Path(__file__).parent / "data" / "demo_campaigns.csv"
CHANNELS = {
    "Search": (0.057, 0.145, 0.30),
    "Social": (0.024, 0.105, 0.22),
    "Display": (0.006, 0.075, 0.18),
    "Video": (0.011, 0.095, 0.25),
}
CAMPAIGNS = ("Brand", "Prospecting")
SEED = 2026


def build_demo() -> list[dict[str, str | int | float]]:
    rng = random.Random(SEED)
    rows = []
    start = date(2026, 1, 1)
    for i in range(105):
        day = start + timedelta(days=3 * i)
        for channel, (ctr, lead_rate, conversion_rate) in CHANNELS.items():
            for campaign in CAMPAIGNS:
                impressions = rng.randint(2500, 12000)
                clicks = round(impressions * ctr * rng.uniform(0.75, 1.25))
                leads = round(clicks * lead_rate * rng.uniform(0.6, 1.4))
                conversions = round(leads * conversion_rate * rng.uniform(0.6, 1.4))
                spend = round(clicks * rng.uniform(0.40, 2.25), 2)
                revenue = round(conversions * rng.uniform(40, 210), 2)
                rows.append({
                    "date": day.isoformat(),
                    "campaign": f"{campaign} - {channel}",
                    "channel": channel,
                    "impressions": impressions,
                    "clicks": clicks,
                    "spend": spend,
                    "leads": leads,
                    "conversions": conversions,
                    "revenue": revenue,
                })
    return rows


if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "date", "campaign", "channel", "impressions", "clicks", "spend", "leads", "conversions", "revenue"
        ])
        writer.writeheader()
        writer.writerows(build_demo())
    print(f"Dataset sintético reproducible: {OUTPUT}, {len(build_demo())} filas")
