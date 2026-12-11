from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest

from campaignlens.data_loader import DatasetValidationError, get_data_quality_warnings, load_campaign_csv
from campaignlens.schema import MAX_UPLOAD_BYTES, REQUIRED_COLUMNS


def replace_csv(original: bytes, old: str, new: str) -> bytes:
    return original.decode().replace(old, new).encode()


def test_valid_two_rows(minimal_csv):
    frame = load_campaign_csv(minimal_csv)
    assert list(frame.columns) == list(REQUIRED_COLUMNS)
    assert len(frame) == 2
    assert frame["spend"].sum() == 250


def test_stream_bytesio(minimal_csv):
    assert len(load_campaign_csv(BytesIO(minimal_csv))) == 2


def test_utf8_bom(minimal_csv):
    assert len(load_campaign_csv(b"\xef\xbb\xbf" + minimal_csv)) == 2


def test_extra_column_is_ignored(minimal_csv):
    lines = minimal_csv.decode().splitlines()
    new = "\n".join([lines[0] + ",extra"] + [line + ",secret" for line in lines[1:]])
    frame = load_campaign_csv(new.encode())
    assert "extra" not in frame.columns


def test_missing_column(minimal_csv):
    with pytest.raises(DatasetValidationError, match="Faltan columnas.*revenue"):
        load_campaign_csv(replace_csv(minimal_csv, ",revenue", ""))


def test_duplicate_column(minimal_csv):
    with pytest.raises(DatasetValidationError, match="duplicados"):
        load_campaign_csv(replace_csv(minimal_csv, ",clicks,", ",impressions,"))


def test_empty_file():
    with pytest.raises(DatasetValidationError, match="vacío"):
        load_campaign_csv(b"")


def test_header_only(minimal_csv):
    with pytest.raises(DatasetValidationError, match="no contiene filas"):
        load_campaign_csv(minimal_csv.splitlines()[0] + b"\n")


def test_invalid_utf8(minimal_csv):
    with pytest.raises(DatasetValidationError, match="UTF-8"):
        load_campaign_csv(minimal_csv + b"\xff")


def test_invalid_date(minimal_csv):
    with pytest.raises(DatasetValidationError, match="date.*Líneas incorrectas: 2"):
        load_campaign_csv(replace_csv(minimal_csv, "2026-01-01", "2026-02-31"))


def test_invalid_date_format(minimal_csv):
    with pytest.raises(DatasetValidationError, match="date"):
        load_campaign_csv(replace_csv(minimal_csv, "2026-01-01", "01/01/2026"))


def test_empty_text(minimal_csv):
    with pytest.raises(DatasetValidationError, match="campaign"):
        load_campaign_csv(replace_csv(minimal_csv, ",Brand,Search", ", ,Search"))


def test_missing_numeric(minimal_csv):
    with pytest.raises(DatasetValidationError, match="clicks"):
        load_campaign_csv(replace_csv(minimal_csv, ",100,200.0", ",,200.0"))


def test_negative_count(minimal_csv):
    with pytest.raises(DatasetValidationError, match="impressions"):
        load_campaign_csv(replace_csv(minimal_csv, ",1000,100,", ",-1000,100,"))


def test_fractional_count(minimal_csv):
    with pytest.raises(DatasetValidationError, match="clicks"):
        load_campaign_csv(replace_csv(minimal_csv, ",100,200.0", ",2.5,200.0"))


def test_negative_money(minimal_csv):
    with pytest.raises(DatasetValidationError, match="spend"):
        load_campaign_csv(replace_csv(minimal_csv, "100,200.0", "100,-200.0"))


def test_infinite_money(minimal_csv):
    with pytest.raises(DatasetValidationError, match="spend"):
        load_campaign_csv(replace_csv(minimal_csv, "100,200.0", "100,inf"))


def test_max_file_size():
    with pytest.raises(DatasetValidationError, match="10 MB"):
        load_campaign_csv(b"a" * (MAX_UPLOAD_BYTES + 1))


def test_quality_warning_not_rejection(minimal_csv):
    csv = replace_csv(minimal_csv, ",1000,100,", ",10,100,")
    csv = replace_csv(csv, ",20,5,", ",2,5,")
    frame = load_campaign_csv(csv)
    warnings = get_data_quality_warnings(frame)
    assert len(warnings) == 2


def test_demo_file_exists_and_valid():
    path = Path(__file__).resolve().parents[1] / "data" / "demo_campaigns.csv"
    frame = load_campaign_csv(path)
    assert len(frame) > 100
    assert len(frame["channel"].unique()) >= 3
    assert len(frame["campaign"].unique()) >= 4


def test_extra_field_in_row_is_rejected(minimal_csv):
    lines = minimal_csv.decode().splitlines()
    malformed = "\n".join([lines[0], lines[1] + ",unexpected", lines[2]])
    with pytest.raises(DatasetValidationError, match="Número de columnas incorrecto"):
        load_campaign_csv(malformed.encode())


def test_oversized_integer_rejected(minimal_csv):
    with pytest.raises(DatasetValidationError, match="impressions"):
        load_campaign_csv(replace_csv(minimal_csv, ",1000,100,", ",99999999999999999999,100,"))
