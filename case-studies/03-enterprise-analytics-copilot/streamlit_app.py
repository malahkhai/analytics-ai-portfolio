"""Enterprise Analytics Copilot — stakeholder-first Streamlit portfolio demo."""

import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

from rag_answer import (
    MAX_QUESTION_LENGTH,
    MAX_SESSION_QUESTIONS,
    answer_question,
)
from chart_evidence import build_charts


st.set_page_config(
    page_title="Enterprise Analytics Copilot",
    page_icon="📊",
    layout="centered",
    initial_sidebar_state="collapsed",
)

PERSONAS = {
    "Sales": {
        "name": "Alex", "role": "VP Sales",
        "question": "Compare Organic Search and Paid Search. Which generated more closed deals and which had the higher lead-to-win rate?",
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

# A restrained, warm editorial theme inspired by the reference image.
# No Claude branding, external assets, or React dependencies are used.
st.markdown("""
<style>
.stApp {background: #FAF9F5; color: #292824;}
[data-testid="stHeader"] {background: transparent;}
[data-testid="stSidebar"] {background: #F1EEE7;}
.block-container {max-width: 930px; padding-top: 1.8rem;}
.hero {text-align: center; padding-top: clamp(3rem, 11vh, 7rem);}
.hero-mark {color: #C9694B; font-size: 3.2rem; line-height: 1; margin-bottom: 1.65rem;}
.hero-greeting {font-family: Georgia, 'Times New Roman', serif; font-size: clamp(2.1rem, 4vw, 3.1rem); color: #2C2926; line-height: 1.22; font-weight: normal;}
.hero-name {text-decoration: underline; text-decoration-color: #C9694B; text-underline-offset: 9px; text-decoration-thickness: 2px;}
.hero-role {font-size: .99rem; color: #777169; margin: 1.25rem 0 1.8rem;}
.role-carousel {position:relative; height: 118px;}
.role-slide {position:absolute; inset:0; opacity:0; animation:role-cycle 36s infinite;}
.role-slide:nth-child(1) {animation-delay:0s;}
.role-slide:nth-child(2) {animation-delay:6s;}
.role-slide:nth-child(3) {animation-delay:12s;}
.role-slide:nth-child(4) {animation-delay:18s;}
.role-slide:nth-child(5) {animation-delay:24s;}
.role-slide:nth-child(6) {animation-delay:30s;}
@keyframes role-cycle {0%, 14% {opacity:1;} 17%, 100% {opacity:0;}}
@media (prefers-reduced-motion: reduce) {.role-slide {animation:none;} .role-slide:first-child {opacity:1;}}
.hero-subtitle {font-size: .97rem; color: #76716B; margin: 0 0 2.1rem;}
.hero-footer {text-align:center; color:#8A847D; font-size:.78rem; margin-top:.85rem;}
.brand {font-size:.87rem; font-weight:650; letter-spacing:.02em; color:#69635E;}
[data-testid="stChatInput"] {border-radius: 17px;}
[data-testid="stChatMessage"] {background: transparent;}
</style>
""", unsafe_allow_html=True)


def greeting_for_paris() -> str:
    hour = datetime.now(ZoneInfo("Europe/Paris")).hour
    return "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"


def relevant_charts(question: str) -> list[dict]:
    text = question.lower()
    if any(term in text for term in ("roas", "cac", "ad spend", "headcount", "staff retention")):
        return []
    supported = ("deal", "conversion", "lead-to-win", "seller value", "item value", "sales")
    if not any(term in text for term in supported):
        return []
    return build_charts(question)


def show_assistant_message(message: dict) -> None:
    st.markdown(message["content"])
    for chart in message.get("charts", []):
        st.markdown(f"**{chart['title']}**")
        st.bar_chart(chart["rows"], x="Channel", y=chart["title"], horizontal=True)
        st.caption(f"Verified SQL source: `{chart['source']}`")
    st.caption("Historical Olist data · Observational evidence, not causal attribution")


st.session_state.setdefault("messages", [])
st.session_state.setdefault("department", "Sales")
st.session_state.setdefault("persona_selected", False)


def select_persona():
    st.session_state["persona_selected"] = True

with st.sidebar:
    st.markdown("### Enterprise Analytics Copilot")
    st.caption("Project 03 · Analytics & AI Agent Portfolio")
    st.divider()
    st.markdown("**Available evidence**")
    st.write("📚 KPI & methodology documents")
    st.write("🗄️ Olist acquisition SQL results")
    st.write("📊 SQL-verified comparisons")
    st.caption("HR metrics and advertising spend are not available in the current data.")
    st.divider()
    st.markdown("**Data attribution**")
    st.markdown(
        "Olist datasets on Kaggle: [Brazilian E-Commerce Public Dataset by Olist (v2)]"
        "(https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce); "
        "[Marketing Funnel by Olist (v2)]"
        "(https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist)."
    )
    st.markdown(
        "[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)"
    )
    st.markdown(
        "[Full data license notice](https://github.com/malahkhai/analytics-ai-portfolio/blob/main/case-studies/03-enterprise-analytics-copilot/DATA_LICENSE.md)"
    )
    st.caption(
        "Derived here: lead, deal, seller and order joins; delivered post-win item "
        "values aggregated by lead origin. Item value is not platform revenue."
    )
    st.caption("Free, independent educational demo · no paid access or commercial service.")
    st.divider()
    if st.button("Start new conversation", use_container_width=True):
        st.session_state["messages"] = []
        st.rerun()
    st.caption("Synthetic demo personas · Public historical Olist data · Independent portfolio case study")

question = None

if not st.session_state["messages"]:
    active = st.session_state["department"]
    persona = PERSONAS[active]

    if st.session_state["persona_selected"]:
        persona_html = (
            f'<div class="hero-greeting">{greeting_for_paris()}, '
            f'<span class="hero-name">{persona["name"]}</span></div>'
            f'<div class="hero-role">{persona["role"]} · Fictional stakeholder persona</div>'
        )
    else:
        slides = "".join(
            f'<div class="role-slide"><div class="hero-greeting">'
            f'{greeting_for_paris()}, <span class="hero-name">{item["name"]}</span>'
            f'</div><div class="hero-role">{item["role"]} · Fictional stakeholder persona</div></div>'
            for item in PERSONAS.values()
        )
        persona_html = f'<div class="role-carousel">{slides}</div>'

    st.markdown(
        f'<div class="hero"><div class="hero-mark">✳</div>{persona_html}'
        '<div class="hero-subtitle">Ask a business question. Get evidence, sources and charts.</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    _, center_column, _ = st.columns([1, 4, 1])
    with center_column:
        with st.container():
            typed = st.chat_input(
                "Ask about seller acquisition, sales performance or data limitations...",
                key="landing_chat",
            )

        st.markdown(
            "<div class='hero-footer'>Explore a stakeholder perspective</div>",
            unsafe_allow_html=True,
        )
        department = st.pills(
            "Department",
            options=list(PERSONAS),
            selection_mode="single",
            key="department",
            label_visibility="collapsed",
            on_change=select_persona,
        )
        if department is None:
            department = "Sales"
        current_persona = PERSONAS[department]

        st.caption(f"Example question for {current_persona['role']}:")
        clicked_example = st.button(
            f"↗ {current_persona['question']}",
            key="example_question",
            use_container_width=True,
        )
        st.markdown(
            "<div class='hero-footer'>Answers use retrieved documents and approved SQL analysis. "
            "Financial and personnel metrics are limited by the source data.</div>",
            unsafe_allow_html=True,
        )
    question = current_persona["question"] if clicked_example else typed
else:
    st.markdown("<div class='brand'>✳ &nbsp; Enterprise Analytics Copilot</div>", unsafe_allow_html=True)
    for message in st.session_state["messages"]:
        with st.chat_message(message["role"]):
            if message["role"] == "assistant":
                show_assistant_message(message)
            else:
                st.markdown(message["content"])
    question = st.chat_input("Ask a follow-up question...", key="conversation_chat")

if question and question.strip():
    question = question.strip()
    user_turn_count = sum(
        message["role"] == "user"
        for message in st.session_state["messages"]
    )
    if len(question) > MAX_QUESTION_LENGTH:
        st.error(f"Keep each question under {MAX_QUESTION_LENGTH} characters.")
        st.stop()
    if user_turn_count >= MAX_SESSION_QUESTIONS:
        st.warning(
            "This conversation reached its demo limit. Start a new conversation "
            "to continue."
        )
        st.stop()

    conversation_history = [
        dict(message) for message in st.session_state["messages"]
    ]
    st.session_state["messages"].append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        try:
            with st.spinner("Retrieving documents and SQL evidence..."):
                answer = answer_question(
                    question,
                    conversation_history=conversation_history,
                )
                charts = relevant_charts(question)
            response = {"role": "assistant", "content": answer, "charts": charts}
            show_assistant_message(response)
            st.session_state["messages"].append(response)
        except (FileNotFoundError, RuntimeError, ValueError) as error:
            st.error(f"Analysis unavailable: {error}")
            st.stop()
    st.rerun()
