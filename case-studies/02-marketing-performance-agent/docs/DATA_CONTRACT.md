# Synthetic marketing + CRM data contract — v0.2

**Source:** `python3 src/generate_data.py` (Python standard library, no external credentials).\
**Marketing seed:** `20261110`; **CRM seed:** `20261111`.\
**Marketing observation window:** 2026-01-01 through 2026-06-29, 180 consecutive days.\
**CRM snapshot date:** 2026-09-30 to allow sales cycles to mature.\
**Markets:** FR, DE, NL, ES; **currency:** EUR.\
**Data classification:** Entirely fictional/synthetic; **not actual Salesforce records**.

## Relationships and grains

```text
campaigns.csv                    30 rows; one row per campaign_id
     |
     +--- campaign_daily.csv    5,400 rows; one row per (date, campaign_id)
     |         |
     |         +--- crm_leads.csv 4,808 rows; CRM-captured *subset* of marketing leads
     |                      |
     |                      +--- crm_opportunities.csv 844 rows; 0 or 1 per CRM lead
```

Numbers refer to the deterministic default seed. IDs and measures are fictional and reproducible.

## `data/campaigns.csv`

- `campaign_id`, `campaign_name`, `channel`, `objective`, `market`, `product_category`: identity and strategy.
- `avg_order_value_eur`, `gross_margin_rate`: synthetic ecommerce assumptions.
- `planned_daily_budget_eur`: planning reference, not actual spend.
- `monthly_budget_floor_eur`, `monthly_budget_ceiling_eur`: illustrative limits for later scenarios; not automatically enforced on historical spend.
- `start_date`, `end_date`: active campaign dates.

## `data/campaign_daily.csv`

**Grain:** one row per `(date, campaign_id)`.

- `planned_daily_budget_eur`, `actual_spend_eur`: planned and realized media investment.
- `impressions`, `clicks`, `sessions`: modeled delivery funnel. `sessions <= clicks <= impressions`.
- `estimated_reach`: only for channels where modeled; daily estimated reach **must not** be summed across dates as unique people.
- `video_views`: modeled for Online Video only; blank elsewhere.
- `leads`, `purchases`: marketing event counts, each `<= sessions`. Purchases need not follow CRM leads.
- `attributed_revenue_eur`, `gross_profit_eur`: **direct ecommerce attribution**, not causal incrementality.
- `variable_platform_fee_eur`, `contribution_after_media_eur`: service costs, gross profit minus actual spend and fees.
- `promotion_flag`, `weekday`, `seasonality_index`, `market_demand_index`, `competitor_pressure_index`: context variables.
- **`crm_captured_leads` (new):** count of marketing lead events that became individual CRM inquiry records. Always `0 <= crm_captured_leads <= leads`; exactly reconciles to `crm_leads.csv` at `(date, campaign_id)` grain.

The original 5,400 daily rows and their previous metrics are unchanged; only the new CRM count column is appended.

## `data/crm_leads.csv`

**Grain:** one row per synthetic CRM-captured lead inquiry. Default **4,808 records** from a population of **40,612** marketing lead events, not a complete lead census.

- `lead_id`: synthetic stable primary key, `L000001` format. Contains no names or identifying information.
- `acquired_date`, `campaign_id`: join to `campaign_daily.csv` on `(date, campaign_id)`. Campaign ID also joins `campaigns.csv`.
- `channel`, `objective`, `market`, `product_category`: copied from matching campaign-day record.
- `lead_type`: synthetic **B2B bulk-order inquiry** for the fictional European ecommerce retailer. This represents a different commercial stream from direct ecommerce orders.
- `capture_basis`: labels the modeled CRM subset, not a true Salesforce capture rate.
- `qualification_score`: synthetic score, 1–99; not empirically calibrated.
- `lifecycle_stage`: one of `Nurture`, `Disqualified`, `MQL`, `SQL`, `Opportunity`.
- `mql_date`, `sql_date`: populated only for progressed leads; SQL is later than MQL, which is on/after acquisition.
- `opportunity_id`: populated when a CRM opportunity is generated; one opportunity per progressing lead in this simplified model.

**CRM capture:** stochastic selection from `campaign_daily.leads`, with model rates by campaign objective: Sales 4.5%, Leads 18.0%, Awareness 2.4%. These are arbitrary simulation assumptions, not observations. A marketing lead not captured by CRM remains valid in the aggregate dataset.

**Qualifications:** MQL/SQL probability varies with synthetic score and channel. Lead status denotes deepest progressed stage in the CRM snapshot, not a full lifecycle-event history.

## `data/crm_opportunities.csv`

**Grain:** one row per opportunity; exactly one qualifying lead via `lead_id`, one source `campaign_id`. Default **844 records**.

- `opportunity_id`, `lead_id`: synthetic unique keys. Foreign key matches `crm_leads.opportunity_id`.
- `campaign_id`, `channel`, `objective`, `market`, `product_category`: first-touch campaign descriptors copied from lead.
- `created_date`: later than associated `sql_date`.
- `stage`: one of `Discovery`, `Proposal`, `Negotiation`, `Closed Won`, `Closed Lost` **as of 2026-09-30**.
- `stage_probability`: illustrative 0.20/0.50/0.75 for open stages; 1.00 for won and 0.00 for lost. Not calibrated forecast probabilities.
- `opportunity_amount_eur`: synthetic potential B2B contract/order value, whether open, won or lost.
- `expected_close_date`: expected date (reforecast for still-open stalled opportunities).
- `actual_close_date`: populated for both closed-won and closed-lost; blank while open.
- `closed_won_revenue_eur`: equals opportunity value **only** for Closed Won; zero otherwise.
- `booked_gross_profit_eur`: won revenue times campaign gross margin; zero otherwise. **Before** any acquisition-cost allocation.
- `weighted_open_pipeline_eur`: opportunity value × stage probability **only for open stages**; zero for closed deals. Not booked or observed revenue.
- `lost_reason`: populated for closed-lost only.
- `snapshot_as_of_date`: fixed CRM reporting cut-off, 2026-09-30.

### Do not double count sales

`campaign_daily.attributed_revenue_eur` is **synthetic direct ecommerce revenue**. `crm_opportunities.closed_won_revenue_eur` is a **separate fictional B2B sales stream** associated with captured inquiries. Never add the two into a single campaign "marketing revenue" figure without an explicitly defined, deduplicated, comparable business KPI and an attribution policy. Do not add open pipeline to revenue. Do not use closed-won values as proof of causal ad lift.

## Derived KPIs for dbt/Python (next milestone)

- CTR = clicks / impressions; CPC = spend / clicks; CPM = spend × 1000 / impressions.
- Ecommerce site conversion = purchases / sessions; marketing lead conversion = leads / sessions.
- CPL (marketing) = spend / aggregate `leads`; **CRM captured CPL** = spend / `crm_captured_leads` (distinct measures).
- Attributed ecommerce ROAS = `attributed_revenue_eur / actual_spend_eur`.
- Ecommerce contribution = gross profit − media spend − additional fees.
- CRM lead → MQL → SQL → opportunity → closed-won counts and conversion rates (use appropriate denominators/cohorts).
- Won B2B booked value, open unweighted pipeline, and weighted open pipeline **must be reported separately**.
- Cost per CRM closed-won deal requires an explicit spend allocation/cohort definition; avoid treating uneven-date sales cycles as direct same-day ROAS.
- Preserve undefined ratios as NULL, rather than zero.

## Model limitations

- Synthetic campaign-day response uses a saturating spend relationship, context effects and noise. It is **not** a validated causal marketing mix model.
- CRM capture, qualification, close timing, win likelihood, opportunity size and stage weights are generated using arbitrary, documented rules, not observed Salesforce behavior.
- CRM has a single snapshot, not opportunity stage history; no PII, customer profiles, contact deduplication or multichannel CRM attribution.
- Opportunity sales cycle can extend beyond the 180-day campaign observation window; the reporting snapshot is 2026-09-30. Never compare same-day media spend to same-day booked CRM revenue as if conversion were instant.
- There is no €50,000 what-if forecast yet. Later, fit an empirical response model on training data, validate on held-out synthetic dates and show uncertainty and out-of-range warnings. **Do not use generator parameters as a substitute for learned estimates.**
