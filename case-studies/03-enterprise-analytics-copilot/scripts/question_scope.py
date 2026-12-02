"""Question limits and documented gaps shared by the demo and live workflow."""

import re


MAX_QUESTION_LENGTH = 1000
MAX_SESSION_QUESTIONS = 20


def unsupported_question_response(question: str) -> str | None:
    """Decline known questions whose required inputs are absent from this demo."""
    text = question.lower()

    if any(term in text for term in (
        "employee", "headcount", "staff", "payroll",
        "workforce", "employee retention", "staff retention",
    )):
        return (
            "The available Olist datasets contain no employee or workforce records, "
            "so I can’t support a headcount, staffing, or employee-retention answer."
        )

    if any(re.search(pattern, text) for pattern in (
        r"\broas\b",
        r"\bcac\b",
        r"customer acquisition cost",
        r"advertising spend",
        r"ad spend",
        r"marketing spend",
        r"cost per acquisition",
    )):
        return (
            "The available data do not include advertising or marketing costs, "
            "so ROAS, CAC, and cost-efficiency comparisons cannot be calculated."
        )

    return None
