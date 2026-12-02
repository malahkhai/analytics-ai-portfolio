"""Enterprise Analytics Copilot — stakeholder-first Streamlit portfolio demo."""

import logging
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import duckdb
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

from chart_evidence import chart_spec
from demo_answers import PERSONAS, SOURCES, demo_answer
from question_scope import MAX_QUESTION_LENGTH, MAX_SESSION_QUESTIONS


st.set_page_config(
    page_title="Enterprise Analytics Copilot",
    page_icon=":material/insights:",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.html(ROOT / "copilot.css")

LOGGER = logging.getLogger(__name__)
PROJECT_URL = (
    "https://github.com/malahkhai/analytics-ai-portfolio/blob/main/"
    "case-studies/03-enterprise-analytics-copilot"
)
MARK = '<span class="copilot-mark" aria-hidden="true"><i></i><i></i><i></i></span>'


def greeting_for_visitor() -> str:
    try:
        visitor_zone = ZoneInfo(st.context.timezone or "Europe/Paris")
    except (ZoneInfoNotFoundError, ValueError):
        visitor_zone = ZoneInfo("Europe/Paris")
    hour = datetime.now(visitor_zone).hour
    if hour < 12:
        return "Good morning"
    if hour < 18:
        return "Good afternoon"
    return "Good evening"


def welcome_greeting(department: str | None) -> str:
    greeting = greeting_for_visitor()
    names = []
    roles = []
    for index, (key, persona) in enumerate(PERSONAS.items()):
        selected = " is-current" if key == department else ""
        classes = f"persona-item persona-{index + 1}{selected}"
        timing = f'style="--persona-index: {index}"'
        names.append(f'<span class="welcome-name {classes}" {timing}>{persona["name"]}</span>')
        roles.append(
            f'<p class="persona-role {classes}" {timing}><strong>{persona["role"]}</strong> · Demo persona</p>'
        )
    rotation = " is-rotating" if department is None else ""
    hide_rotation = ' aria-hidden="true"' if department is None else ""
    return (
        f'<header class="welcome-heading">{MARK}'
        '<h1 class="product-name">Enterprise Analytics Copilot</h1>'
        f'<div class="persona-display{rotation}" style="--persona-count: {len(PERSONAS)}">'
        f'<p class="persona-greeting"><span class="welcome-salutation">{greeting},</span> '
        f'<span class="persona-names"{hide_rotation}>{"".join(names)}</span></p>'
        f'<div class="persona-roles"{hide_rotation}>{"".join(roles)}</div>'
        '</div></header>'
    )


def show_assistant_message(message: dict) -> None:
    with st.container(key=f"reply_{message['turn']}"):
        st.html(f'<div class="reply-byline">{MARK}<span>Copilot</span></div>')
        st.markdown(message["content"])
        for chart in message.get("charts", []):
            with st.container(border=True):
                st.markdown(f"**{chart['title']}**")
                st.vega_lite_chart(
                    spec=chart_spec(chart), theme=None, width="stretch",
                    alt=chart["title"] + " by acquisition source",
                )
        if message["sources"]:
            with st.expander("Sources and methodology"):
                for source in message["sources"]:
                    title, path = SOURCES[source]
                    st.markdown(f"- [{source}] [{title}]({PROJECT_URL}/{path})")


def show_user_message(message: dict) -> None:
    with st.container(key=f"question_{message['turn']}", width="content"):
        st.markdown(message["content"])


st.session_state.setdefault("messages", [])
st.session_state.setdefault("department", None)


def select_department() -> None:
    st.session_state["department"] = st.session_state["perspective_pills"]


def reset_conversation() -> None:
    st.session_state["messages"] = []
    st.session_state["department"] = None
    st.session_state.pop("perspective_pills", None)
    st.session_state.pop("pending_question", None)


def queue_question(question: str) -> None:
    st.session_state["pending_question"] = question


def show_example(department: str, key: str) -> None:
    question = PERSONAS[department]["question"]
    st.button(
        f"{department} · {question}", key=key,
        icon=":material/arrow_outward:", width="stretch",
        on_click=queue_question, args=(question,),
    )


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
    st.caption(
        "Independent educational demo. Stakeholder personas are fictional. "
        "Guided examples use saved answers grounded in historical Olist data."
    )
    st.markdown(f"[Read the case study]({PROJECT_URL}/README.md)")


messages = st.session_state["messages"]
pending_question = st.session_state.pop("pending_question", None)
question = None

if not messages and not pending_question:
    department = st.session_state["department"]
    if "perspective_pills" not in st.session_state:
        st.session_state["perspective_pills"] = department

    with st.container(key="welcome"):
        st.html(welcome_greeting(department))
        with st.container(key="perspectives", horizontal=True, horizontal_alignment="center"):
            st.pills(
                "Stakeholder perspective",
                options=list(PERSONAS),
                selection_mode="single",
                key="perspective_pills",
                label_visibility="collapsed",
                wrap=True,
                on_change=select_department,
            )
        question = st.chat_input(
            "Enter an example question…",
            key="landing_chat",
            max_chars=MAX_QUESTION_LENGTH,
        )
        with st.container(key="starter"):
            st.caption("Try an example")
            for example_department in [department] if department else ["Sales", "Marketing"]:
                show_example(example_department, f"welcome_example_{example_department}")
        st.html('<p class="demo-note">Guided demo · Saved answers with historical Olist data</p>')

    if question and question.strip():
        queue_question(question)
        st.rerun()
else:
    with st.container(key="conversation_header"):
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            st.html(
                f'<div class="conversation-brand">{MARK}'
                '<div>Enterprise Analytics Copilot <span class="conversation-mode">Guided demo</span></div></div>'
            )
            st.button("New chat", icon=":material/add:", on_click=reset_conversation)
    for message in messages:
        if message["role"] == "assistant":
            show_assistant_message(message)
        else:
            show_user_message(message)

    if messages and not pending_question:
        latest = messages[-1]
        if latest.get("follow_up"):
            st.button(
                latest["follow_up"], key="saved_follow_up", on_click=queue_question,
                args=(latest["follow_up"],), icon=":material/arrow_outward:",
            )
        if latest.get("suggest_examples"):
            with st.container(key="starter"):
                for example_department in ("Sales", "Marketing"):
                    show_example(example_department, f"chat_example_{example_department}")

    typed = st.chat_input(
        "Enter an example or supported follow-up…",
        key="conversation_chat", max_chars=MAX_QUESTION_LENGTH,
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
            prior_questions = [message["content"] for message in messages if message["role"] == "user"]
            answer = demo_answer(question, prior_questions)
        except (duckdb.Error, OSError, RuntimeError, subprocess.SubprocessError, ValueError):
            LOGGER.exception("Copilot analysis failed")
            st.error("Analysis is temporarily unavailable. Try again in a moment.")
            st.stop()

        messages.extend([
            user_message,
            {"role": "assistant", "turn": turn, **answer},
        ])
        st.rerun()
