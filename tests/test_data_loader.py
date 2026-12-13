from __future__ import annotations

from io import BytesIO
from pathlib import Path
from sys import float_info

import pandas as pd
import pytest

from campaignlens import data_loader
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
    with pytest.raises(DatasetValidationError, match=r"date.*Registros de datos incorrectos: 1\."):
        load_campaign_csv(replace_csv(minimal_csv, "2026-01-01", "2026-02-31"))


def test_quoted_multiline_text_is_preserved(minimal_csv):
    payload = minimal_csv.replace(b",Brand,", b',"Brand\nSearch",', 1)
    assert load_campaign_csv(payload)["campaign"].tolist() == ["Brand\nSearch", "Brand"]


@pytest.mark.parametrize(
    ("original", "replacement", "message"),
    [
        (b"50.0", b"invalid", r"spend.*Registros de datos incorrectos: 2\."),
        (b"80.0", b"80.0,extra", r"Número de columnas incorrecto en el registro de datos 2:"),
        (b"Brand,Search,100,1", b" ,Search,100,1", r"campaign.*Registros de datos incorrectos: 2\."),
    ],
)
def test_errors_after_quoted_multiline_text_count_data_records(minimal_csv, original, replacement, message):
    payload = minimal_csv.replace(b",Brand,", b',"Brand\nSearch",', 1).replace(original, replacement)
    with pytest.raises(DatasetValidationError, match=message):
        load_campaign_csv(payload)


def test_count_errors_list_multiple_data_records(minimal_csv):
    header, first, second = minimal_csv.splitlines(keepends=True)
    invalid_first = first.replace(b",1000,", b",invalid,")
    invalid_last = second.replace(b",100,", b",invalid,")
    valid_middle = first.replace(b",Brand,", b',"Brand\nSearch",')
    with pytest.raises(DatasetValidationError, match=r"impressions.*Registros de datos incorrectos: 1, 3\."):
        load_campaign_csv(header + invalid_first + valid_middle + invalid_last)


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


@pytest.mark.parametrize(("column", "original"), [("spend", "200.0"), ("revenue", "500.0")])
@pytest.mark.parametrize("value", ["-1e-500", "-5e-324", "-1e-999999999999999999999", "1e309"])
def test_rejects_out_of_range_monetary_values(minimal_csv, column, original, value):
    with pytest.raises(DatasetValidationError, match=rf"{column}.*Registros de datos incorrectos: 1\."):
        load_campaign_csv(replace_csv(minimal_csv, original, value))


def test_preserves_positive_subnormal_amounts_and_accepts_exact_signed_zero(minimal_csv):
    payload = replace_csv(minimal_csv, "200.0", "5e-324")
    payload = replace_csv(payload, "500.0", "1e-320")
    payload = replace_csv(payload, "50.0", "-0.0")
    frame = load_campaign_csv(payload)
    assert frame["spend"].tolist() == [5e-324, 0.0]
    assert frame["revenue"].tolist() == [1e-320, 80.0]


@pytest.mark.parametrize(("column", "first", "second"), [
    ("spend", "200.0", "50.0"), ("revenue", "500.0", "80.0"),
])
def test_rejects_overflow_from_two_finite_monetary_values(minimal_csv, column, first, second):
    payload = replace_csv(minimal_csv, first, "1e308")
    payload = replace_csv(payload, second, "1e308")
    with pytest.raises(DatasetValidationError, match=rf"{column}.*total demasiado grande"):
        load_campaign_csv(payload)


def test_accepts_largest_finite_total(minimal_csv):
    payload = replace_csv(minimal_csv, "200.0", str(float_info.max))
    payload = replace_csv(payload, "50.0", "0.0")
    assert load_campaign_csv(payload)["spend"].tolist() == [float_info.max, 0.0]


def test_rejects_overflow_even_when_rounded_sum_looks_finite(minimal_csv):
    quarter_ulp = 2.0**969
    payload = replace_csv(minimal_csv, "200.0", str(float_info.max))
    payload = replace_csv(payload, "50.0", str(quarter_ulp))
    payload += f"2026-01-03,Brand,Search,100,1,{quarter_ulp},1,1,80.0\n".encode()
    with pytest.raises(DatasetValidationError, match="spend.*total demasiado grande"):
        load_campaign_csv(payload)


def test_max_file_size():
    assert MAX_UPLOAD_BYTES == 10 * 1024 * 1024
    data_loader._check_upload_size(MAX_UPLOAD_BYTES)
    with pytest.raises(DatasetValidationError, match="10 MiB"):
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
    with pytest.raises(DatasetValidationError, match="Número de columnas incorrecto en el registro de datos 1:"):
        load_campaign_csv(malformed.encode())


def test_oversized_integer_rejected(minimal_csv):
    with pytest.raises(DatasetValidationError, match="impressions"):
        load_campaign_csv(replace_csv(minimal_csv, ",1000,100,", ",99999999999999999999,100,"))


@pytest.mark.parametrize("value", ["9223372036854775808.0", "1.00000000000000001", "-1e-500"])
def test_counts_reject_invalid_values_that_float_rounding_would_hide(minimal_csv, value):
    with pytest.raises(DatasetValidationError, match=r"impressions.*Registros de datos incorrectos: 1\."):
        load_campaign_csv(replace_csv(minimal_csv, ",1000,100,", f",{value},100,"))


@pytest.mark.parametrize("value", ["9223372036854775807", "9223372036854775807.0", "9.223372036854775807e18"])
def test_counts_preserve_the_signed_64_bit_maximum_with_mixed_notation(minimal_csv, value):
    payload = replace_csv(minimal_csv, ",1000,100,", f",{value},100,")
    payload = replace_csv(payload, ",100,1,", ",100.0,1,")
    frame = load_campaign_csv(payload)
    assert frame["impressions"].tolist() == [2**63 - 1, 100]


def test_generic_stream_reads_at_most_the_limit_plus_one(monkeypatch):
    monkeypatch.setattr(data_loader, "MAX_UPLOAD_BYTES", 32)

    class Stream:
        def read(self, size):
            assert size == 33
            return b"x" * size

    with pytest.raises(DatasetValidationError, match="10 MiB"):
        load_campaign_csv(Stream())


def test_valid_path_and_oversized_in_memory_upload(tmp_path, minimal_csv, monkeypatch):
    path = tmp_path / "synthetic.csv"
    path.write_bytes(minimal_csv)
    assert len(load_campaign_csv(path)) == 2
    with pytest.raises(DatasetValidationError, match="10 MiB"):
        monkeypatch.setattr(data_loader, "MAX_UPLOAD_BYTES", len(minimal_csv) - 1)
        load_campaign_csv(BytesIO(minimal_csv))


def test_parser_failure_keeps_untrusted_diagnostic_out_of_user_error(minimal_csv, monkeypatch):
    def reject_parse(*args, **kwargs):
        raise pd.errors.ParserError("synthetic-private-diagnostic")

    monkeypatch.setattr(pd, "read_csv", reject_parse)
    with pytest.raises(DatasetValidationError, match="no se puede interpretar") as exc:
        load_campaign_csv(minimal_csv)
    assert "synthetic-private-diagnostic" not in str(exc.value)
    assert exc.value.__suppress_context__
