"""Use the LLM's SQL proposal only through the guarded F2A executor."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd
from openai import OpenAI

from campaignlens.db import QueryExecutionError, execute_query
from campaignlens.llm_client import LLMError, generate_sql
from campaignlens.sql_validator import SQLValidationError


@dataclass(frozen=True)
class AnalysisResult:
    status: Literal["success", "empty", "out_of_scope", "error"]
    sql: str | None = None
    columns: tuple[str, ...] = ()
    rows: tuple[tuple[object, ...], ...] = ()
    message: str = ""
    error_stage: Literal["generation", "validation", "execution"] | None = None


def analyze_question(
    question: str, frame: pd.DataFrame, *, client: OpenAI | None = None,
) -> AnalysisResult:
    try:
        proposal = generate_sql(question, client=client)
    except LLMError as exc:
        return AnalysisResult("error", message=str(exc), error_stage="generation")

    if proposal.status == "out_of_scope":
        return AnalysisResult(
            "out_of_scope",
            message="La pregunta queda fuera del alcance del CSV. Prueba con una métrica o un periodo concreto.",
        )

    sql = proposal.sql
    assert sql is not None  # The Pydantic contract requires SQL for this status.
    try:
        # execute_query invokes validate_sql before opening the DuckDB connection.
        result = execute_query(frame, sql)
    except SQLValidationError:
        return AnalysisResult(
            "error", message="El motor bloqueó el SQL generado. Reformula la pregunta.", error_stage="validation",
        )
    except QueryExecutionError as exc:
        return AnalysisResult("error", sql=sql, message=str(exc), error_stage="execution")

    if not result.rows:
        return AnalysisResult("empty", sql=sql, columns=result.columns, message="La consulta no devolvió filas.")
    return AnalysisResult("success", sql=sql, columns=result.columns, rows=result.rows)
