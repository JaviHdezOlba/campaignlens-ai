"""Illustrate the bundled sample with its actual investment split and aggregate ROAS."""

from html import escape

import pandas as pd

from campaignlens.metrics import calculate_kpis
from campaignlens.presentation import METRICS, format_value


def sample_preview(sample: pd.DataFrame) -> str:
    """Render a compact, noninteractive preview. This only receives the bundled demo."""
    kpis = calculate_kpis(sample)
    spend = kpis["spend"]
    if not spend:
        return ""
    totals = sample.groupby("channel")["spend"].sum().sort_values(ascending=False)
    colors = ("#58ecdc", "#9d95ff", "#61b6ff", "#ffae85")
    offset = 0.0
    stops, labels = [], []
    for index, (channel, value) in enumerate(totals.items()):
        color = colors[index % len(colors)]
        fraction = value / spend
        end = offset + 100 * fraction
        stops.append(f"{color} {offset:.5f}% {end:.5f}%")
        offset = end
        percent = f"{fraction:.1%}".replace(".", ",")
        labels.append(
            f'<li><i style="background:{color}"></i>{escape(str(channel))}<b>{percent}</b></li>'
        )
    roas = format_value(kpis["roas"], METRICS["roas"])
    return (
        '<figure class="sample-preview">'
        '<figcaption>Inversión por canal · Demo sintética</figcaption>'
        '<div class="scope-ring">'
        f'<i aria-hidden="true" style="background:conic-gradient({", ".join(stops)})"></i>'
        f'<div><span>ROAS</span><strong>{roas}</strong></div></div>'
        f'<ul>{"".join(labels)}</ul></figure>'
    )
