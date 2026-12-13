"""In-memory CSV ingestion, strict schema validation and quality warnings."""

from __future__ import annotations

import csv
import io
from decimal import Decimal, InvalidOperation
from math import fsum, inf, isfinite
from pathlib import Path
from sys import float_info

import numpy as np
import pandas as pd

from campaignlens.schema import (
    AMOUNT_COLUMNS,
    COUNT_COLUMNS,
    MAX_UPLOAD_BYTES,
    REQUIRED_COLUMNS,
    TEXT_COLUMNS,
)

_MAX_COUNT = 2**63 - 1


class DatasetValidationError(ValueError):
    """The uploaded dataset does not satisfy the public CSV contract."""


def _problem_records(mask: pd.Series, limit: int = 5) -> str:
    """Return 1-based data record numbers, excluding the header."""
    records = (mask[mask].index.to_numpy() + 1).tolist()[:limit]
    return ", ".join(str(record) for record in records)


def _check_upload_size(size: int) -> None:
    if size > MAX_UPLOAD_BYTES:
        raise DatasetValidationError("El archivo supera el límite de 10 MiB.")


def _read_bytes(data: bytes | bytearray | io.BytesIO | str | Path) -> bytes:
    if isinstance(data, (bytes, bytearray)):
        _check_upload_size(len(data))
        return bytes(data)
    if isinstance(data, (str, Path)):
        path = Path(data)
        _check_upload_size(path.stat().st_size)
        with path.open("rb") as stream:
            return stream.read(MAX_UPLOAD_BYTES + 1)
    if isinstance(data, io.BytesIO):
        with data.getbuffer() as buffer:
            _check_upload_size(buffer.nbytes)
        return data.getvalue()
    if hasattr(data, "getvalue"):
        value = data.getvalue()
        if isinstance(value, bytes):
            return value
    if hasattr(data, "read"):
        value = data.read(MAX_UPLOAD_BYTES + 1)
        if isinstance(value, bytes):
            return value
    raise DatasetValidationError("Formato de entrada no admitido; debe ser un CSV UTF-8.")


def _parse_count(token: str) -> int | None:
    """Validate integer counts without rounding through binary floating point."""
    if not token.isascii() or "_" in token:
        return None
    try:
        number = Decimal(token)
    except InvalidOperation:
        return None
    if not number.is_finite() or not 0 <= number <= _MAX_COUNT or number != number.to_integral_value():
        return None
    return int(number)


def _parse_amount(token: str) -> float | None:
    """Keep representable subnormals and distinguish underflow from exact zero."""
    if not token.isascii() or "_" in token:
        return None
    try:
        amount = float(token)
        if not isfinite(amount) or amount < 0:
            return None
        if amount == 0:
            return 0.0 if Decimal(token).is_zero() else None
        return amount
    except (ValueError, InvalidOperation):
        return None


def sum_amounts(amounts: pd.Series) -> float:
    """Keep the Pandas sum and report out-of-range totals as validation errors."""
    with np.errstate(over="ignore"):
        total = float(amounts.sum())
    if float_info.max / 2 < total <= float_info.max:
        # Near the limit, smaller terms rounded away by Pandas can still cause overflow.
        try:
            fsum(amounts)
        except OverflowError:
            total = inf
    if not isfinite(total):
        raise DatasetValidationError(
            f"'{amounts.name}' tiene un total demasiado grande. Revisa los importes o divide el CSV."
        )
    return total


def load_campaign_csv(source: bytes | bytearray | io.BytesIO | str | Path) -> pd.DataFrame:
    """Load a canonical UTF-8 comma-delimited CSV and validate every required field.

    Returns a copy with exactly the nine canonical columns. CSV rows are preserved;
    date becomes datetime64 and numerical fields become validated numeric types.
    No user dataset is persisted by this function.
    """
    payload = _read_bytes(source)
    _check_upload_size(len(payload))
    if not payload.strip():
        raise DatasetValidationError("El CSV está vacío.")

    try:
        decoded = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DatasetValidationError("El archivo debe estar codificado en UTF-8.") from exc

    if "\x00" in decoded:
        raise DatasetValidationError("El CSV contiene un carácter nulo. Revisa la codificación y exporta en UTF-8.")

    try:
        reader = csv.reader(io.StringIO(decoded), delimiter=",", strict=True)
        header = next(reader)
        if len(set(header)) != len(header):
            raise DatasetValidationError("El CSV contiene nombres de columna duplicados.")
        missing = [c for c in REQUIRED_COLUMNS if c not in header]
        if missing:
            raise DatasetValidationError("Faltan columnas obligatorias: " + ", ".join(missing))
        for record_number, row in enumerate(reader, start=1):
            if len(row) != len(header):
                raise DatasetValidationError(
                    f"Número de columnas incorrecto en el registro de datos {record_number}: "
                    f"se esperaban {len(header)} y hay {len(row)}."
                )
    except (csv.Error, StopIteration) as exc:
        raise DatasetValidationError("No se pudo interpretar el CSV; revisa las comillas y cabeceras.") from exc
    try:
        frame = pd.read_csv(
            io.StringIO(decoded),
            sep=",",
            dtype=str,
            keep_default_na=False,
            on_bad_lines="error",
        )
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeError):
        raise DatasetValidationError("El CSV no se puede interpretar. Revisa el formato y la codificación.") from None

    if frame.empty:
        raise DatasetValidationError("El CSV no contiene filas de datos.")
    # Extra columns are accepted by the contract but not exposed downstream.
    frame = frame.loc[:, list(REQUIRED_COLUMNS)].reset_index(drop=True)

    for col in TEXT_COLUMNS:
        invalid = frame[col].str.strip().eq("")
        if invalid.any():
            raise DatasetValidationError(
                f"'{col}' tiene valores vacíos. Registros de datos incorrectos: {_problem_records(invalid)}."
            )
        frame[col] = frame[col].str.strip()

    date_text = frame["date"].str.strip()
    date_format_ok = date_text.str.fullmatch(r"\d{4}-\d{2}-\d{2}")
    parsed_dates = pd.to_datetime(date_text, format="%Y-%m-%d", errors="coerce")
    invalid_date = ~date_format_ok | parsed_dates.isna()
    if invalid_date.any():
        raise DatasetValidationError(
            "'date' debe ser una fecha válida YYYY-MM-DD. "
            f"Registros de datos incorrectos: {_problem_records(invalid_date)}."
        )
    frame["date"] = parsed_dates

    for col in COUNT_COLUMNS:
        values = frame[col].str.strip().map(_parse_count)
        invalid = values.isna()
        if invalid.any():
            raise DatasetValidationError(
                f"'{col}' debe ser un entero no negativo. Registros de datos incorrectos: {_problem_records(invalid)}."
            )
        frame[col] = values.astype("int64")

    for col in AMOUNT_COLUMNS:
        tokens = frame[col].str.strip()
        values = tokens.map(_parse_amount)
        invalid = values.isna()
        if invalid.any():
            raise DatasetValidationError(
                f"'{col}' debe ser un importe finito, no negativo y representable. "
                f"Registros de datos incorrectos: {_problem_records(invalid)}."
            )
        amounts = values.astype("float64")
        sum_amounts(amounts)
        frame[col] = amounts

    return frame


def measurement_flags(frame: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Apply the same row-level rules to the full CSV and to filtered diagnostics."""
    return frame["clicks"] > frame["impressions"], frame["conversions"] > frame["leads"]


def get_data_quality_warnings(frame: pd.DataFrame) -> list[str]:
    """Detect suspicious but not necessarily invalid attribution relationships."""
    messages: list[str] = []
    over_clicks, over_conversions = measurement_flags(frame)
    if over_clicks.any():
        messages.append(
            f"Hay {int(over_clicks.sum())} filas con más clics que impresiones. "
            "Revisa las definiciones de medición."
        )
    if over_conversions.any():
        messages.append(
            f"Hay {int(over_conversions.sum())} filas con más conversiones que leads. "
            "Puede deberse a criterios de atribución distintos."
        )
    return messages
