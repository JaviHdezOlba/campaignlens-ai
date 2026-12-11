from __future__ import annotations

import pytest

from campaignlens.data_loader import DatasetValidationError, load_campaign_csv
from campaignlens.metrics import calculate_kpis, safe_ratio


def test_aggregated_totals(minimal_frame):
    k = calculate_kpis(minimal_frame)
    assert k["impressions"] == 1100
    assert k["clicks"] == 101
    assert k["spend"] == 250
    assert k["leads"] == 21
    assert k["conversions"] == 6
    assert k["revenue"] == 580


def test_aggregated_ratios_are_sums_over_sums(minimal_frame):
    k = calculate_kpis(minimal_frame)
    assert k["ctr"] == pytest.approx(101 / 1100)
    assert k["ctr"] != pytest.approx((100 / 1000 + 1 / 100) / 2)
    assert k["cpc"] == pytest.approx(250 / 101)
    assert k["cpm"] == pytest.approx(1000 * 250 / 1100)
    assert k["cpl"] == pytest.approx(250 / 21)
    assert k["cpa"] == pytest.approx(250 / 6)
    assert k["click_to_lead_rate"] == pytest.approx(21 / 101)
    assert k["lead_to_conversion_rate"] == pytest.approx(6 / 21)
    assert k["roas"] == pytest.approx(580 / 250)


def test_division_by_zero_returns_none(minimal_frame):
    frame = minimal_frame.copy()
    for name in ("impressions", "clicks", "leads", "conversions", "spend"):
        frame[name] = 0
    k = calculate_kpis(frame)
    assert all(k[key] is None for key in (
        "ctr", "cpc", "cpm", "cpl", "cpa", "click_to_lead_rate",
        "lead_to_conversion_rate", "roas"
    ))
    assert k["revenue"] == 580
    assert safe_ratio(0, 0) is None


def test_zero_numerator_does_not_mean_undefined(minimal_frame):
    frame = minimal_frame.copy()
    frame["clicks"] = 0
    k = calculate_kpis(frame)
    assert k["ctr"] == 0
    assert k["cpc"] is None


def test_kpis_are_numeric_or_none(minimal_frame):
    assert all(v is None or isinstance(v, (int, float)) for v in calculate_kpis(minimal_frame).values())


def test_integer_totals_and_ratios_do_not_overflow_int64(minimal_frame):
    frame = minimal_frame.assign(impressions=2**63 - 1, clicks=1, leads=2**63 - 1, conversions=1)
    metrics = calculate_kpis(frame)
    assert metrics["impressions"] == metrics["leads"] == 2 * (2**63 - 1)
    assert metrics["ctr"] == metrics["lead_to_conversion_rate"] == 1 / (2**63 - 1)


def test_all_kpis_preserve_exact_results_for_normal_monetary_values(minimal_csv):
    payload = minimal_csv.replace(b"200.0", b"200.01").replace(b"50.0", b"50.07")
    payload = payload.replace(b"500.0", b"500.11").replace(b"80.0", b"80.23")
    spend = 200.01 + 50.07
    revenue = 500.11 + 80.23
    assert calculate_kpis(load_campaign_csv(payload)) == {
        "impressions": 1100, "clicks": 101, "spend": spend, "leads": 21,
        "conversions": 6, "revenue": revenue,
        "ctr": 101 / 1100, "cpc": spend / 101, "cpm": 1000 * spend / 1100,
        "cpl": spend / 21, "cpa": spend / 6, "click_to_lead_rate": 21 / 101,
        "lead_to_conversion_rate": 6 / 21, "roas": revenue / spend,
    }


@pytest.mark.parametrize("column", ["spend", "revenue"])
def test_kpis_reject_overflowing_totals_when_called_directly(minimal_frame, column):
    with pytest.raises(DatasetValidationError, match=rf"{column}.*total demasiado grande"):
        calculate_kpis(minimal_frame.assign(**{column: 1e308}))


def test_kpis_report_unrepresentable_ratios_as_undefined(minimal_frame):
    assert calculate_kpis(minimal_frame.assign(spend=[5e-324, 0.0]))["roas"] is None
    assert calculate_kpis(minimal_frame.assign(spend=[1e308, 0.0], impressions=[1, 0]))["cpm"] is None


def test_kpis_compute_finite_cpm_when_scaling_spend_first_would_overflow(minimal_frame):
    frame = minimal_frame.assign(spend=[1e308, 0.0], impressions=[2000, 0])
    metrics = calculate_kpis(frame)
    assert metrics["spend"] == 1e308
    assert metrics["cpm"] == 5e307
