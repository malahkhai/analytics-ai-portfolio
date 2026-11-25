# Analytics & AI Agent Portfolio

Practical case studies combining **digital analytics, business intelligence, and applied AI agents** to investigate business performance and support better decisions.

My work brings together experience in digital performance, ecommerce analytics, and stakeholder reporting with hands-on development of AI-assisted analytical workflows. Each project documents the business problem, data and methods, implemented capabilities, results, testing, and limitations.

## Featured case studies

### 01 · Signal Investigator — Maxim, AI Analytics Investigation Agent

**Status:** Working case study · Executive reporting interface deployed

**[Explore Maxim's live executive report](https://maxim-signal-investigator.streamlit.app/?window=all&date=2020-12-07)** · **[Read the Signal Investigator case study](case-studies/01-signal-investigator/)**

**Maxim is the AI investigation agent.** It combines explainable Python anomaly detection, Gemini tool-assisted investigation, structured evidence validation, and prioritized analytical recommendations. **Streamlit is Maxim's stakeholder-facing reporting interface**, with paginated PDF export and an email report popup. Outlook delivery requires owner authorization; draft preview remains available.

**Implemented capabilities**

- **Ecommerce data modeling:** Public GA4 sample data transformed in BigQuery with dbt, including sessions, purchase activity, conversion rates, and revenue.
- **Anomaly detection:** Validated daily metrics compared against four previous matching weekdays using explicit, testable thresholds.
- **AI investigation:** Gemini uses bounded analytical tools to evaluate evidence, propose hypotheses, and recommend checks without asserting unverified causes.
- **Financial context:** Recorded revenue versus historical baseline, with separately identified modeled financial exposure for demonstration scenarios.
- **Executive reporting:** A deployed Streamlit interface presenting findings, business implications, recommended actions, and exportable reports.
- **Quality assurance:** 118 automated tests passed in the latest local verification (6 November 2026).

**Case-study evidence:** On 7 December 2020, the historical sample showed a **14.5% relative decline in purchase-session rate** while traffic increased **42.0%**. Recorded sample revenue was **$8,472**, or **22.5% above** its four-Monday benchmark. Maxim classified the conversion change as a watchlist case, rather than a qualifying red alert.

**Data integrity:** This project uses historical, obfuscated public GA4 data. A separate, deliberately modified dataset is used to test the red-alert investigation path; its revenue is **modeled**, not observed, and any shortfall is a scenario comparison—not confirmed lost sales. See the [case-study methodology](case-studies/01-signal-investigator/) for details.

<!-- flavie-portfolio-start -->
## Case study 02 · Flavie — Marketing Performance & Budget Allocation Agent

**Status:** Functionally complete research prototype · Public Demo Mode prepared · Deployment pending approval and verification

**[Read the Flavie case study](case-studies/02-marketing-performance-agent/)** · **[Deployment guide](case-studies/02-marketing-performance-agent/docs/STREAMLIT_DEPLOYMENT.md)**

**The decision:** Which campaigns warrant investigation, and how should one additional marketing budget be allocated against a chosen commercial objective?

Flavie combines a reproducible synthetic six-channel, 30-campaign dataset with separate Salesforce-style B2B outcomes. Python supplies historical metrics, calibrated response models, constrained budget allocations and scenario comparisons. Flavie translates verified evidence into executive findings, business implications and proposed validation actions; AI does not calculate or change the financial results.

**Implemented capabilities**

- Historical channel reporting and campaign investigation across six paid channels, with ecommerce revenue, CRM closed-won revenue and open pipeline kept analytically distinct.
- Interactive 30-day budget comparisons: one shared budget, objective-specific constrained recommendations, a proportional baseline, and up to three named manual plans, with saved-plan JSON and Excel export.
- **Public Demo Mode:** seven approved, evidence-matched historical snapshots plus dynamic Python budget explanations; no Gemini API calls, API keys or BigQuery credentials required.
- **Private local Live Mode:** optional Gemini structured narratives, schema and numerical-grounding validation, bounded retry and caching. Six public snapshots are human-reviewed Gemini assessments; Online Video is explicitly analyst-authored and evidence-checked.
- BigQuery/dbt modeling workflows alongside the packaged-file dashboard, documented assumptions, and **129 passing automated tests** in the final local verification on 25 November 2026.

**Synthetic case-study evidence:** €3,108,776.31 in marketing spend, €5,644,875.71 ecommerce-attributed revenue, €2,691,249.56 separate historical CRM closed-won revenue, and €599,178.13 indicative combined contribution. In the documented €50,000 contribution scenario, the constrained recommendation allocates €48,605.21 and models €40,501.60 contribution, versus €4,226.92 for the proportional baseline. These are synthetic modeled comparisons, not realized client uplift, causal ROI or guaranteed results.

**Business value demonstrated:** a transparent, reviewable marketing decision process that connects historical investigation, commercial objectives, constrained alternatives and executive communication. Multi-month forecasts, uncertainty intervals and automated campaign execution are outside the implemented scope.

**Live Flavie dashboard:** no public URL is claimed until deployment is approved and verified.
<!-- flavie-portfolio-end -->

## Other planned case studies

### 03 · Tracking Quality Assurance Agent

**Status: Planned.** Identify measurement implementation errors, event anomalies, missing parameters, and data-quality issues.

### 04 · Executive Analytics Copilot

**Status: Planned.** Explore controlled, evidence-based business questions over trusted analytical data.

## Core capabilities and tools

- **Analytics & business intelligence:** GA4, SQL, ecommerce analytics, conversion measurement, Looker Studio, Power BI.
- **Data & modeling:** Python, BigQuery, dbt, data validation, metric definitions, reproducible analysis.
- **Applied AI agents:** Gemini function calling, structured responses, evidence-grounded interpretation, human review.
- **Delivery & quality:** Git/GitHub, automated testing, documentation, stakeholder reporting, Streamlit.

## Development principles

1. Start with a clear business question and measurable definitions.
2. Establish reliable analytical evidence before asking an AI agent to interpret it.
3. Separate observed results, modeled scenarios, hypotheses, and proposed business actions.
4. Use public or synthetic data transparently and document limitations.
5. Demonstrate working capabilities and their business relevance without overstating production readiness.

**Career focus:** Senior Manager / Lead — Data, Analytics & AI, connecting analytical leadership, business intelligence, and practical AI agents.
