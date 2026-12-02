"""Saved stakeholder walkthroughs for the credential-free public demo."""

import re

from chart_evidence import build_charts
from question_scope import unsupported_question_response


PERSONAS = {
    "Sales": {
        "name": "Alex",
        "role": "VP Sales",
        "question": "Which had more closed deals, Organic Search or Paid Search? Which had the higher lead-to-win rate?",
        "answer": (
            "**Organic Search closed more deals** (271 versus 195). "
            "**Paid Search converted qualified leads at a higher rate** (12.30% versus 11.80%) [SQL1].\n\n"
            "Use volume to see where more sellers entered the business and conversion rate to evaluate funnel efficiency. "
            "Channel costs and evidence of incremental impact would be needed for a budget decision [1]."
        ),
    },
    "Marketing": {
        "name": "Maya",
        "role": "Marketing Director",
        "question": "Which acquisition sources generated the most closed deals, and how do their conversion rates compare?",
        "answer": (
            "**Organic Search led on volume** with 271 closed deals and an 11.80% lead-to-win rate. "
            "Paid Search followed with 195 deals at 12.30%. The Unknown group recorded 193 deals at 16.65% [SQL1].\n\n"
            "**Check attribution before reallocating spend.** Unknown groups records whose origin could not be identified. "
            "Start by auditing lead-source capture and comparing lead quality across known channels [1]."
        ),
    },
    "Finance": {
        "name": "Jordan",
        "role": "Finance Director",
        "question": "Can we calculate ROAS or customer acquisition cost from the available Olist data?",
    },
    "Operations": {
        "name": "Priya",
        "role": "Head of Operations",
        "question": "Which acquisition sources have the most sellers with delivered orders after their won dates?",
        "answer": (
            "**Organic Search had 111 linked sellers with delivered orders after winning**, followed by **Paid Search with 100** "
            "and **Unknown with 84** [SQL1].\n\n"
            "Compare onboarding and activation for linked sellers. The order data only cover sellers that could be matched "
            "to the ecommerce records, so these counts do not measure activation across every closed deal [2]."
        ),
    },
    "Customer Experience": {
        "name": "Taylor",
        "role": "Customer Experience Lead",
        "question": "What can we confidently conclude about post-win seller performance, and what are the main limitations?",
        "answer": (
            "**We can compare delivered orders and item value for matched sellers after their recorded win date.** "
            "Organic Search sellers recorded BRL 204,509.79 in delivered item value, versus BRL 151,444.15 for Paid Search [SQL1].\n\n"
            "These totals describe merchandise value for the matched sellers. They do not measure platform revenue, "
            "profit, or customer experience. An onboarding or retention decision would need measures specific to that outcome [2]."
        ),
    },
    "HR": {
        "name": "Meriem",
        "role": "HR Director",
        "question": "Can these datasets answer questions about employee headcount or staff retention?",
    },
}

SOURCES = {
    "SQL1": ("Acquisition performance query", "sql/acquisition_performance.sql"),
    "1": ("Seller acquisition performance review", "knowledge/02_acquisition_performance_review.md"),
    "2": ("Data coverage and limitations", "knowledge/03_data_sources_and_limitations.md"),
    "3": ("KPI dictionary", "knowledge/01_kpi_dictionary.md"),
}

FOLLOW_UP = "How many qualified leads did Paid Search have?"
FOLLOW_UP_ANSWER = (
    "**Paid Search had 1,586 qualified leads.** Of those, 195 became closed deals, "
    "giving a lead-to-win rate of 12.30% [SQL1]."
)


def question_key(question: str) -> str:
    return " ".join(re.findall(r"\w+", question.casefold()))


def demo_answer(question: str, prior_questions: list[str]) -> dict:
    """Replay a saved answer or explain the scope without calling an AI service."""
    key = question_key(question)
    unsupported = unsupported_question_response(question)
    if unsupported:
        return {"content": unsupported + " [2]", "sources": ["2"], "charts": []}

    for department, persona in PERSONAS.items():
        if key == question_key(persona["question"]):
            sources = ["SQL1", "1", "3"] if department in {"Sales", "Marketing"} else ["SQL1", "2"]
            return {
                "content": persona["answer"],
                "sources": sources,
                "charts": build_charts(persona["question"]),
                "follow_up": FOLLOW_UP if department in {"Sales", "Marketing"} else None,
            }

    sales_context = (
        prior_questions
        and question_key(prior_questions[-1]) == question_key(PERSONAS["Sales"]["question"])
    )
    if key == question_key(FOLLOW_UP) or (
        sales_context and key == "how many qualified leads did the second channel have"
    ):
        return {"content": FOLLOW_UP_ANSWER, "sources": ["SQL1", "3"], "charts": []}

    return {
        "content": (
            "This guided demo uses saved answers. Try one of the Sales or Marketing questions below, "
            "or start a new chat to explore a different stakeholder perspective."
        ),
        "sources": [],
        "charts": [],
        "suggest_examples": True,
    }
