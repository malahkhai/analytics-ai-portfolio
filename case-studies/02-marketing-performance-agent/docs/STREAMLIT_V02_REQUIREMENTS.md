# Marketing Performance Agent — Flavie Streamlit v0.2

## Stakeholder information architecture

1. **Performance Overview**: historical KPIs, the verified source-facts panel below the KPIs, optional Flavie executive summary, Spend vs Results channel visualization, channel table.
2. **Campaign Investigation**: choose any of six paid channels; Flavie source-fact panel first, optional AI commentary, campaign contribution chart and source table.
3. **Budget Simulator**: one additional shared EUR budget, selectable channels and business objective, up to three named/saved manual allocations, heuristic and proportional comparators, two channel outcome charts, and Excel export.

No CRM/Email marketing investment channel. Salesforce-style CRM is used to describe lead qualification, opportunities, eventual closed-won revenue, and booked gross profit.

## Budget comparison and saved plans

- Select a *30-day* planning horizon (current supported period), budget and eligible channels.
- Open Scenario A, B and/or C, name each and enter a nonnegative allocation per selected channel.
- Press **Save named scenarios**. Saved plans persist for the current Streamlit session. Download input JSON to preserve them after browser restart.
- A previously downloaded JSON plan can be restored through **Restore previously saved scenario inputs (JSON)**.
- Press **Compare saved scenarios** to compute up to three manual plans, a heuristic objective-based recommendation and a safe proportional baseline.
- Explore additional budget and expected outcome by channel in adjacent charts.
- Export all scenarios to a multi-sheet Excel snapshot, including manual inputs and assumptions.

All scenarios respect eligibility and safe historical spending ranges through the underlying budget-comparison module. Unallocated amounts remain visible. An infeasible manual allocation returns a visible error; the model never silently changes a stakeholder's manual channel allocation.

## Flavie (Gemini) versus deterministic calculations

The executive/diagnostic/recommendation **Verified evidence** panels work without API credentials. They are deterministic facts, not AI-generated text.

When Gemini credentials and the optional SDK are available, select **Ask Flavie to interpret this evidence**. This calls Gemini on demand to write a short narrative citing exact evidence identifiers. The app validates that the response contains existing evidence IDs and no new numeric claims; verified figures remain displayed separately. It does not guarantee that natural-language interpretations are infallible, and users should review AI recommendations.

Local setup using a Gemini API key (never commit keys):

```bash
python -m pip install -r requirements-flavie.txt
# Put GEMINI_API_KEY in your terminal environment or a secure secret manager.
python -m streamlit run streamlit_app.py
```

Or use explicitly opted-in Vertex AI with existing application-default credentials and the appropriate API enablement and permissions:

```bash
export FLAVIE_VERTEXAI=1
export GOOGLE_CLOUD_PROJECT=signal-investigator-analytics
export GOOGLE_CLOUD_LOCATION=us-central1
python -m pip install -r requirements-flavie.txt
```

Do not set both Gemini API key and Vertex mode unless intentionally choosing the API key path. Without configuration, the UI accurately labels Gemini commentary as disconnected instead of implying AI generation.

## Forecast scope

The current model supports a representative historical 30-day planning context only, with forecasts conditioned on fitted synthetic responses. It does not currently support an eight-month forecast. The UI accepts a multi-month planning horizon but disables the comparison until an independently tested month-by-month model incorporates seasonality, campaign duration, sales-cycle delays, monthly budgets and uncertainty. Do not multiply 30-day outputs by eight and present them as validated forecasts.

The expected CRM closed-won revenue belongs to future captured lead cohorts, not revenue booked during the selected 30 days. Open pipeline is excluded from booked revenue. The heuristic allocation is not a proved global optimum; and all outcomes are associational synthetic projections, not causal ROI estimates.

## Export

The Excel workbook is a **static snapshot** with tabs:

- `Scenario Summary`: every scenario and its numerical outcome
- `Channel Results`: allocations and modeled outcomes for every eligible channel in every scenario
- `Manual Inputs`: saved manual allocation inputs
- `Assumptions`: scenario settings and limitations

Changing numbers in Excel does *not* rerun the Python simulator. Rerun the Streamlit calculation and export a fresh workbook to update forecasts.

## Files changed

`streamlit_app.py`, `src/streamlit_budget_adapter.py`, `src/budget_comparison.py`, and three new support modules (`src/dashboard_reporting.py`, `src/flavie_ai.py`, `src/scenario_excel.py`), plus new regression tests, this document and optional Gemini dependency list. BigQuery tables, dbt models and synthetic CSV datasets are not changed.
