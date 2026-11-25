# Marketing Performance & Budget Allocation Agent

## Flavie — Marketing Performance AI Analyst

**Status:** Working portfolio case study · Public Streamlit demo

**Stack:** Synthetic ecommerce and Salesforce-style CRM data · Python · BigQuery · dbt · Gemini · Streamlit

**[Open the live dashboard](https://performance-marketing-report-agent.streamlit.app/)** · [View the dashboard source](streamlit_app.py) · [Run or deploy the demo](docs/STREAMLIT_DEPLOYMENT.md)

### Business question

**Which paid campaigns warrant investigation, and where should a marketing team allocate its next €50,000 if it wants to improve contribution?** Historical ROAS tells only part of the story. A budget decision also needs to account for margins, channel objectives, diminishing returns, and the longer B2B sales cycle.

Flavie explains historical performance and compares investment options against a shared budget. **Python calculates the metrics and allocations.** Flavie translates verified evidence into a key finding, a business implication, and a suggested next step.

## System workflow

```text
Synthetic campaign and CRM records
             ↓
Python reporting → channel metrics and campaign evidence
             ↓
Calibrated response curves → constrained 30-day allocations
             ↓
Recommendation compared with the historical spend mix and stakeholder scenarios
             ↓
Flavie → evidence-backed interpretation and validation actions
             ↓
Streamlit dashboard → scenario comparison, JSON plans and Excel results
```

The app reads local datasets and a packaged calibration artifact. BigQuery and dbt support a separate data modeling and validation workflow. The dashboard runs without a warehouse connection.

## Investigation results

The fictional European retailer runs **30 campaigns across six paid channels**. The four synthetic CSVs contain 30 campaign definitions, 5,400 daily records, 4,808 captured CRM inquiries, and 844 opportunities. Marketing observations cover January to June 2026. The CRM snapshot follows those acquisition cohorts through September 2026. [Data and metric definitions](docs/DATA_CONTRACT.md)

| Historical synthetic measure | Result |
| --- | ---: |
| Marketing spend | €3,108,776.31 |
| Ecommerce-attributed revenue | €5,644,875.71 |
| Separate CRM closed-won revenue | €2,691,249.56 |
| Indicative combined contribution | €599,178.13 |
| Highest indicative contribution | Paid Search · €788,539.14 |
| Lowest indicative contribution | Online Video · −€602,326.24 |

Paid Search leads by indicative contribution. Online Video merits a different follow-up because the dataset omits brand lift and assisted effects that could matter for awareness campaigns. The dashboard lets a reviewer inspect the five campaigns in each channel and compare findings against their evidence.

## Budget decision example

This example uses a **shared €50,000 budget**, one representative 30-day period, and a contribution objective. Paid Search, Paid Social, and Retail Media are eligible. The manual plan assigns €30,000, €10,000, and €10,000 to those channels respectively.

| Scenario | Allocated | Unallocated | Modeled incremental indicative contribution | Versus current mix |
| --- | ---: | ---: | ---: | ---: |
| Continue the current mix | €50,000.00 | €0.00 | €4,690.24 | €0.00 |
| Flavie's recommendation | €48,605.21 | €1,394.79 | €40,501.60 | +€35,811.36 |
| Stakeholder Scenario A | €50,000.00 | €0.00 | €20,535.38 | +€15,845.14 |

The current-mix benchmark assigns the additional budget using January–June 2026 spend shares among the eligible channels. If a channel reaches its supported limit, its excess stays unallocated. This keeps the benchmark tied to the observed channel mix while using the same response model and limits as the recommendation and stakeholder plans.

The contribution objective can leave money unallocated when no eligible campaign offers positive modeled marginal contribution within the supported limits. A stakeholder can also choose revenue, purchases, or qualified leads as the objective and compare up to three manual plans. The example shows how a team could challenge a proposed spend plan before committing money. Its figures are synthetic scenario outputs. [Optimizer methodology](docs/BUDGET_OPTIMIZER_METHOD.md)

## What Flavie produces

- An executive overview and six channel investigations, with the underlying evidence available to inspect.
- A recommendation, historical-spend benchmark, and up to three stakeholder scenarios using the same budget assumptions.
- An explanation of the budget trade-off, a suggested validation step, saved JSON plans, and a multi-sheet Excel export.

**Public Demo Mode** is the default. It loads seven approved historical assessments and computes budget explanations from the current Python results. Six snapshots are human-reviewed Gemini assessments. Online Video is analyst-authored and evidence-checked. Snapshots are verified against the current evidence before display. Demo Mode needs no secrets and makes no Gemini calls.

**Private local Live Mode** is opt-in via `FLAVIE_MODE=live`. With private Gemini API or Vertex AI credentials, Gemini generates structured narratives with cited evidence IDs. Schema and numerical checks run before display. The Python engines still own every calculation. [Mode configuration](docs/STREAMLIT_DEPLOYMENT.md)

## Main components

| Path | Responsibility |
| --- | --- |
| `data/` | Four versioned synthetic datasets |
| `dbt/marketing_performance_dbt/` | Separate BigQuery transformations and data tests |
| `artifacts/response_calibration.json` | Packaged purchase and lead response fits for 30 campaigns |
| `src/budget_optimizer.py` and `src/budget_comparison.py` | Capacity-aware allocation and scenario comparison |
| `src/flavie_ai.py` and `src/flavie_grounding.py` | Optional Live Mode generation and evidence checks |
| `artifacts/flavie_snapshots/` | Seven historical assessments for the public demo |
| `streamlit_app.py` | Stakeholder dashboard |

## Interpretation and limitations

- **Synthetic data.** The case study demonstrates the decision process. Historical attribution and fitted spend-response associations do not establish causal lift or realized business impact.
- **Model scope.** Curves use 150 training days and a 30-day holdout. Scenarios reuse the holdout as representative historical context. Allocation uses a constrained greedy heuristic. Multi-month forecasts and uncertainty intervals are outside its scope.
- **Financial scope.** Ecommerce and CRM are separate streams. Open pipeline is excluded from revenue. Scenario CRM wins represent eventual cohort outcomes, and indicative contribution excludes unmodeled costs and awareness effects.
- **Human review.** Proposed actions should be checked against campaign evidence before changing spend.

## Run locally

From the portfolio root, use Python 3.14:

```bash
cd case-studies/02-marketing-performance-agent
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

**Testing:** 132 automated tests cover the datasets, scenario calculations, allocation constraints, and narrative validation.

For [Streamlit Community Cloud](docs/STREAMLIT_DEPLOYMENT.md), select `main` and `case-studies/02-marketing-performance-agent/streamlit_app.py`, use Python 3.14, and leave Secrets empty for Demo Mode.
