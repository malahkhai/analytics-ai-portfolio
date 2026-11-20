# Marketing Performance Agent — objective-based budget allocation v0.2

## Purpose

Given **one shared incremental marketing budget** (e.g. €50,000), a planning horizon of 30 days and a selection of eligible channels, calculate an **approximate** campaign-level allocation against one explicit objective:

- `contribution`: maximize **modeled incremental indicative contribution** (ecommerce gross profit + eventual CRM booked gross profit − new media spending − modeled platform fees)
- `revenue`: maximize **modeled marketing-associated revenue** (ecommerce plus eventual CRM closed-won revenue)
- `purchases`: maximize **modeled additional ecommerce purchases**
- `qualified_leads`: maximize **modeled additional CRM MQLs** (not all marketing leads)

No CRM/Email marketing channel is added. Salesforce-style leads and opportunities support B2B outcome assumptions for six existing paid channels.

## How it works

1. Reuse the existing 30 campaign-level response calibrations, trained on the first 150 historical days. The final 30 historical days supply representative promotion, demand and seasonality context.
2. Reuse historical 180-day average spend as the 30-day baseline. An allocation may increase a campaign's spend up to the **smaller of** its documented monthly budget ceiling and the maximum 30-day spend implied by its largest observed **training** daily spend. This blocks training-range extrapolation **for the proposed allocation** by default.
3. Estimate purchases and leads from the same fitted bounded log-spend models as `budget_scenarios.py`; apply historical ecommerce value/margin and separate Salesforce-style sales conversion and booked-gross-profit yields.
4. Add spending in increments of €100 (configurable) to the campaign with the greatest **marginal objective gain per euro**, among eligible campaigns with headroom. The procedure is a **deterministic, discrete greedy heuristic** rather than a global-optimum proof.
5. When optimizing contribution, leave any remaining money unallocated once no eligible positive modeled marginal contribution remains. Other objectives allocate until the shared budget or constrained capacity is exhausted.
6. Pass the proposed **explicit campaign allocations** to the existing budget scenario engine for final financial calculations, and compare with the original capacity-proportional allocation using the same requested budget and channel selection.

## Example commands

```bash
python -m src.budget_optimizer --extra-budget 50000 --objective contribution
python -m src.budget_optimizer --extra-budget 50000 --objective qualified_leads --channels 'Paid Search,Paid Social,Retail Media'
```

Output files:
- `outputs/optimized_budget_scenario.json`
- `outputs/proportional_budget_comparison.json`

These are distinct from the original `outputs/budget_scenario.json` so previous simulations are not overwritten.

## Limitations

- **All data are synthetic**. Observational spend-response fits, even with low synthetic holdout error, do not identify the causal lift from additional investment.
- The optimizer uses a fixed historical 30-day context, not a genuine forecast for a new calendar month.
- CRM metrics are projected **eventual** cohort outcomes; CRM won revenue is *not* revenue expected to close in the 30-day spending window.
- Indicative contribution excludes unmodeled sales servicing expenses, overhead and brand effects. Awareness campaigns may have unmeasured value.
- Model uncertainty intervals, attribution corrections, sales-cycle forecasts and stress testing have not yet been implemented.
- The optimizer provides an **approximate** plan, not a mathematically or economically proven optimum. Dashboard stakeholders must be shown these caveats.
- Manual channel allocations and the Streamlit tab remain future steps; v0.2 validates the objective-driven modeling engine before UI development.
