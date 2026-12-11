"""In-memory CSV ingestion, strict schema validation and quality warnings."""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pandas as pd
import numpy as np

from campaignlens.schema import (
    AMOUNT_COLUMNS,
    COUNT_COLUMNS,
    MAX_UPLOAD_BYTES,
    REQUIRED_COLUMNS,
    TEXT_COLUMNS,
)


class DatasetValidationError(ValueError):
    """The uploaded dataset does not satisfy the public CSV contract."""


def _problem_rows(mask: pd.Series, limit: int = 5) -> str:
    """Return 1-based CSV line numbers, accounting for the header."""
    lines = (mask[mask].index.to_numpy() + 2).tolist()[:limit]
    return ", ".join(str(line) for line in lines)


def _read_bytes(data: bytes | bytearray | io.BytesIO | str | Path) -> bytes:
    if isinstance(data, (bytes, bytearray)):
        return bytes(data)
    if isinstance(data, (str, Path)):
        path = Path(data)
        if path.stat().st_size > MAX_UPLOAD_BYTES:
            raise DatasetValidationError("El archivo supera el límite de 10 MB.")
        return path.read_bytes()
    if hasattr(data, "getvalue"):
        value = data.getvalue()
        if isinstance(value, bytes):
            return value
    if hasattr(data, "read"):
        value = data.read()
        if isinstance(value, bytes):
            return value
    raise DatasetValidationError("Formato de entrada no admitido; debe ser un CSV UTF-8.")


def load_campaign_csv(source: bytes | bytearray | io.BytesIO | str | Path) -> pd.DataFrame:
    """Load a canonical UTF-8 comma-delimited CSV and validate every required field.

    Returns a copy with exactly the nine canonical columns. CSV rows are preserved;
    date becomes datetime64 and numerical fields become validated numeric types.
    No user dataset is persisted by this function.
    """
    payload = _read_bytes(source)
    if len(payload) > MAX_UPLOAD_BYTES:
        raise DatasetValidationError("El archivo supera el límite de 10 MB.")
    if not payload.strip():
        raise DatasetValidationError("El CSV está vacío.")

    try:
        decoded = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DatasetValidationError("El archivo debe estar codificado en UTF-8.") from exc

    try:
        reader = csv.reader(io.StringIO(decoded), delimiter=",", strict=True)
        header = next(reader)
        if len(set(header)) != len(header):
            raise DatasetValidationError("El CSV contiene nombres de columna duplicados.")
        missing = [c for c in REQUIRED_COLUMNS if c not in header]
        if missing:
            raise DatasetValidationError("Faltan columnas obligatorias: " + ", ".join(missing))
        for line_no, row in enumerate(reader, start=2):
            if len(row) != len(header):
                raise DatasetValidationError(
                    f"Número de columnas incorrecto en el registro {line_no}: "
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
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeError) as exc:
        raise DatasetValidationError(f"El CSV no se puede interpretar: {exc}") from exc

    if frame.empty:
        raise DatasetValidationError("El CSV no contiene filas de datos.")
    # Extra columns are accepted by the contract but not exposed downstream.
    frame = frame.loc[:, list(REQUIRED_COLUMNS)].copy()
    frame.reset_index(drop=True, inplace=True)

    for col in TEXT_COLUMNS:
        invalid = frame[col].str.strip().eq("")
        if invalid.any():
            raise DatasetValidationError(
                f"'{col}' tiene valores vacíos en las líneas: {_problem_rows(invalid)}."
            )
        frame[col] = frame[col].str.strip()

    date_text = frame["date"].str.strip()
    date_format_ok = date_text.str.fullmatch(r"\d{4}-\d{2}-\d{2}")
    parsed_dates = pd.to_datetime(date_text, format="%Y-%m-%d", errors="coerce")
    invalid_date = ~date_format_ok | parsed_dates.isna()
    if invalid_date.any():
        raise DatasetValidationError(
            "'date' debe ser una fecha válida YYYY-MM-DD. "
            f"Líneas incorrectas: {_problem_rows(invalid_date)}."
        )
    frame["date"] = parsed_dates

    for col in (*COUNT_COLUMNS, *AMOUNT_COLUMNS):
        values = pd.to_numeric(frame[col].str.strip(), errors="coerce")
        invalid = values.isna() | ~np.isfinite(values)
        if col in COUNT_COLUMNS:
            invalid |= values.notna() & (values % 1 != 0)
            invalid |= values.notna() & (values > 2**63 - 1)
        invalid |= values.notna() & (values < 0)
        if invalid.any():
            kind = "entero no negativo" if col in COUNT_COLUMNS else "número no negativo"
            raise DatasetValidationError(
                f"'{col}' debe ser un {kind}. Líneas incorrectas: {_problem_rows(invalid)}."
            )
        frame[col] = values.astype("int64" if col in COUNT_COLUMNS else "float64")

    return frame


def get_data_quality_warnings(frame: pd.DataFrame) -> list[str]:
    """Detect suspicious but not necessarily invalid attribution relationships."""
    messages: list[str] = []
    over_clicks = frame["clicks"] > frame["impressions"]
    over_conversions = frame["conversions"] > frame["leads"]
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
