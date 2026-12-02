
"""Prepare question-relevant charts from verified SQL evidence."""

import argparse
import json
import re

from sql_evidence import get_acquisition_evidence


METRICS = {
    "closed_deals": ("Closed deals", "closed_deals"),
    "win_rate": ("Lead-to-win rate (%)", "lead_to_win_rate_pct"),
    "post_win_sellers": ("Sellers with delivered orders after winning", "sellers_with_post_win_orders"),
    "seller_value": (
        "Post-win delivered item value (BRL)",
        "delivered_item_value_after_win_brl",
    ),
}


def build_charts(question: str) -> list[dict]:
    """Build chart specifications without AI-generated numbers."""

    question_lower = question.lower().replace("–", "-")
    chosen = []
    if re.search(r"\bdeals?\b", question_lower):
        chosen.append("closed_deals")
    if any(term in question_lower for term in ("win rate", "conversion rate", "lead-to-win")):
        chosen.append("win_rate")
    if "delivered orders" in question_lower and "seller" in question_lower:
        chosen.append("post_win_sellers")
    if any(term in question_lower for term in ("item value", "seller value", "post-win seller performance")):
        chosen.append("seller_value")
    if not chosen:
        return []

    evidence = json.loads(get_acquisition_evidence())
    rows = evidence["rows"]

    # Limit comparisons to specifically mentioned channels.
    mentioned = [
        row["acquisition_source"]
        for row in rows
        if re.search(
            rf"\b{re.escape(row['acquisition_source'].replace('_', ' '))}\b",
            question_lower.replace("-", " "),
        )
    ]

    if mentioned:
        rows = [
            row for row in rows
            if row["acquisition_source"] in mentioned
        ]

    charts = []

    for metric in chosen:
        label, column = METRICS[metric]

        chart_rows = [
            {
                "Channel": row["acquisition_source"].replace(
                    "_", " "
                ).title(),
                label: float(row[column]),
            }
            for row in rows
        ]

        chart_rows.sort(
            key=lambda row: row[label],
            reverse=True,
        )

        charts.append({
            "title": label,
            "metric": column,
            "source": evidence["source"],
            "rows": chart_rows,
        })

    return charts



def chart_spec(chart: dict) -> dict:
    """Format a ranked SQL comparison with explicit units and accessible labels."""
    title = chart["title"]
    metric = chart["metric"]
    suffix = "%" if metric == "lead_to_win_rate_pct" else ""
    decimals = 2 if suffix or metric == "delivered_item_value_after_win_brl" else 0
    values = [
        {"channel": row["Channel"], "value": row[title], "label": f"{row[title]:,.{decimals}f}{suffix}"}
        for row in chart["rows"]
    ]
    peak = max(row["value"] for row in values)
    return {
        "data": {"values": values},
        "height": {"step": 31},
        "background": "transparent",
        "encoding": {
            "y": {
                "field": "channel", "type": "nominal", "sort": "-x",
                "axis": {"title": None, "labelLimit": 125, "labelPadding": 9, "domain": False, "ticks": False},
            },
            "x": {
                "field": "value", "type": "quantitative",
                "scale": {"domain": [0, max(peak * 1.36, 1)], "nice": False},
                "axis": None,
            },
            "tooltip": [
                {"field": "channel", "type": "nominal", "title": "Acquisition source"},
                {"field": "label", "type": "nominal", "title": title},
            ],
        },
        "layer": [
            {"mark": {"type": "bar", "color": "#26766a", "cornerRadiusEnd": 3, "size": 15}},
            {
                "mark": {"type": "text", "align": "left", "dx": 6, "fontWeight": 600, "color": "#172a37"},
                "encoding": {"text": {"field": "label", "type": "nominal"}},
            },
        ],
        "config": {
            "view": {"stroke": None},
            "axis": {"labelColor": "#354b55", "labelFontSize": 11},
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--question", required=True)
    args = parser.parse_args()

    print(json.dumps(
        build_charts(args.question),
        indent=2,
    ))
