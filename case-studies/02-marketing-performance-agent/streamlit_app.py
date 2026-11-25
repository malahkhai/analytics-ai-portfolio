"""Flavie / Marketing Performance Agent — stakeholder prototype v0.2.

Numerical decisions are delegated to tested Python models. AI is optional.
"""
from __future__ import annotations

import json
from decimal import Decimal
from html import escape
from math import log1p
from pathlib import Path

import streamlit as st

from src.dashboard_reporting import (
    allocation_status, campaign_evidence, overview_evidence, recommendation_evidence,
    scenario_bundle, scenario_channel_rows, scenario_plans, scenario_rows, validate_manual_scenarios,
)
from src.flavie_ai import configured as flavie_ready, generate as flavie_generate
from src.flavie_mode import current_mode, guarded_generate
from src.flavie_budget_assessment import build_budget_assessment_from_bundle
from src.streamlit_budget_adapter import channel_capacities, compare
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


def display_value(value, column):
    """Format the original display value using the column's units."""
    if value is None:
        return "–"
    if isinstance(value, (int, float, Decimal)):
        if "(€)" in column:
            return f"{'−' if value < 0 else ''}€{abs(value):,.2f}"
        if isinstance(value, int):
            return f"{value:,}"
        return f"{value:,.2f}"
    return str(value)


def chart_markup(rows, category, measure, *, signed=False, selectable=False):
    """Draw labeled bars on a shared zero-based scale."""
    values = [row[measure] for row in rows]
    low = min([0, *values])
    high = max([0, *values])
    span = high - low or 1
    zero = 100 * -low / span
    if signed:
        scale = max(abs(low), high) or 1
        span, zero = 2 * scale, 50
    bars = []
    for row in rows:
        value = row[measure]
        width = 100 * abs(value) / span
        left = zero - width if value < 0 else zero
        tone = "negative" if value < 0 else "positive" if signed else "neutral"
        name = escape(str(row[category]))
        amount = escape(display_value(value, measure))
        content = (
            f'<span>{name}</span><span class="flavie-track" aria-hidden="true">'
            f'<span class="flavie-zero" style="left:{zero:.5f}%"></span>'
            f'<span class="flavie-bar" style="left:{left:.5f}%;width:{width:.5f}%"></span>'
            f'</span><strong>{amount}</strong>'
        )
        if selectable:
            content = (f'<button type="button" class="flavie-bar-row {tone}" '
                       f'data-campaign="{name}" aria-pressed="false">{content}</button>')
            bars.append(f'<li>{content}</li>')
        else:
            bars.append(f'<li class="flavie-bar-row {tone}">{content}</li>')
    return (f'<ul class="flavie-bars" aria-label="{escape(measure)} by {escape(category)}">'
            + "".join(bars) + "</ul>")


def performance_chart(rows, category, measure, *, signed=False):
    st.html(chart_markup(rows, category, measure, signed=signed))


def campaign_funnel(row):
    stages = (
        ("Marketing leads", "Marketing leads"), ("CRM-captured leads", "CRM leads"),
        ("MQLs", "MQLs"), ("SQLs", "SQLs"), ("Opportunities", "Opportunities"),
        ("Won deals", "Won deals"),
    )
    largest = max(row[key] for _, key in stages)
    previous = None
    steps = []
    for label, key in stages:
        count = row[key]
        width = 100 * log1p(count) / log1p(largest) if largest else 0
        conversion = f" ({count / previous:.0%})" if previous else " (–)" if previous == 0 else ""
        steps.append(
            f'<li><span>{label}</span><span class="flavie-funnel-track" aria-hidden="true">'
            f'<span style="width:{width:.4f}%"></span></span>'
            f'<span>{count:,}<small>{conversion}</small></span></li>'
        )
        previous = count
    measure = "Indicative contribution (€)"
    contribution = row[measure]
    tone = "negative" if contribution < 0 else "positive" if contribution > 0 else ""
    return (
        f'<article data-funnel="{escape(row["Campaign"])}" hidden>'
        f'<header class="flavie-funnel-heading"><div>'
        f'<h4>{escape(row["Campaign"])} · {escape(row["Campaign name"])}</h4>'
        f'<span class="flavie-chip">{escape(row["Objective"])}</span> '
        f'<span class="flavie-chip">{escape(row["Market"])}</span></div>'
        f'<div class="flavie-funnel-total {tone}"><small>Indicative contribution</small>'
        f'<strong>{escape(display_value(contribution, measure))}</strong></div></header>'
        '<p class="flavie-evidence-label">Lead-to-win funnel · bar length on a log scale</p>'
        f'<ul class="flavie-funnel-steps">{"".join(steps)}</ul>'
        '<p class="flavie-evidence-label">Percentages show conversion from the previous stage.</p>'
        '</article>'
    )


campaign_evidence_component = st.components.v2.component(
    "flavie_campaign_evidence", html='<div class="flavie-campaign-evidence"></div>',
    isolate_styles=False,
    js="""
    export default function ({data, parentElement}) {
        const evidence = parentElement.querySelector(".flavie-campaign-evidence");
        const previous = evidence.querySelector("[data-campaign][aria-pressed=true]")?.dataset.campaign;
        if (evidence.dataset.channel !== data.channel || !evidence.firstElementChild) {
            evidence.innerHTML = data.markup;
            evidence.dataset.channel = data.channel;
        }
        const controls = [...evidence.querySelectorAll("button[data-campaign]")];
        const funnels = evidence.querySelectorAll("[data-funnel]");
        const select = id => {
            controls.forEach(button => button.setAttribute("aria-pressed", button.dataset.campaign === id));
            funnels.forEach(panel => { panel.hidden = panel.dataset.funnel !== id; });
        };
        evidence.onclick = event => {
            const target = event.target.closest("[data-campaign]");
            if (target) select(target.dataset.campaign);
        };
        select(controls.some(button => button.dataset.campaign === previous)
            ? previous : controls[0]?.dataset.campaign);
        return () => { evidence.onclick = null; };
    }
    """,
)


def show_campaign_evidence(rows, channel):
    if not rows:
        st.info("No campaign evidence is available for this channel.")
        return
    chart = chart_markup(rows, "Campaign", "Indicative contribution (€)", signed=True, selectable=True)
    columns = ("Campaign", "Campaign name", "Objective", "Market", "Spend (€)",
               "Ecommerce revenue (€)", "CRM won revenue (€)", "Indicative contribution (€)")
    table = table_markup([{column: row[column] for column in columns} for row in rows],
                         "Campaigns", selectable=True)
    funnels = "".join(campaign_funnel(row) for row in rows)
    campaign_evidence_component(key="campaign_evidence", data={
        "channel": channel,
        "markup": (
            '<div class="flavie-evidence-grid"><div class="flavie-evidence-card">'
            '<p class="flavie-evidence-label">Indicative contribution by campaign (€) · select a bar for its funnel</p>'
            f'{chart}</div><div class="flavie-evidence-card" aria-live="polite">{funnels}</div></div>'
            f'{table}'
        ),
    })


def table_markup(rows, label, *, selectable=False):
    """Render a readable, scrollable table from the unmodified results."""
    if not rows:
        return ""
    columns = list(rows[0])
    headings = "".join(f'<th scope="col">{escape(column)}</th>' for column in columns)
    parts = []
    for row in rows:
        name = escape(str(row[columns[0]]))
        row_attribute = f' data-campaign="{name}"' if selectable else ""
        row_label = (f'<button type="button" aria-pressed="false"{row_attribute}>{name}</button>'
                     if selectable else name)
        cells = [f'<th scope="row">{row_label}</th>']
        for column in columns[1:]:
            value = row.get(column)
            tone = ""
            if "contribution" in column.lower() and isinstance(value, (int, float, Decimal)):
                tone = "negative" if value < 0 else "positive" if value > 0 else ""
            cells.append(f'<td class="{tone}">{escape(display_value(value, column))}</td>')
        parts.append(f"<tr{row_attribute}>" + "".join(cells) + "</tr>")
    return (
        f'<div class="flavie-table-scroll" role="region" tabindex="0" aria-label="{escape(label)}">'
        f'<table class="flavie-table"><caption>{escape(label)}</caption>'
        f'<thead><tr>{headings}</tr></thead><tbody>{"".join(parts)}</tbody></table></div>'
    )


def results_table(rows, label):
    if rows:
        st.html(table_markup(rows, label))


def sync_input(source, target):
    st.session_state[target] = st.session_state[source]


@st.cache_data(show_spinner=False, max_entries=32)
def reference_plans(budget, channels, objective):
    report = compare(cached_inputs(), budget, list(channels), dict.fromkeys(channels, 0),
                     objective, historical_mix=True)
    return {key: report["summary"][key] for key in ("recommended", "current_mix")}


def start_from_recommendation(budget, channels, objective, scenario_index):
    try:
        recommended = reference_plans(budget, tuple(channels), objective)["recommended"]
        for channel in channels:
            key = f"sc{scenario_index}_{channel.replace(' ', '_')}"
            amount = float(recommended["channel_results"][channel]["additional_budget_eur"])
            st.session_state[key] = amount
            st.session_state[f"{key}_slider"] = amount
        st.session_state[f"sc{scenario_index}_enabled"] = True
    except (ValueError, ArithmeticError, KeyError) as exc:
        st.session_state["recommendation_editor_error"] = str(exc)


@st.cache_data(show_spinner=False, max_entries=16)
def comparison_preview(budget, channels, objective, scenarios):
    return scenario_bundle(cached_inputs(), budget, list(channels), objective, scenarios)


ALLOCATION_COLORS = {
    "Paid Search": "#0f766e", "Paid Social": "#7c3aed", "Retail Media": "#1d6fd6",
    "Affiliate": "#85602d", "Online Video": "#a74622", "Programmatic Display": "#53647e",
    "Unallocated": "#cbd5e1",
}


def allocation_overview(bundle):
    """Display the reference's aligned allocation, contribution, and delta columns."""
    budget = float(bundle["requested_additional_budget_eur"])
    channels = bundle["eligible_channels"]
    items = scenario_plans(bundle)
    measure = "Indicative contribution (€)"
    contribution_key = "modeled_incremental_indicative_contribution_eur"
    benchmark = Decimal(bundle["current_mix"][contribution_key])
    legend = "".join(
        f'<span><i style="background:{ALLOCATION_COLORS[channel]}"></i>{escape(channel)}</span>'
        for channel in [*channels, "Unallocated"]
    )
    contribution_scale = max(abs(Decimal(result[contribution_key])) for _, _, result in items) or 1
    recommended_channels = bundle["recommended"]["channel_results"]
    mix = ", ".join(
        f"{float(recommended_channels[channel]['additional_budget_eur']) / budget:.0%} to {channel}"
        for channel in channels if float(recommended_channels[channel]["additional_budget_eur"]) > 0
    )
    cash = float(bundle["recommended"]["unallocated_budget_eur"])
    mix_text = (f"The model allocates {mix}." if mix else "The model leaves the budget unallocated.")
    if mix and cash:
        mix_text += f" {eur(cash, 2)} remains unallocated."
    plans = []
    for plan_id, name, result in items:
        allocations = {
            channel: float(result["channel_results"][channel]["additional_budget_eur"])
            for channel in channels
        }
        allocations["Unallocated"] = float(result["unallocated_budget_eur"])
        summary = " · ".join(
            f"{channel} {display_value(amount, measure)}" for channel, amount in allocations.items()
        )
        bars = "".join(
            f'<span style="width:{100 * amount / budget:.5f}%;background:{ALLOCATION_COLORS[channel]}"></span>'
            for channel, amount in allocations.items()
        )
        contribution = Decimal(result[contribution_key])
        delta = contribution - benchmark
        difference = "Benchmark" if plan_id == "current_mix" else f"{display_value(delta, measure)} vs current mix"
        budget_label = (
            f"{eur(result['allocated_additional_budget_eur'], 2)} allocated · "
            f"{eur(result['unallocated_budget_eur'], 2)} unallocated"
        )
        tone = "negative" if delta < 0 else "positive" if delta > 0 else ""
        width = 100 * abs(contribution) / contribution_scale
        fill = "#c2410c" if contribution < 0 else "#0f766e"
        plans.append(
            f'<div class="flavie-allocation-plan"><div><strong>{escape(name)}</strong>'
            f'<small>{budget_label}</small><small>{escape(summary)}</small></div>'
            f'<div class="flavie-allocation-track" aria-hidden="true">{bars}</div>'
            f'<div><strong>{display_value(contribution, measure)}</strong>'
            f'<div class="flavie-contribution-track" aria-hidden="true">'
            f'<span style="width:{width:.4f}%;background:{fill}"></span></div></div>'
            f'<small class="{tone}">{difference}</small></div>'
        )
    st.html(
        '<div class="flavie-allocation-intro">'
        '<div class="flavie-card-heading"><strong>Projected indicative contribution · 1 month</strong>'
        '<span class="flavie-chip">Validated response model</span></div>'
        f'<p>{escape(mix_text)}</p><p>The current mix follows historical spend shares '
        'across eligible channels. Funds above a channel’s limit stay unallocated.</p>'
        f'<div class="flavie-allocation-legend">{legend}</div></div>'
        + "".join(plans)
    )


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
    kpis = [("Marketing spend", spend, "Jan–Jun 2026"),
            ("Ecommerce revenue", ecom, "Attributed to paid media"),
            ("CRM closed-won revenue", crm, "Cohort outcomes to Sep 2026"),
            ("Associated revenue", ecom + crm, "Ecommerce + CRM"),
            ("Indicative contribution", cont, f"€{cont / spend:.2f} per € of spend" if spend else "")]
    with st.container(key="overview-metrics"):
        cols = st.columns(len(kpis))
        for col, (label, value, note) in zip(cols, kpis):
            col.html(
                f'<div class="flavie-kpi"><span>{escape(label)}</span>'
                f'<strong>{eur(value)}</strong><small>{escape(note)}</small></div>'
            )
    st.caption("Associated revenue combines distinct ecommerce and CRM streams. Indicative contribution excludes unmodeled costs and awareness effects.")

    with st.container(key="overview-assessment"):
        flavie_panel("executive_overview", overview_evidence(history), "overview",
                     "Flavie's Executive Summary", active=report_tab.open)
    st.subheader("Channel performance")
    with st.container(key="channel-chart"):
        primary_metrics = {
            "Spend": "Spend (€)",
            "Associated revenue": "Associated revenue (€)",
            "Indicative contribution": "Indicative contribution (€)",
        }
        selection = st.segmented_control(
            "View performance", list(primary_metrics),
            default="Indicative contribution", label_visibility="collapsed",
        )
        measure = primary_metrics[selection or "Indicative contribution"]
        st.caption(f"{measure} by channel")
        ranked = sorted(history, key=lambda row: row[measure], reverse=True)
        performance_chart(ranked, "Channel", measure, signed="contribution" in measure.lower())
    financial_columns = list(history[0])[:7]
    financial_rows = [{column: row[column] for column in financial_columns} for row in ranked]
    financial_rows.append({
        "Channel": "Total", "Spend (€)": spend, "Ecommerce revenue (€)": ecom,
        "CRM won revenue (€)": crm, "Associated revenue (€)": ecom + crm,
        "Indicative contribution (€)": cont, "Ecommerce ROAS": ecom / spend if spend else None,
    })
    results_table(financial_rows, "Detailed channel results")
    with st.expander("Show funnel metrics (purchases, leads, opportunities)"):
        funnel_columns = ["Channel", *list(history[0])[7:]]
        results_table([{column: row[column] for column in funnel_columns} for row in ranked],
                      "Channel funnel metrics")
        extra = st.selectbox("Additional performance metric", [
            "Ecommerce revenue (€)", "CRM won revenue (€)", *funnel_columns[1:],
        ])
        performance_chart(history, "Channel", extra)
    st.caption("Historical channel averages and direct ROAS alone cannot prove incremental profitability or the value of awareness advertising.")

with investigation_tab:
    research_notice()
    st.subheader("Campaign-level performance investigation")
    channel = st.pills("Channel", list(CHANNELS), default="Paid Social",
                       label_visibility="collapsed", key="campaign_channel") or "Paid Social"
    campaigns = campaign_history(data, channel)
    negative = [r for r in campaigns if r["Indicative contribution (€)"] < 0]
    with st.container(key="campaign-metrics"):
        c1, c2, c3 = st.columns(3)
        c1.metric("Campaigns", len(campaigns))
        c2.metric("Negative contributors", f"{len(negative)} of {len(campaigns)}")
        c3.metric("Indicative contribution", eur(sum(r["Indicative contribution (€)"] for r in campaigns)))
    with st.container(key="campaign-assessment"):
        flavie_panel("campaign_investigation", campaign_evidence(campaigns, channel),
                     f"campaign_{channel.replace(' ', '_')}", "Flavie's Campaign Assessment", active=investigation_tab.open)
    st.markdown("### Campaign evidence")
    show_campaign_evidence(campaigns, channel)
    with st.expander("All campaign metrics"):
        results_table(campaigns, "Detailed campaign results")
    st.caption("These synthetic acquisition-cohort measures do not measure brand lift, unmodeled CRM sales costs, or causal incrementality.")

with budget_tab:
    research_notice()
    st.subheader("Shared incremental budget simulator")
    st.caption("Set one additional budget, choose eligible channels and compare the current mix, Flavie’s recommendation, and up to three stakeholder plans.")
    with st.container(key="budget-layout"):
        plan_column, results_column = st.columns([0.28, 0.72], gap="small")
    with results_column:
        comparison_panel = st.empty()
        editor_panel = st.container(key="manual-scenarios")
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
                    st.session_state["budget_slider"] = saved_budget
                    st.session_state["months_input"] = saved_months
                    st.session_state["objective_input"] = next(k for k,v in OBJECTIVE_LABELS.items() if v == objective)
                    st.session_state["eligible_input"] = allowed
                    plans_by_slot = {}
                    for index, plan in enumerate(plans, start=1):
                        slot = plan.get("slot", index)
                        plans_by_slot[slot] = {
                            "slot": slot,
                            "name": plan["name"].strip(),
                            "allocations": {
                                channel: float(plan["allocations"].get(channel, 0))
                                for channel in allowed
                            },
                        }
                    for i in range(3):
                        saved = plans_by_slot.get(i + 1)
                        st.session_state[f"sc{i}_enabled"] = bool(saved)
                        st.session_state[f"sc{i}_name"] = saved["name"] if saved else f"Scenario {chr(65+i)}"
                        for channel_name in CHANNELS:
                            key = f"sc{i}_{channel_name.replace(' ', '_')}"
                            amount = float(saved["allocations"].get(channel_name, 0)) if saved else 0.0
                            st.session_state[key] = amount
                            st.session_state[f"{key}_slider"] = amount
                    st.session_state["saved_plan"] = {
                        **incoming, "budget_eur": saved_budget, "planning_months": saved_months,
                        "manual_scenarios": [plans_by_slot[slot] for slot in sorted(plans_by_slot)],
                    }
                    st.session_state.pop("latest_bundle", None)
                    st.rerun()
                except (KeyError, TypeError, ValueError, UnicodeDecodeError, StopIteration) as exc:
                    st.error(f"Could not restore scenario file: {exc}")
        with plan_inputs:
            st.markdown("### Plan inputs")
            budget = st.number_input("Additional marketing budget (€)", min_value=100, max_value=150000,
                                     value=50000, step=1000, key="budget_input", on_change=sync_input,
                                     args=("budget_input", "budget_slider"))
            st.slider("Additional marketing budget slider (€)", 100, 150000, value=50000, step=1,
                      key="budget_slider", label_visibility="collapsed", on_change=sync_input,
                      args=("budget_slider", "budget_input"))
            slider_styles = [
                f".st-key-budget_slider{{--flavie-progress:{100 * (budget - 100) / 149900:.4f}%;}}"
            ]
            months = st.pills("Planning horizon (months)", list(range(1, 9)), default=1,
                              key="months_input") or 1
            if months > 1:
                st.warning("The current response model supports a representative 30-day planning period only. "
                           "An eight-month forecast needs month-by-month seasonality, response and CRM sales-cycle modeling. "
                           "Comparisons are disabled until the longer-horizon model is validated.")
            else:
                st.caption("Planning basis: 30-day representative historical context. Not a dated future forecast.")
            objective_label = st.selectbox("Investment objective", list(OBJECTIVE_LABELS), key="objective_input")
            selected = st.pills("Eligible paid channels", list(CHANNELS), selection_mode="multi",
                                default=["Paid Search", "Paid Social", "Retail Media"], key="eligible_input")
            safe_capacities = channel_capacities(data, selected) if selected else {}
            st.caption("Unselected channels receive no additional funding. Salesforce CRM sales are modeled outcomes, not a separate investment channel.")
            if not selected:
                st.warning("Select at least one eligible channel before creating scenarios.")

    with editor_panel:
        title_column, save_column = st.columns([3, 1.4], vertical_alignment="center")
        with title_column:
            st.html('<div class="flavie-editor-heading"><strong>Manual investment scenarios</strong>'
                    '<small>Name and save up to three plans. Unused cash is allowed.</small></div>')
        save_slot = save_column.empty()
        current = []
        capacity_exceeded = False
        scenario_tabs = st.tabs(["Scenario A", "Scenario B", "Scenario C"], key="scenario_tabs")
        error = st.session_state.pop("recommendation_editor_error", "")
        if error:
            st.error(f"Could not load the model recommendation: {error}")
        for i, tab in enumerate(scenario_tabs):
            letter = chr(65 + i)
            with tab:
                name_col, include_col, start_col = st.columns([1.7, 1, 1.35], vertical_alignment="bottom")
                name = name_col.text_input("Scenario name", value=f"Scenario {letter}",
                                           key=f"sc{i}_name", max_chars=60)
                enabled = include_col.checkbox("Include in comparison", value=(i == 0), key=f"sc{i}_enabled")
                start_col.button("Start from model recommendation", key=f"sc{i}_start",
                                 disabled=(not selected or months != 1), on_click=start_from_recommendation,
                                 args=(budget, selected, OBJECTIVE_LABELS[objective_label], i))
                entered = {}
                if enabled and selected:
                    cols = st.columns(min(len(selected), 3))
                    for j, channel_name in enumerate(selected):
                        defaults = {"Paid Search": 30000, "Paid Social": 10000, "Retail Media": 10000} if i == 0 else {}
                        with cols[j % len(cols)]:
                            widget_key = f"sc{i}_{channel_name.replace(' ', '_')}"
                            slider_key = f"{widget_key}_slider"
                            default_amount = float(defaults.get(channel_name, 0))
                            capacity = safe_capacities[channel_name]
                            entered[channel_name] = st.number_input(
                                f"{channel_name} (€)", min_value=0.0, max_value=150000.0,
                                help=f"Model-supported capacity: €{capacity:,.2f}",
                                value=default_amount, step=100.0, key=widget_key, on_change=sync_input,
                                args=(widget_key, slider_key),
                            )
                            st.slider(f"{channel_name} allocation slider (€)", 0.0, 150000.0,
                                      value=default_amount, step=0.01,
                                      key=slider_key, label_visibility="collapsed",
                                      on_change=sync_input, args=(slider_key, widget_key))
                            slider_styles.append(
                                f".st-key-{slider_key}{{--flavie-progress:"
                                f"{100 * entered[channel_name] / 150000:.4f}%;}}"
                            )

                    remaining, excess_by_channel = allocation_status(entered, budget, safe_capacities)
                    if excess_by_channel:
                        capacity_exceeded = True
                        for channel_name, excess in excess_by_channel.items():
                            st.warning(f"{channel_name} exceeds its supported capacity by {eur(excess, 2)}.")
                    total = Decimal(budget) - remaining
                    width = min(100, 100 * total / budget)
                    fill = "#c2410c" if remaining < 0 else "#0f766e"
                    remainder = (f"Over budget {eur(-remaining, 2)}" if remaining < 0
                                 else f"Unallocated {eur(remaining, 2)}")
                    st.html(
                        '<div class="flavie-editor-total">'
                        f'<div class="flavie-contribution-track" aria-hidden="true">'
                        f'<span style="width:{width:.4f}%;background:{fill}"></span></div>'
                        f'<small>Manual allocation <strong>{eur(total, 2)} / {eur(budget, 2)}</strong>'
                        f' · <strong>{remainder}</strong></small></div>'
                    )
                    if remaining < 0:
                        st.warning("This scenario exceeds the single shared budget.")
                if enabled:
                    current.append({"slot": i + 1, "name": name.strip(), "allocations": entered})

        if save_slot.button(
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
        if plan and not plan_is_current:
            st.warning(
                "Current inputs differ from the saved scenarios, "
                "including possible changes to manual allocations. "
                "Save named scenarios again before comparing."
            )
        elif plan_is_current and st.button(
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
    st.html("<style>" + "".join(slider_styles) + "</style>")
    preview = bundle
    if budget_tab.open and preview is None and months == 1 and selected:
        objective = OBJECTIVE_LABELS[objective_label]
        try:
            if current and not capacity_exceeded:
                validate_manual_scenarios(budget, selected, current)
                preview = comparison_preview(budget, tuple(selected), objective, current)
        except (ValueError, ArithmeticError, AssertionError, KeyError):
            # Pending edits may be incomplete; the benchmark can still be shown.
            pass
        if preview is None:
            try:
                preview = {
                    **reference_plans(budget, tuple(selected), objective),
                    "manual_scenarios": [],
                    "eligible_channels": selected,
                    "requested_additional_budget_eur": budget,
                }
            except (ValueError, ArithmeticError, AssertionError, KeyError) as exc:
                with comparison_panel.container():
                    st.warning(f"The recommendation is unavailable: {exc}")
    if preview is not None:
        with comparison_panel.container():
            with st.container(key="scenario-comparison"):
                allocation_overview(preview)
    elif months != 1 or not selected:
        with comparison_panel.container():
            with st.container(key="scenario-comparison"):
                st.markdown("### Projected indicative contribution")
                st.caption("Choose a one-month horizon and at least one eligible channel to view the model results.")

    if bundle:
        with results_column:
            with st.expander("Model details, analysis and exports"):
                comparisons = scenario_rows(bundle)
                with st.expander("Detailed comparison and channel charts"):
                    results_table(comparisons, "Scenario results")
                    labels = {
                        plan_id: f"Stakeholder plan {plan_id.partition('_')[2]} · {label}"
                        if plan_id.startswith("manual_") else label
                        for plan_id, label, _ in scenario_plans(bundle)
                    }
                    which = st.selectbox("Inspect a scenario", list(labels), format_func=labels.__getitem__)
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
                        performance_chart(channel_rows, "Channel", metric, signed="contribution" in metric.lower())
                    results_table(channel_rows, "Scenario channel results")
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
