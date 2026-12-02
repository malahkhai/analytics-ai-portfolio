
"""Prepare question-relevant charts from verified SQL evidence."""

import argparse
import json

from sql_evidence import get_acquisition_evidence


METRICS = {
    "closed_deals": ("Closed deals", "closed_deals"),
    "win_rate": ("Lead-to-win rate (%)", "lead_to_win_rate_pct"),
    "seller_value": (
        "Post-win delivered item value (BRL)",
        "delivered_item_value_after_win_brl",
    ),
}


def build_charts(question: str) -> list[dict]:
    """Build chart specifications without AI-generated numbers."""

    rows = json.loads(get_acquisition_evidence())["rows"]
    question_lower = question.lower()

    # Limit comparisons to specifically mentioned channels.
    mentioned = [
        row["acquisition_source"]
        for row in rows
        if row["acquisition_source"].replace("_", " ")
        in question_lower
    ]

    if mentioned:
        rows = [
            row for row in rows
            if row["acquisition_source"] in mentioned
        ]

    # Identify the metrics mentioned in the question.
    chosen = []

    if "deal" in question_lower:
        chosen.append("closed_deals")

    if any(term in question_lower for term in (
        "rate", "conversion", "lead-to-win"
    )):
        chosen.append("win_rate")

    if any(term in question_lower for term in (
        "sales", "item value", "seller value"
    )):
        chosen.append("seller_value")

    if not chosen:
        chosen = ["closed_deals"]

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
            "source": "sql/acquisition_performance.sql",
            "rows": chart_rows,
        })

    return charts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--question", required=True)
    args = parser.parse_args()

    print(json.dumps(
        build_charts(args.question),
        indent=2,
    ))
