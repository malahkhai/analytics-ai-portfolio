# Marketing Performance & Budget Allocation Agent

**Agent name:** Marketing Performance Agent

**Case study 02** in the Analytics & AI Agents Portfolio.

## Business objective

Investigate paid-media performance, compare campaign investment across objectives, evaluate ecommerce results and B2B sales-pipeline quality, and ultimately simulate incremental or reallocated budgets using validated response models.

## Current status: Milestone 1B — reproducible marketing + CRM dataset

Our fictional European ecommerce retailer has **30 campaigns × 180 days = 5,400 campaign-day records** across six paid channels. The original marketing dataset now has an explicitly connected **synthetic CRM-captured lead and opportunity funnel**:

- **40,612 marketing lead events** in the original campaign-day source.
- **4,808 CRM-captured leads** — a modeled subset, linked by `(acquired_date, campaign_id)`.
- **844 CRM opportunities**, linked individually to their originating leads.
- A CRM snapshot as of **30 September 2026**, with MQL, SQL, opportunity, won/lost and open pipeline statuses.

These are entirely **synthetic Salesforce-style structures**, not Salesforce data or real customer outcomes. No personally identifying information is included.

**Critical financial separation:** Ecommerce-attributed revenue and CRM closed-won B2B revenue are different fictional commercial streams. Do not sum them into undifferentiated marketing ROAS, and never count open pipeline as booked sales.

### Run locally (Python standard library only)

```bash
python3 src/generate_data.py
python3 -m unittest discover -s tests -v
wc -l data/*.csv
```

Generated files:

- `data/campaigns.csv` — campaign definitions, product/market, media objective and budget guardrails.
- `data/campaign_daily.csv` — daily marketing outcomes, spend, ecommerce revenue and `crm_captured_leads`.
- `data/crm_leads.csv` — CRM lead qualification and campaign attribution.
- `data/crm_opportunities.csv` — pipeline stages, value, outcomes, dates and weighted open pipeline.

See [docs/DATA_CONTRACT.md](docs/DATA_CONTRACT.md) for exact grains, joins, KPI rules and limitations.

## Next milestones

1. **Completed:** Reproducible campaign and CRM simulation, tested integrity and financial separation.
2. BigQuery raw sources and dbt models for media, ecommerce and sales-funnel KPIs.
3. Python campaign investigation and objective-appropriate performance metrics.
4. Empirical spend-response estimation with time-based validation and uncertainty.
5. Deterministic budget what-if simulation and constrained allocation optimization.
6. Gemini tool-using investigation agent grounded in validated analysis.
7. Streamlit executive reporting, campaign drilldowns and interactive scenarios.
8. Final tests, GitHub documentation and deployment.

**What isn't implemented yet:** No fitted budget model, optimizer, Gemini agent or Streamlit product exists for Project 02. Neither historical attributed revenue nor synthetic CRM pipeline should be presented as causal incremental ROI.
