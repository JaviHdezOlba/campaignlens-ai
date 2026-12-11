"""Explain only result patterns whose interpretation can be established."""

from sqlglot import exp

from campaignlens.presentation import METRICS, ResultView, format_value, is_numeric, projection_value

_NEUTRAL = "La consulta ha devuelto los resultados que se muestran en la tabla."


def explain_result(view: ResultView) -> str:
    result, query = view.result, view.query
    if result.status == "out_of_scope":
        return result.message or "La pregunta queda fuera del alcance del CSV."
    if result.status == "empty":
        return result.message or "La consulta no devolvió filas."
    if result.status == "error":
        return result.message
    if query is None or len(result.rows) != 1:
        return _NEUTRAL
    if len(result.columns) == 1 and not query.args.get("group"):
        measure = view.measures[0]
        value = result.rows[0][0]
        if (
            measure in {METRICS["spend"], METRICS["revenue"]} and is_numeric(value)
            and isinstance(projection_value(query.expressions[0]), exp.Sum)
        ):
            return f"{measure.label} total del conjunto consultado: {format_value(value, measure)}."
    if len(result.columns) != 2:
        return _NEUTRAL

    dimension, projection = query.expressions
    field = projection_value(dimension)
    group = query.args.get("group")
    order = query.args.get("order")
    limit = query.args.get("limit")
    if (
        not isinstance(field, exp.Column)
        or not group or group.expressions != [field]
        or not order or not order.expressions[0].args.get("desc")
        or not limit or not isinstance(limit.expression, exp.Literal) or limit.expression.this != "1"
    ):
        return _NEUTRAL

    sort_key = order.expressions[0].this
    metric_expression = projection_value(projection)
    if isinstance(metric_expression, exp.Round):
        return _NEUTRAL
    alias_order = (
        isinstance(projection, exp.Alias) and isinstance(sort_key, exp.Column)
        and not sort_key.table and sort_key.name.lower() == projection.alias.lower()
        and projection.alias.lower() != result.columns[0].lower()
    )
    if not alias_order and sort_key != metric_expression:
        return _NEUTRAL

    name, value = result.rows[0]
    measure = view.measures[1]
    if not isinstance(name, str) or not is_numeric(value):
        return _NEUTRAL
    formatted = format_value(value, measure)
    if field.name.lower() == "campaign" and measure == METRICS["spend"] and isinstance(metric_expression, exp.Sum):
        return f"La campaña {name} registra la mayor inversión del conjunto consultado, con {formatted}."
    if field.name.lower() == "channel" and measure and measure.label in {"CTR", "ROAS"}:
        return f"{name} presenta el {measure.label} agregado más elevado entre los canales de la consulta ({formatted})."
    return _NEUTRAL
