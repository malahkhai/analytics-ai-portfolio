# Marketing Performance Agent — manual and AI-guided scenario comparison

The **Budget Simulator** planned for Streamlit compares one shared extra budget across three methods:

1. **Manual:** the stakeholder sets euro amounts by channel. Within each channel, the engine distributes the specified amount among its five campaigns in proportion to their *safe* capacity.
2. **Recommended:** the existing greedy marginal-returns heuristic chooses campaign allocations for one goal: contribution, revenue, purchases, or qualified leads.
3. **Safe proportional baseline:** shares the extra budget proportionally across all eligible campaigns' safe spend capacity. This is an intentionally simple reference strategy, not a recommendation.

All scenarios use the same permitted channels, campaign budget ceilings, 30-day historical context and **maximum daily training-spend** rule. The v0.2 demonstration compared to a proportional allocation that could exceed observed training spend; the new safe comparator is more directly comparable, so figures may differ from the previous v0.2 proportional result.

## Command-line example

From `02-marketing-performance-agent`, after running `python -m src.budget_response_model`:

```bash
python -m src.budget_comparison --extra-budget 50000 --objective contribution
python -m src.budget_comparison --extra-budget 50000 --objective qualified_leads
```

Edit `scenarios/manual_50000.json` to change manual channel allocations. By default, **only channels listed in that file are eligible for every comparison**; pass `--channels 'Paid Search,Paid Social,Retail Media,Affiliate'` to allow additional channels for the recommended/proportional scenarios. Manual allocations must never exceed the one shared budget or each selected channel's safe capacity. An unspent remainder is reported rather than silently reassigned.

The output `outputs/budget_scenario_comparison.json` includes allocation by channel, modeled purchases, leads, MQLs, ecommerce revenue, eventual CRM revenue and indicative incremental contribution for each method. `outputs/optimized_budget_scenario.json` and other prior scenario reports are not overwritten.

## Interpretation limitations

- Entirely synthetic data, historical observations and modeled spend-response associations—not causal lift.
- The 30-day context is historical, not a production-grade future forecast.
- Salesforce/CRM closed-won revenue represents **eventual cohort outcomes**, not revenue realized within the 30-day spending window.
- Indicative contribution excludes unmodeled selling costs, overhead and brand-awareness benefits.
- The optimizer is a greedy heuristic, not a guarantee of globally optimal allocation.
- No uncertainty intervals yet. The stakeholder app must display these caveats.
