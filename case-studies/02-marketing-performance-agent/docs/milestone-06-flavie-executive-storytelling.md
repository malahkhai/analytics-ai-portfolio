# Milestone 06 — Flavie Executive Storytelling

**Project:** Marketing Performance & Budget Allocation Agent\
**Portfolio position:** Analytics & AI Agent Portfolio\
**Status:** Local research prototype using *synthetic* marketing and Salesforce-style CRM data.

## Business question

How can a marketing leader distinguish apparent performance from modeled business
contribution and decide where to allocate an additional paid-media budget?

## What Flavie does

- **Performance Overview:** explains recorded synthetic January–June 2026 marketing
  results, including distinct ecommerce and CRM closed-won revenue.
- **Campaign Investigation:** investigates individual paid channels and the strongest
  and weakest contributors, with campaign objective (Awareness / Leads / Sales) context.
- **Budget Simulator:** describes modeled outcomes for one shared incremental budget
  across eligible paid-media channels, comparing a constrained greedy recommendation,
  a proportional baseline and optional user-defined manual scenarios.
- **Executive communication:** separates **Key finding**, **Business implication**,
  and **Recommended action** when provided in Flavie's structured summary.
- **Evidence controls:** financial claims are validated against cited evidence before
  display; Streamlit requests analysis only for the active tab, caches successes, and
  limits automatic retries.

## Example synthetic results from local validation

| Historical metric | Value |
|---|---:|
| Paid-media spend | €3,108,776.31 |
| Ecommerce attributed revenue | €5,644,875.71 |
| Historical CRM closed-won revenue | €2,691,249.56 |
| Combined associated revenue | €8,336,125.27 |
| Indicative combined contribution | €599,178.13 |
| Highest channel contribution: Paid Search | €788,539.14 |
| Lowest channel contribution: Online Video | −€602,326.24 |

**Illustrative 30-day €50,000 incremental budget / contribution objective:**
recommendation allocates €48,605.21, leaves €1,394.79 unspent, and models
€40,501.60 indicative contribution. A proportional allocation models €4,226.92
and a separate manually defined Scenario A models €20,535.38. Results depend on
synthetic response curves and the scenario's assumptions.

## Method and safety boundaries

1. Deterministic Python calculates spend, attributed ecommerce outcomes, synthetic
   CRM acquisition-cohort outcomes, modeled response curves, and scenarios.
2. Gemini interprets *only* structured evidence from the selected view.
3. Structured JSON responses must cite known evidence identifiers; numerical
   claims and campaign IDs must match **cited** evidence exactly.
4. The Streamlit presentation parser organizes the already validated text;
   it **does not** generate figures or invent missing sections.
5. Every inference or proposed next step remains a hypothesis, not a confirmed cause.

**Important limitations:** Synthetic data are not observations of real businesses.
Marketing-associated revenue is not causal lift. Indicative contribution excludes
unmodeled costs and awareness effects. Historical CRM closed-won outcomes are
recorded synthetic data; *incremental scenario* CRM revenue is a modeled eventual
cohort outcome, **not** revenue booked within the 30-day planning month. Greedy
allocation is not a globally proven optimum. Multi-month forecasts and the
8-month user example remain out of scope until validated.

## Reproduce and review locally

From `case-studies/02-marketing-performance-agent` with an active venv:

```bash
python -m unittest discover -s tests -q
git diff --check
python -m streamlit run streamlit_app.py
```

Vertex AI settings (project-specific example) are required for live Gemini
assessments, and should be supplied via environment variables rather than
committed credentials. The app's verified underlying figures remain usable
without the model.

## Milestone acceptance criteria

- All local tests pass, including numeric-evidence validator and new presentation tests.
- Each tab automatically analyzes its own active data without duplicate background calls.
- New generated summaries show finding, implication and action with exact cited numbers.
- The €50,000 contribution scenario and alternate scenarios retain their original values.
- Invalid numerical claims are rejected; known unverified hypotheses stay labeled.
- `git diff --check` passes; no tokens, ADC credentials, private datasets, or backup
  copies are included in the Git commit.

**Recommended Git commit subject:** `feat: polish Flavie evidence-grounded executive storytelling`
