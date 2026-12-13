"""Portable, script-free executive brief made only from the displayed aggregates."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from html import escape

from campaignlens.comparison import Kpis
from campaignlens.presentation import METRICS, Measure, format_value, is_numeric

GROUPS = {
    "Resultados": ("spend", "revenue", "roas", "conversions", "cpa"),
    "Tráfico": ("impressions", "clicks", "ctr", "cpc", "cpm"),
    "Captación": ("leads", "cpl", "click_to_lead_rate", "lead_to_conversion_rate"),
}
_FORMULAS = {
    "ctr": "Clics / impresiones",
    "cpc": "Inversión / clics",
    "cpm": "Inversión × 1.000 / impresiones",
    "cpl": "Inversión / leads",
    "cpa": "Inversión / conversiones",
    "click_to_lead_rate": "Leads / clics",
    "lead_to_conversion_rate": "Conversiones / leads",
    "roas": "Ingresos / inversión",
}
_SOURCES = {
    "upload": "CSV cargado",
    "demo": "Datos sintéticos · Demostración",
    "review": "Datos sintéticos · Ejemplo con avisos",
}


def difference(a: int | float | None, b: int | float | None, metric: Measure) -> str:
    """Subtract raw readings, using percentage points for rates."""
    if a is None or b is None or not is_numeric(a) or not is_numeric(b):
        return "N/D"
    if metric.kind == "number":
        value = b - a
        return ("+" if value > 0 else "") + format_value(value, metric)
    value = Decimal(str(b)) - Decimal(str(a))
    if metric.kind == "fraction":
        value *= 100
        metric = Measure(metric.label, "percent", "pp")
    if abs(value) < Decimal("0.005"):
        value = Decimal(0)
    return ("+" if value > 0 else "") + format_value(value, metric)


@dataclass(frozen=True)
class Report:
    title: str
    period: str
    coverage: str
    a: Kpis
    label_a: str = "Total"
    b: Kpis | None = None
    label_b: str = ""
    comparable: bool = True
    file_tag: str = "resumen"

    def delta(self, key: str) -> str:
        if self.b is None or not self.comparable:
            return "—"
        return difference(self.a[key], self.b[key], METRICS[key])


def _reading(report: Report) -> str:
    """Describe conversions and unit cost without inferring the cause of a change."""
    if not report.comparable:
        return ""

    def amount(value: int | float) -> str:
        if 0 < value < 0.005:
            return "menos de 0,01 €"
        return format_value(value, METRICS["spend"])

    if report.b is None:
        roas, cpa = report.a["roas"], report.a["cpa"]
        sentences = []
        if roas is not None:
            sentences.append(f"Se registran {amount(roas)} de ingresos por cada euro invertido.")
        if cpa is not None:
            sentences.append(f"El coste por conversión es de {amount(cpa)}.")
        return " ".join(sentences)

    left, right = report.a["conversions"], report.b["conversions"]
    assert isinstance(left, int) and isinstance(right, int)
    delta = right - left
    text = "A y B registran el mismo número de conversiones."
    if delta:
        unit = "conversión" if abs(delta) == 1 else "conversiones"
        direction = "más" if delta > 0 else "menos"
        text = f"B registra {format_value(abs(delta))} {unit} {direction} que A."
    a, b = report.a["cpa"], report.b["cpa"]
    if a is None or b is None:
        return text + " Falta una base válida para comparar el coste por conversión."
    return text + f" El coste por conversión es de {amount(a)} en A y de {amount(b)} en B."


def _highlight(report: Report, key: str) -> str:
    metric = METRICS[key]
    current = report.b if report.b is not None else report.a
    detail = ""
    if report.b is not None:
        detail = f'<small>A · {format_value(report.a[key], metric)}</small>'
    return (
        f'<div><dt>{metric.label}</dt><dd>{format_value(current[key], metric)}{detail}</dd></div>'
    )


def _row(report: Report, key: str) -> str:
    metric = METRICS[key]
    detail = _FORMULAS.get(key, "Suma")
    values = f'<td>{format_value(report.a[key], metric)}</td>'
    if report.b is not None:
        values += f'<td>{format_value(report.b[key], metric)}</td><td>{report.delta(key)}</td>'
    return f'<tr><th scope="row">{metric.label}<small>{detail}</small></th>{values}</tr>'


def repetition_notice(count: int) -> str:
    if not count:
        return ""
    rows = "1 fila repetida" if count == 1 else f"{format_value(count)} filas repetidas"
    return (
        f"El CSV completo contiene {rows} según los nueve campos validados. "
        "Se conservan todas las filas. Revisa las coincidencias en Calidad."
    )


def render_report(report: Report, source: str, *, has_warnings: bool, styles: str, repeats: int = 0) -> bytes:
    """Embed the app's local stylesheet. Only fixed source labels can enter the file."""
    comparison = report.b is not None
    note = "Los ratios se calculan sobre totales. N/D indica que falta una base válida."
    labels = '<th scope="col">Total</th>'
    emphasis = "Periodo completo"
    if comparison:
        labels = (
            f'<th scope="col">A · {escape(report.label_a)}</th>'
            f'<th scope="col">B · {escape(report.label_b)}</th><th scope="col">B − A</th>'
        )
        emphasis = f"B · {escape(report.label_b)}"
        if report.comparable:
            note += " B − A se calcula antes del redondeo. Las tasas se restan en puntos porcentuales (pp)."
        else:
            note += " El guion indica que se ha omitido la diferencia por la distribución de los días observados."
    alerts = (
        '<p class="notice">El archivo contiene avisos de medición. Revisa la pestaña Calidad antes de interpretar los datos.</p>'
        if has_warnings else ""
    )
    if repeats:
        alerts += f'<p class="notice">{repetition_notice(repeats)}</p>'
    reading = _reading(report)
    summary = f'<p class="reading">{escape(reading)}</p>' if reading else ""
    highlights = "".join(_highlight(report, key) for key in ("spend", "revenue", "roas", "conversions"))
    rows = "".join(_row(report, key) for keys in GROUPS.values() for key in keys)
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CampaignLens AI · {escape(report.title)}</title><style>{styles}</style></head>
<body><main>
<header><strong><i aria-hidden="true"></i>CampaignLens <span>AI</span></strong>
<span>Informe ejecutivo</span></header>
<section><p class="origin">{_SOURCES[source]}</p><h1>{escape(report.title)}</h1>
<p class="period">{escape(report.period)}</p>
<p class="coverage">{escape(report.coverage)}</p>{alerts}</section>
<h2>{emphasis}</h2><dl>{highlights}</dl>{summary}
<table class="{'pair' if comparison else 'total'}">
<caption>Indicadores de rendimiento</caption>
<thead><tr><th scope="col">Indicador y cálculo</th>{labels}</tr></thead><tbody>{rows}</tbody>
</table>
<footer>{note} Los días sin registros quedan sin imputar. Análisis descriptivo.</footer>
</main></body></html>""".encode("utf-8")
