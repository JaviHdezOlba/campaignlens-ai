from __future__ import annotations

import pandas as pd
import pytest

from campaignlens.data_loader import load_campaign_csv


@pytest.fixture
def minimal_csv() -> bytes:
    return (
        "date,campaign,channel,impressions,clicks,spend,leads,conversions,revenue\n"
        "2026-01-01,Brand,Search,1000,100,200.0,20,5,500.0\n"
        "2026-01-02,Brand,Search,100,1,50.0,1,1,80.0\n"
    ).encode("utf-8")


@pytest.fixture
def minimal_frame(minimal_csv: bytes) -> pd.DataFrame:
    return load_campaign_csv(minimal_csv)
