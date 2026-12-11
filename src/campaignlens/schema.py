"""Explicit data contract for the MVP."""

from __future__ import annotations

REQUIRED_COLUMNS: tuple[str, ...] = (
    "date",
    "campaign",
    "channel",
    "impressions",
    "clicks",
    "spend",
    "leads",
    "conversions",
    "revenue",
)

COUNT_COLUMNS: tuple[str, ...] = ("impressions", "clicks", "leads", "conversions")
AMOUNT_COLUMNS: tuple[str, ...] = ("spend", "revenue")
TEXT_COLUMNS: tuple[str, ...] = ("campaign", "channel")
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
