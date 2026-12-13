"""Run a fixed library of questions without invoking a model."""

from __future__ import annotations

import pandas as pd

from campaignlens.analysis import AnalysisResult
from campaignlens.db import QueryExecutionError, execute_query
from campaignlens.demo_queries import DEMO_QUERIES
from campaignlens.sql_validator import SQLValidationError

QUESTIONS = {
    "¿Cuál es el coste por lead de cada campaña?": "cpl_por_campana",
    "¿Qué campaña tiene mayor inversión?": "mayor_inversion",
    "¿Qué canal tiene mejor CTR?": "mejor_ctr",
    "¿Qué canal registra el mayor ROAS?": "mayor_roas",
    "¿Cómo evoluciona la inversión por mes?": "inversion_por_mes",
}


def run_guided(frame: pd.DataFrame, question: str) -> AnalysisResult:
    if question not in QUESTIONS:
        return AnalysisResult("error", message="Elige una de las preguntas disponibles.")
    query_id = QUESTIONS[question]
    sql = DEMO_QUERIES[query_id].strip()
    try:
        result = execute_query(frame, sql)
    except SQLValidationError:
        return AnalysisResult("error", message="La consulta preparada no superó la validación.", error_stage="validation")
    except QueryExecutionError as exc:
        return AnalysisResult("error", sql=sql, message=str(exc), error_stage="execution")
    if not result.rows:
        message = {
            "mejor_ctr": "No hay canales con impresiones para calcular el CTR.",
            "mayor_roas": "No hay canales con inversión positiva y un ROAS finito.",
        }.get(query_id, "La consulta no devolvió filas.")
        return AnalysisResult("empty", sql=sql, columns=result.columns, message=message)
    return AnalysisResult("success", sql=sql, columns=result.columns, rows=result.rows)
