"""Flavie / Marketing Performance Agent — stakeholder prototype v0.2.

Numerical decisions are delegated to tested Python models. AI is optional.
"""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

import streamlit as st

from src.dashboard_reporting import (
    campaign_evidence, overview_evidence, recommendation_evidence,
    scenario_bundle, scenario_channel_rows, scenario_rows, validate_manual_scenarios,
)
from src.flavie_ai import configured as flavie_ready, generate as flavie_generate
from src.flavie_mode import current_mode, guarded_generate
from src.flavie_budget_assessment import build_budget_assessment_from_bundle
from src.streamlit_budget_adapter import channel_capacities
from src.flavie_snapshot_store import load_snapshot, snapshot_path
from src.flavie_storytelling import split_flavie_story
from src.scenario_excel import scenario_excel_bytes
from src.streamlit_budget_adapter import (
    CHANNELS, OBJECTIVE_LABELS, campaign_history, channel_history, load_inputs,
)


st.set_page_config(page_title="Marketing Performance Agent | Flavie", page_icon="📊", layout="wide")


st.html(Path(__file__).with_name("flavie.css"))


def story_columns(sections):
    """Present the existing assessment in the reference's three-column layout."""
    labels = {
        "key finding": "What the data shows",
        "business implication": "How to read it",
        "recommended action": "Suggested next step",
    }
    if not sections:
        return
    for column, (title, body) in zip(st.columns(len(sections)), sections):
        with column:
            label = labels.get(title.strip().rstrip(":").lower(), title)
            st.html(f'<div class="flavie-story-label">{escape(label)}</div>')
            st.write(body)


def research_notice():
    st.html("""
    <details class="flavie-disclosure">
      <summary><strong>Research prototype.</strong> All data are synthetic.
        Results show historical associations and modeled outcomes.</summary>
      <p>Spend-response models do not estimate causal lift. CRM sales in scenarios
        are eventual acquisition-cohort outcomes, not revenue booked during the
        30-day planning period.</p>
    </details>
    """)


def performance_chart(rows, category, measure, *, signed=False):
    """Apply the reference's palette to the existing native Streamlit chart."""
    chart_rows = [
        {
            category: row[category],
            measure: row[measure],
            "Bar colour": "#c2410c" if signed and row[measure] < 0
            else "#1d6fd6" if signed else "#0f766e",
        }
        for row in rows
    ]
    st.bar_chart(chart_rows, x=category, y=measure, color="Bar colour", horizontal=True)


def eur(value, decimals=0):
    return f"€{float(value):,.{decimals}f}"


@st.cache_data(show_spinner=False)
def cached_inputs():
    return load_inputs()


def facts_box(facts, intro="Verified evidence"):
    with st.expander(intro, expanded=True):
        for item in facts:
            st.markdown(f"**{item['id']}** · {item['text']}")


@st.cache_data(ttl=21600, show_spinner=False)
def _flavie_cached_generate(kind: str, evidence_signature: str, generation: int, policy_version: str = "executive-storytelling-v1"):
    """Share completed synthetic-data analyses across sessions for six hours.

    `evidence_signature` is the complete, sorted evidence JSON. A change to
    the source figures makes a new cache key. The generation counter lets
    the stakeholder request an explicit fresh analysis.
    """
    return guarded_generate(
        kind,
        json.loads(evidence_signature),
        flavie_generate,
    )


def flavie_panel(kind, evidence, unique_key, title, active=True):
    """Automatically analyze the visible tab and retry a transient failure ONCE.

    Never rerun indefinitely on errors. Successful results are cached using the
    existing six-hour cache keyed by the full evidence payload.
    """
    from src.flavie_retry_policy import is_retryable_flavie_error, safe_error_label

    st.markdown(f"#### {title}")
    # Public Demo Mode reads validated historical snapshots only.
    # No Gemini requests are permitted in this branch.
    if current_mode() == "demo":

        if kind == "executive_overview":
            snapshot_key = "executive_overview"
        elif kind == "campaign_investigation":
            snapshot_key = unique_key.lower()
        else:
            snapshot_key = None

        saved = None
        review = {}
        snapshot_error = False

        if snapshot_key is not None:
            try:
                # Verifies the saved assessment against current evidence.
                saved = load_snapshot(
                    kind,
                    snapshot_key,
                    evidence,
                )

                if saved is not None:
                    metadata = json.loads(
                        snapshot_path(snapshot_key).read_text(
                            encoding="utf-8"
                        )
                    )
                    review = metadata.get("review") or {}

            except (OSError, ValueError, KeyError, TypeError) as exc:
                snapshot_error = True
                print(
                    f"[Flavie Demo] {snapshot_key}: "
                    f"{type(exc).__name__}",
                    flush=True,
                )

        if saved is not None:
            sections = split_flavie_story(saved["summary"])

            if len(sections) == 3:
                story_columns(sections)

                if review.get("origin") == "analyst_authored":
                    st.caption(
                        "Analyst-authored assessment, validated against "
                        "synthetic historical evidence. "
                        "No live Gemini requests."
                    )
                elif review.get("status") == "human_reviewed":
                    st.caption(
                        "Gemini-generated, human-reviewed historical "
                        "assessment. No live Gemini requests."
                    )
                else:
                    st.caption(
                        "Saved, evidence-validated historical assessment. "
                        "No live Gemini requests."
                    )
            else:
                st.warning(
                    "Saved assessment has an unexpected storytelling "
                    "format. Supporting evidence is available below."
                )

        elif snapshot_error:
            st.warning(
                "The saved assessment could not be verified. "
                "Supporting historical evidence remains available."
            )
        else:
            st.info(
                "No saved historical assessment is available "
                "for this selection."
            )

        with st.expander(
            "Supporting evidence and exact figures",
            expanded=False,
        ):
            for item in evidence:
                st.markdown(
                    f"**{item['id']}** · {item['text']}"
                )

            if saved is not None:
                st.caption(
                    "Evidence cited: "
                    + ", ".join(saved["evidence_ids"])
                )

        return
    signature = json.dumps(evidence, sort_keys=True, ensure_ascii=False)
    cache_key = f"flavie_story_{unique_key}"
    failure_key = f"flavie_failed_story_{unique_key}"
    generation_key = f"flavie_generation_story_{unique_key}"

    prior = st.session_state.get(cache_key)
    valid_cache = (
        isinstance(prior, dict)
        and prior.get("evidence") == signature
        and isinstance(prior.get("result"), dict)
    )
    failure = st.session_state.get(failure_key)
    failed_here = isinstance(failure, dict) and failure.get("evidence") == signature

    if active and flavie_ready():
        refresh = valid_cache and st.button(
            "Refresh Flavie's assessment", key=f"refresh_flavie_{unique_key}"
        )
        manual_retry = (
            not valid_cache and failed_here and st.button(
                "Retry Flavie's assessment", key=f"retry_flavie_{unique_key}"
            )
        )
        # First visit: generate automatically. A previous hard failure is not
        # retried every time Streamlit reruns; user may request a manual retry.
        should_generate = refresh or (not valid_cache and (not failed_here or manual_retry))
        if should_generate:
            generation = int(st.session_state.get(generation_key, 0))
            if refresh:
                generation += 1
                st.session_state[generation_key] = generation
            last_exc = None
            with st.spinner("Flavie is reviewing the selected evidence..."):
                for attempt in range(2):
                    try:
                        result = _flavie_cached_generate(kind, signature, generation, "executive-storytelling-v1")
                        if not isinstance(result, dict) or not isinstance(result.get("summary"), str):
                            raise ValueError("Flavie returned an invalid narrative object")
                        st.session_state[cache_key] = {
                            "evidence": signature, "result": result,
                        }
                        st.session_state.pop(failure_key, None)
                        prior = st.session_state[cache_key]
                        valid_cache = True
                        last_exc = None
                        break
                    except Exception as exc:
                        last_exc = exc
                        # Log the *type* and a safe validation label, not the
                        # entire request or any credentials.
                        print(
                            f"[Flavie] {kind}/{unique_key} attempt {attempt+1} "
                            f"failed: {safe_error_label(exc)}",
                            flush=True,
                        )
                        if attempt or not is_retryable_flavie_error(exc):
                            break
            if last_exc is not None:
                message = safe_error_label(last_exc)
                st.session_state[failure_key] = {
                    "evidence": signature,
                    "error": message,
                }
                failed_here = True
                st.warning(
                    "Flavie's automatic assessment did not pass validation or "
                    "the Gemini request failed. The source figures are still available."
                )
                st.caption(f"Diagnostic: {message}. Use Retry to request another assessment.")

    if valid_cache:
        st.markdown("**" + {
            "executive_overview": "Flavie's executive assessment",
            "campaign_investigation": "Flavie's campaign assessment",
            "budget_recommendation": "Flavie's budget allocation assessment",
        }.get(kind, "Flavie's assessment") + "**")
        # The numeric validator runs before this purely presentational split.
        story_columns(split_flavie_story(prior["result"]["summary"]))
        st.caption(
            "Gemini interpretation of synthetic, verified evidence. "
            "Root causes and modeled returns remain unproven."
        )
    elif not flavie_ready():
        st.caption("Flavie is not configured in this Streamlit process. Verified data are shown below.")
    elif failed_here:
        # A failed request is paused, not silently retried on every widget update.
        st.caption(
            "The previous automatic request failed for this channel. "
            "Use Retry if needed; see the terminal for diagnostic details."
        )
    else:
        st.caption("Verified figures are available below.")

    with st.expander("Supporting evidence and exact figures", expanded=False):
        for item in evidence:
            st.markdown(f"**{item['id']}** · {item['text']}")
        if valid_cache:
            st.caption("Evidence cited by Flavie: " + ", ".join(
                prior["result"].get("evidence_ids", [])
            ))





st.html("""
<div class="flavie-brand">
  <span class="flavie-mark" aria-hidden="true">F</span>
  <div>
    <h1>Marketing Performance Agent</h1>
    <p>Flavie · Marketing Performance AI Analyst · Synthetic marketing + Salesforce-style CRM case study</p>
  </div>
</div>
""")

try:
    data = cached_inputs()
    history = channel_history(data)
except (OSError, ValueError, KeyError) as exc:
    st.error(f"Could not load validated project inputs: {exc}")
    st.stop()

report_tab, investigation_tab, budget_tab = st.tabs([
    "Performance Overview", "Campaign Investigation", "Budget Simulator"
], on_change="rerun", key="flavie_active_tab")

with report_tab:
    research_notice()
    st.subheader("Historical marketing performance")
    st.caption("Marketing acquisition: January–June 2026. Synthetic CRM acquisition-cohort outcomes observed through September 2026.")
    spend = sum(r["Spend (€)"] for r in history)
    ecom = sum(r["Ecommerce revenue (€)"] for r in history)
    crm = sum(r["CRM won revenue (€)"] for r in history)
    cont = sum(r["Indicative contribution (€)"] for r in history)
    kpis = [("Marketing spend", spend), ("Ecommerce revenue", ecom),
            ("CRM closed-won revenue", crm), ("Associated revenue", ecom + crm),
            ("Indicative contribution", cont)]
    with st.container(key="overview-metrics"):
        cols = st.columns(len(kpis))
        for col, (label, value) in zip(cols, kpis):
            col.metric(label, eur(value))
    st.caption("Associated revenue combines distinct ecommerce and CRM streams. Indicative contribution excludes unmodeled costs and awareness effects.")

    with st.container(key="overview-assessment"):
        flavie_panel("executive_overview", overview_evidence(history), "overview",
                     "Flavie's Executive Summary", active=report_tab.open)
    st.divider()
    st.subheader("Channel performance")
    with st.container(key="channel-chart"):
        measure = st.radio("View performance", [
            "Spend (€)", "Associated revenue (€)", "Indicative contribution (€)",
            "Ecommerce revenue (€)", "CRM won revenue (€)", "Purchases",
            "Marketing leads", "CRM-captured leads", "Opportunities",
        ], horizontal=True)
        performance_chart(history, "Channel", measure, signed="contribution" in measure)
    st.markdown("**Detailed channel results**")
    st.dataframe(history, hide_index=True, width='stretch')
    st.caption("Historical channel averages and direct ROAS alone cannot prove incremental profitability or the value of awareness advertising.")

with investigation_tab:
    research_notice()
    st.subheader("Campaign-level performance investigation")
    channel = st.selectbox("Select any channel", list(CHANNELS), index=list(CHANNELS).index("Paid Social"))
    campaigns = campaign_history(data, channel)
    negative = [r for r in campaigns if r["Indicative contribution (€)"] < 0]
    c1, c2, c3 = st.columns(3)
    c1.metric("Campaigns", len(campaigns))
    c2.metric("Negative contributors", len(negative))
    c3.metric("Indicative contribution", eur(sum(r["Indicative contribution (€)"] for r in campaigns)))
    with st.container(key="campaign-assessment"):
        flavie_panel("campaign_investigation", campaign_evidence(campaigns, channel),
                     f"campaign_{channel.replace(' ', '_')}", "Flavie's Campaign Assessment", active=investigation_tab.open)
    st.markdown("#### Campaign evidence")
    with st.container(key="campaign-chart"):
        performance_chart(campaigns, "Campaign", "Indicative contribution (€)", signed=True)
    st.dataframe(campaigns, hide_index=True, width='stretch')
    st.caption("These synthetic acquisition-cohort measures do not measure brand lift, unmodeled CRM sales costs, or causal incrementality.")

with budget_tab:
    research_notice()
    st.subheader("Shared incremental budget simulator")
    st.write("Set one overall additional budget, choose eligible channels and compare up to **three named manual allocations** against the model's recommendation.")
    plan_column, scenarios_column = st.columns([1, 2], gap="large")
    with plan_column:
        plan_inputs = st.container(key="plan-inputs")
        with st.expander("Restore previously saved scenario inputs (JSON)"):
            import_file = st.file_uploader("Upload a previous saved-plan JSON", type=["json"], key="import_scenario_plan")
            if st.button("Restore into scenario editor", disabled=(import_file is None)):
                try:
                    incoming = json.loads(import_file.getvalue().decode("utf-8"))
                    if not isinstance(incoming, dict):
                        raise ValueError("Invalid plan format")
                    allowed = incoming["eligible_channels"]
                    saved_budget = int(incoming["budget_eur"])
                    saved_months = int(incoming["planning_months"])
                    objective = incoming["objective"]
                    plans = incoming["manual_scenarios"]
                    if not (100 <= saved_budget <= 150000 and 1 <= saved_months <= 8):
                        raise ValueError("Saved budget or horizon is outside supported limits")
                    if objective not in OBJECTIVE_LABELS.values():
                        raise ValueError("Unsupported saved business objective")
                    validate_manual_scenarios(saved_budget, allowed, plans)
                    st.session_state["budget_input"] = saved_budget
                    st.session_state["months_input"] = saved_months
                    st.session_state["objective_input"] = next(k for k,v in OBJECTIVE_LABELS.items() if v == objective)
                    st.session_state["eligible_input"] = allowed
                    for i in range(3):
                        saved = plans[i] if i < len(plans) else None
                        st.session_state[f"sc{i}_enabled"] = bool(saved)
                        st.session_state[f"sc{i}_name"] = saved["name"] if saved else f"Scenario {chr(65+i)}"
                        for channel_name in CHANNELS:
                            key = f"sc{i}_{channel_name.replace(' ', '_')}"
                            st.session_state[key] = int(saved["allocations"].get(channel_name, 0)) if saved else 0
                    st.session_state["saved_plan"] = incoming
                    st.session_state.pop("latest_bundle", None)
                    st.rerun()
                except (KeyError, TypeError, ValueError, UnicodeDecodeError, StopIteration) as exc:
                    st.error(f"Could not restore scenario file: {exc}")
        with plan_inputs:
            st.markdown("### Plan inputs")
            st.session_state.setdefault("budget_input", 50000)
            st.session_state.setdefault("months_input", 1)
            st.session_state.setdefault("objective_input", list(OBJECTIVE_LABELS)[0])
            st.session_state.setdefault("eligible_input", ["Paid Search", "Paid Social", "Retail Media"])
            budget = st.number_input("Additional marketing budget (€)", min_value=100, max_value=150000,
                                     step=1000, key="budget_input")
            months = st.number_input("Planning horizon (months)", min_value=1, max_value=8, step=1, key="months_input")
            if months > 1:
                st.warning("The current response model supports a representative 30-day planning period only. "
                           "An eight-month forecast needs month-by-month seasonality, response and CRM sales-cycle modeling. "
                           "Comparisons are disabled until the longer-horizon model is validated.")
            else:
                st.caption("Planning basis: 30-day representative historical context. Not a dated future forecast.")
            objective_label = st.selectbox("Investment objective", list(OBJECTIVE_LABELS), key="objective_input")
            selected = st.multiselect("Eligible paid channels", list(CHANNELS), key="eligible_input")
            safe_capacities = channel_capacities(data, selected) if selected else {}
            st.caption("Unselected channels receive no additional funding. Salesforce CRM sales are modeled outcomes, not a separate investment channel.")
            if not selected:
                st.warning("Select at least one eligible channel before creating scenarios.")

    with scenarios_column:
        comparison_panel = st.empty()
        st.markdown("### Manual investment scenarios")
        st.caption("Name and save up to three plans. Enter channel allocations; unused cash is allowed. "
                   "The name and allocations are saved for this browser session and can be downloaded as JSON.")
        current = []
        capacity_exceeded = False
        for i, letter in enumerate(("A", "B", "C")):
            with st.expander(f"Scenario {letter}", expanded=(i == 0)):
                st.session_state.setdefault(f"sc{i}_enabled", i == 0)
                st.session_state.setdefault(f"sc{i}_name", f"Scenario {letter}")
                enabled = st.checkbox("Include this scenario", key=f"sc{i}_enabled")
                name = st.text_input("Scenario name", key=f"sc{i}_name", max_chars=60)
                entered = {}
                if enabled and selected:
                    cols = st.columns(min(len(selected), 3))
                    for j, channel_name in enumerate(selected):
                        defaults = {"Paid Search": 30000, "Paid Social": 10000, "Retail Media": 10000} if i == 0 else {}
                        with cols[j % len(cols)]:
                            widget_key = f"sc{i}_{channel_name.replace(' ', '_')}"
                            st.session_state.setdefault(widget_key, defaults.get(channel_name, 0))
                            entered[channel_name] = st.number_input(
                                f"{channel_name} (€)", min_value=0, max_value=150000,
                                step=100, key=widget_key,
                            )

                            capacity = safe_capacities[channel_name]

                            st.caption(
                                f"Model-supported capacity: €{capacity:,.2f}"
                            )

                            if entered[channel_name] > capacity:
                                capacity_exceeded = True
                                excess = entered[channel_name] - capacity

                                st.warning(
                                    f"Allocation exceeds supported capacity "
                                    f"by {eur(excess)}."
                                )
                    total = sum(entered.values())
                    st.caption(f"Manual allocation {eur(total)} / {eur(budget)} · Unallocated {eur(budget-total)}")
                    if total > budget:
                        st.warning("This scenario exceeds the single shared budget.")
                if enabled:
                    current.append({"name": name.strip(), "allocations": entered})

        if st.button(
            "Save named scenarios",
            disabled=(not selected or months > 1 or capacity_exceeded),
        ):
            try:
                validate_manual_scenarios(budget, selected, current)
                st.session_state["saved_plan"] = {
                    "budget_eur": budget, "planning_months": months,
                    "objective": OBJECTIVE_LABELS[objective_label],
                    "eligible_channels": list(selected), "manual_scenarios": current,
                }
                st.session_state.pop("latest_bundle", None)
                st.success(f"Saved {len(current)} scenario(s) in this browser session.")
            except (ValueError, ArithmeticError) as exc:
                st.error(f"Cannot save scenarios: {exc}")
        plan = st.session_state.get("saved_plan")

        plan_is_current = bool(plan) and (
            plan["budget_eur"] == budget
            and plan["planning_months"] == months
            and plan["objective"] == OBJECTIVE_LABELS[objective_label]
            and plan["eligible_channels"] == selected
            and plan["manual_scenarios"] == current
        )
        if plan:
            st.download_button("Download saved scenario inputs (JSON)",
                data=json.dumps(plan, indent=2), file_name="flavie_saved_scenarios.json",
                mime="application/json")
            st.caption("Downloaded JSON persists after the browser session ends; session-state saves alone do not.")
        if not plan_is_current:
            st.warning(
                "Current inputs differ from the saved scenarios, "
                "including possible changes to manual allocations. "
                "Save named scenarios again before comparing."
            )
        elif st.button(
            "Compare saved scenarios",
            type="primary",
            disabled=(months != 1),
        ):

                try:
                    with st.spinner("Running validated Python budget scenarios..."):
                        bundle = scenario_bundle(data, plan["budget_eur"], plan["eligible_channels"],
                                                 plan["objective"], plan["manual_scenarios"])
                    st.session_state["latest_bundle"] = bundle
                except (ValueError, ArithmeticError, AssertionError, KeyError) as exc:
                    st.error(f"The budget engine rejected a scenario: {exc}")
                    st.session_state.pop("latest_bundle", None)

        bundle = (
        st.session_state.get("latest_bundle")
        if plan_is_current
        else None
        )
    if bundle:
        with comparison_panel.container():
            with st.container(key="scenario-comparison"):
                st.divider()
                st.markdown("### Scenario comparison — 30-day model")
                st.caption(f"Shared budget: {eur(bundle['requested_additional_budget_eur'])} · Objective: {bundle['objective']}. "
                           "All displayed scenarios use the same eligible channels and model assumptions.")
                comparisons = scenario_rows(bundle)
                st.dataframe(comparisons, hide_index=True, width='stretch')
                which = st.selectbox("Inspect a scenario", [r["Scenario"] for r in comparisons])
                channel_rows = scenario_channel_rows(bundle, which)
                col_a, col_b = st.columns(2)
                with col_a:
                    st.markdown("**Additional budget by channel**")
                    performance_chart(channel_rows, "Channel", "Additional budget (€)")
                with col_b:
                    metric = st.selectbox("Projected channel outcome", [
                        "Indicative contribution (€)", "Ecommerce revenue (€)",
                        "Eventual CRM revenue (€)", "Projected purchases", "Projected marketing leads",
                    ])
                    performance_chart(channel_rows, "Channel", metric, signed="contribution" in metric)
                st.dataframe(channel_rows, hide_index=True, width='stretch')
                if current_mode() == "demo":
                    assessment = build_budget_assessment_from_bundle(bundle)

                    st.markdown("#### Budget Assessment — Python Model")
                    st.caption(
                        "Calculated dynamically from the current saved scenario results. "
                        "No Gemini API requests are made."
                    )

                    st.markdown("**Key finding**")
                    st.write(assessment["key_finding"])

                    st.markdown("**Business implication**")
                    st.write(assessment["business_implication"])

                    st.markdown("**Recommended action**")
                    st.write(assessment["recommended_action"])

                else:
                    flavie_panel(
                        "budget_recommendation",
                        recommendation_evidence(bundle),
                        "budget_recommendation",
                        "Why Flavie's Model Recommended This Allocation",
                        active=budget_tab.open,
                    )

                st.caption(
                    "Budget allocations are calculated by a constrained Python "
                    "heuristic. Gemini provides additional interpretation only "
                    "in local Live Mode."
                )
                st.download_button("Export all scenarios to Excel (.xlsx)",
                                   data=scenario_excel_bytes(bundle),
                                   file_name="flavie_marketing_scenario_comparison.xlsx",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                st.download_button("Export comparison JSON", data=json.dumps(bundle, indent=2),
                                   file_name="flavie_budget_comparison.json", mime="application/json")
                with st.expander("Methodology and limitations"):
                    for limitation in bundle["limitations"]:
                        st.write("• " + limitation)
