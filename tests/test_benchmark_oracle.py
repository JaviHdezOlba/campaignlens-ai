from datetime import date
from hashlib import sha256

import pandas as pd
import pytest

from campaignlens.benchmark import ROOT, load_manifest
from campaignlens.benchmark_oracle import Case, load_reference_data, reference_rows


def test_frozen_dataset_and_known_examples(tmp_path):
    manifest, cases = load_manifest()
    path = ROOT / "data/demo_campaigns.csv"
    expected_hash = manifest["dataset_sha256_lf"]
    frame, raw = load_reference_data(path, expected_hash)
    assert len(frame) == 840 and manifest["dataset_seed"] == 2026
    assert [case.id for case in cases if case.known] == ["A01", "A02", "A03"]
    assert len([case for case in cases if case.category == "out_of_scope"]) == 4
    canonical = raw.replace(b"\r\n", b"\n")
    assert sha256(canonical).hexdigest() == expected_hash
    alternate = tmp_path / "demo.csv"
    alternate.write_bytes(canonical.replace(b"\n", b"\r\n"))
    pd.testing.assert_frame_equal(frame, load_reference_data(alternate, expected_hash)[0])
    alternate.write_bytes(canonical + b"\n")
    with pytest.raises(ValueError, match="SHA-256"):
        load_reference_data(alternate, expected_hash)


def test_frozen_oracle_handles_scalar_rank_and_monthly_results():
    manifest, cases = load_manifest()
    frame, _ = load_reference_data(ROOT / "data/demo_campaigns.csv", manifest["dataset_sha256_lf"])
    refs = {case.id: reference_rows(case, frame) for case in cases}
    assert refs["A01"] == (("Brand - Search", pytest.approx(59_450.79)),)
    assert refs["A02"] == (("Search", pytest.approx(0.057138536392925245)),)
    assert refs["A03"] == ((pytest.approx(21_611.85),),)
    assert refs["A16"] == ((840,),)
    assert len(refs["A09"]) == 8
    assert [month for month, _ in refs["A12"]] == [date(2026, i, 1) for i in range(1, 12)]
    assert all(refs[f"O{i}"] == () for i in range(17, 21))


def test_ties_break_by_label_and_zero_denominators_are_excluded(minimal_frame):
    data = pd.concat([
        minimal_frame.assign(channel="Zeta"), minimal_frame.assign(channel="Alpha"),
        minimal_frame.assign(channel="Undefined", impressions=0),
    ])
    case = Case("A02", "question", "analytical", metric="ctr", dimension="channel", order="top_desc")
    assert reference_rows(case, data) == (("Alpha", pytest.approx(101 / 1100)),)
    case = Case("A02", "question", "analytical", metric="ctr", dimension="channel")
    assert reference_rows(case, data) == (
        ("Alpha", pytest.approx(101 / 1100)), ("Undefined", None), ("Zeta", pytest.approx(101 / 1100)),
    )
    assert reference_rows(case, data.assign(impressions=0)) == (
        ("Alpha", None), ("Undefined", None), ("Zeta", None),
    )


def test_half_open_date_filter_null_and_empty_aggregation(minimal_frame):
    case = Case(
        "A03", "question", "analytical", metric="spend", start="2026-01-01", end="2026-01-02",
    )
    assert reference_rows(case, minimal_frame) == ((200.0,),)
    assert reference_rows(case, minimal_frame.assign(spend=None)) == ((None,),)
    assert reference_rows(case, minimal_frame.iloc[:0]) == ((None,),)
    table_case = Case("A09", "question", "analytical", metric="cpl", dimension="campaign")
    assert reference_rows(table_case, minimal_frame.iloc[:0]) == ()
