"""Enterprise Analytics Copilot — stakeholder-first Streamlit portfolio demo."""

import logging
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import streamlit as st
from google.genai.errors import APIError

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

from rag_answer import (
    MAX_QUESTION_LENGTH,
    MAX_SESSION_QUESTIONS,
    answer_question,
    unsupported_question_response,
)
from chart_evidence import build_charts, chart_spec


st.set_page_config(
    page_title="Enterprise Analytics Copilot",
    page_icon=":material/insights:",
    layout="centered",
    initial_sidebar_state="collapsed",
)

PERSONAS = {
    "Sales": {
        "name": "Alex", "role": "VP Sales",
        "question": "Which had more closed deals, Organic Search or Paid Search? Which had the higher lead-to-win rate?",
    },
    "Marketing": {
        "name": "Maya", "role": "Marketing Director",
        "question": "Which acquisition sources generated the most closed deals, and how do their conversion rates compare?",
    },
    "Finance": {
        "name": "Jordan", "role": "Finance Director",
        "question": "Can we calculate ROAS or customer acquisition cost from the available Olist data?",
    },
    "Operations": {
        "name": "Priya", "role": "Head of Operations",
        "question": "Which acquisition sources have the most sellers with delivered orders after their won dates?",
    },
    "Customer Experience": {
        "name": "Taylor", "role": "Customer Experience Lead",
        "question": "What can we confidently conclude about post-win seller performance, and what are the main limitations?",
    },
    "HR": {
        "name": "Sam", "role": "HR Director",
        "question": "Can these datasets answer questions about employee headcount or staff retention?",
    },
}

st.html(ROOT / "copilot.css")

LOGGER = logging.getLogger(__name__)
PROJECT_URL = (
    "https://github.com/malahkhai/analytics-ai-portfolio/blob/main/"
    "case-studies/03-enterprise-analytics-copilot"
)
MARK = '<span class="copilot-mark" aria-hidden="true"><i></i><i></i><i></i></span>'


def greeting_for_paris() -> str:
    hour = datetime.now(ZoneInfo("Europe/Paris")).hour
    return "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"


def relevant_charts(question: str) -> list[dict]:
    if unsupported_question_response(question):
        return []
    return build_charts(question)


def show_assistant_message(message: dict) -> None:
    with st.container(key=f"reply_{message['turn']}"):
        st.html(f'<div class="reply-byline">{MARK}<span>Copilot</span></div>')
        answer, _, sources = message["content"].partition("\n\nRetrieved sources:\n")
        st.markdown(answer)
        for chart in message.get("charts", []):
            with st.container(border=True):
                st.markdown(f"**{chart['title']}**")
                st.vega_lite_chart(
                    spec=chart_spec(chart), theme=None, width="stretch",
                    alt=chart["title"] + " by acquisition source",
                )
        if sources:
            with st.expander("Sources and methodology"):
                st.markdown("\n".join(f"- {reference}" for reference in sources.splitlines()))
                st.markdown(
                    f"[KPI definitions]({PROJECT_URL}/knowledge/01_kpi_dictionary.md) · "
                    f"[Acquisition SQL]({PROJECT_URL}/sql/acquisition_performance.sql) · "
                    f"[Data coverage]({PROJECT_URL}/knowledge/03_data_sources_and_limitations.md)"
                )


def show_user_message(message: dict) -> None:
    with st.container(key=f"question_{message['turn']}", width="content"):
        st.markdown(message["content"])


st.session_state.setdefault("messages", [])
st.session_state.setdefault("department", "Sales")


def keep_department_selected() -> None:
    department = st.session_state["perspective_pills"] or "Sales"
    st.session_state["perspective_pills"] = department
    st.session_state["department"] = department


def reset_conversation() -> None:
    st.session_state["messages"] = []


with st.sidebar:
    st.markdown("### Enterprise Analytics Copilot")
    st.button("New conversation", icon=":material/add:", width="stretch", on_click=reset_conversation)
    st.divider()
    st.markdown("**About the data**")
    st.caption(
        "Historical Olist seller acquisition and ecommerce data, KPI definitions, "
        "and verified SQL. The demo has no advertising cost or workforce data."
    )
    st.caption(
        "Derived metrics join leads, deals, sellers, and orders, then aggregate "
        "delivered post-win item value by acquisition source. Item value is not platform revenue."
    )
    st.markdown(
        "[Olist ecommerce data (v2)](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) · "
        "[Olist marketing funnel (v2)](https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist)"
    )
    st.markdown(
        "[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) · "
        f"[Full data license notice]({PROJECT_URL}/DATA_LICENSE.md)"
    )
    st.caption("Independent educational demo. Stakeholder personas are fictional.")
    st.markdown(f"[Read the case study]({PROJECT_URL}/README.md)")


messages = st.session_state["messages"]
pending_question = st.session_state.pop("pending_question", None)
question = None

if not messages and not pending_question:
    st.session_state.setdefault("perspective_pills", st.session_state["department"])
    with st.container(key="welcome"):
        persona = PERSONAS[st.session_state["department"] or "Sales"]
        with st.container(key=f"greeting_{persona['name'].lower()}"):
            st.html(
                f'<header class="welcome-heading">{MARK}'
                f'<p class="product-name">Enterprise Analytics Copilot</p>'
                f'<h1>{greeting_for_paris()}, <span class="welcome-name">{persona["name"]}</span></h1>'
                f'<p class="persona-role">{persona["role"]} · Demo persona</p>'
                '<p class="welcome-description">Ask a business question and explore the data behind the answer.</p>'
                '</header>'
            )

        question = st.chat_input(
            "Ask about seller acquisition or performance…",
            key="landing_chat",
            max_chars=MAX_QUESTION_LENGTH,
        )
        with st.container(key="perspectives"):
            st.pills(
                "Stakeholder perspective",
                options=list(PERSONAS),
                selection_mode="single",
                key="perspective_pills",
                on_change=keep_department_selected,
            )
        with st.container(key="starter"):
            st.caption("Try an example")
            if st.button(
                persona["question"], key="example_question",
                icon=":material/arrow_outward:", width="stretch",
            ):
                question = persona["question"]
        st.caption("Uses public Olist data. Please keep confidential information out of the chat.")

    if question and question.strip():
        st.session_state["pending_question"] = question
        st.rerun()
else:
    with st.container(key="conversation_header"):
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            st.html(f'<div class="conversation-brand">{MARK}<span>Enterprise Analytics Copilot</span></div>')
            st.button("New chat", icon=":material/add:", on_click=reset_conversation)
    for message in messages:
        if message["role"] == "assistant":
            show_assistant_message(message)
        else:
            show_user_message(message)
    typed = st.chat_input(
        "Ask a follow-up question…", key="conversation_chat", max_chars=MAX_QUESTION_LENGTH,
    )
    question = pending_question or typed

    if question and question.strip():
        question = question.strip()
        turn = sum(message["role"] == "user" for message in messages)
        if turn >= MAX_SESSION_QUESTIONS:
            st.warning("This conversation reached its demo limit. Start a new chat to continue.")
            st.stop()

        user_message = {"role": "user", "content": question, "turn": turn}
        show_user_message(user_message)
        try:
            with st.spinner("Checking sources and SQL evidence…"):
                answer = answer_question(question, conversation_history=messages)
                charts = relevant_charts(question)
        except (APIError, duckdb.Error, OSError, RuntimeError, subprocess.SubprocessError, ValueError):
            LOGGER.exception("Copilot analysis failed")
            st.error("Analysis is temporarily unavailable. Try again in a moment.")
            st.stop()

        messages.extend([
            user_message,
            {"role": "assistant", "content": answer, "charts": charts, "turn": turn},
        ])
        st.rerun()
