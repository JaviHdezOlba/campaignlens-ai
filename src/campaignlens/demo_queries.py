"""Deterministic example queries over the canonical campaign dataset."""

from sys import float_info

DEMO_QUERIES = {
    "mayor_inversion": """
        SELECT campaign, SUM(spend) AS total_spend
        FROM campaigns
        GROUP BY campaign
        ORDER BY total_spend DESC, campaign
        LIMIT 1
    """,
    "mejor_ctr": """
        SELECT channel, SUM(clicks) / NULLIF(SUM(impressions), 0) AS ctr
        FROM campaigns
        GROUP BY channel
        HAVING SUM(impressions) > 0
        ORDER BY ctr DESC, channel
        LIMIT 1
    """,
    "cpl_por_campana": """
        SELECT campaign, SUM(spend) / NULLIF(SUM(leads), 0) AS cpl
        FROM campaigns
        GROUP BY campaign
        ORDER BY campaign
    """,
    "inversion_por_mes": """
        SELECT CAST(DATE_TRUNC('month', date) AS DATE) AS month, SUM(spend) AS total_spend
        FROM campaigns
        GROUP BY DATE_TRUNC('month', date)
        ORDER BY month
    """,
    "mayor_roas": f"""
        SELECT channel, SUM(revenue) / NULLIF(SUM(spend), 0) AS roas
        FROM campaigns
        GROUP BY channel
        HAVING SUM(spend) > 0
           AND SUM(revenue) / NULLIF(SUM(spend), 0) <= {float_info.max}
        ORDER BY roas DESC, channel
        LIMIT 1
    """,
}
