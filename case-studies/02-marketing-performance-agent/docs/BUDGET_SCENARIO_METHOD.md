# Marketing Performance Agent — Budget scenario v0.1

## What this is

An **illustrative, reproducible model-based scenario**, not an observed incrementality study, a guaranteed future forecast, or an optimized budget recommendation.

The input is **one shared additional marketing budget**, not a fixed amount for Paid Social. Stakeholders may specify any subset of the six existing marketing channels. Salesforce-style leads and opportunities provide retrospective B2B cohort yield information; **CRM/Email is not a budget channel**.

## Budget mechanics

- Scope: 30 campaign definitions and a representative 30-day context; no new data source.
- Baseline: each campaign's daily average spend over the 180 historical days, multiplied by 30.
- Cap: its existing `monthly_budget_ceiling_eur` minus the baseline.
- v0.1 allocation: **proportional to available campaign headroom** across eligible channels, with exact cent rounding. This is *not* a business-objective optimizer; it simply gives a transparent feasible allocation to test the scenario engine.
- If the total eligible headroom is smaller than the request, leave the excess **unallocated**.

## Model-based results

- Reuse response curves fitted using the first 150 historical days for purchases and marketing leads.
- Replay the final 30 historical days **only as illustrative seasonality / demand / promotion contexts**, comparing predicted outcomes at baseline spend with those at proposed spend. This does not forecast the actual next month's seasonality.
- Use training-period observed ecommerce revenue per purchase to convert predicted additional purchases into attributed revenue, then apply campaign gross margin.
- Infer additional platform fees from historical spend/fee ratio.
- Use historical campaign-level CRM lead capture, qualification, opportunities, and won-revenue / booked-profit per captured lead for **eventual cohort outcomes**. These are not same-month sales predictions and can be noisy with small samples.
- Indicative contribution difference = modeled additional ecommerce gross profit + modeled **eventual** CRM booked gross profit − extra media spend − incremental platform fees. Excludes selling costs and overhead.

## What is not yet built

- Outcome-specific optimal allocations (e.g., maximum contribution vs maximum MQLs).
- Manually specified allocation amounts per channel or campaign, beyond eligibility selection.
- Statistical uncertainty intervals, causal lift identification, brand/assisted conversions, actual future seasonality forecasting, Salesforce sales-cycle timing model.
- Streamlit budget tab and Gemini explanations.

The real user-facing investment recommendation must not be presented as complete until the objective-based optimizer and uncertainty / robustness checks are tested.
