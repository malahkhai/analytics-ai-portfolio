# Marketing Performance Agent — Budget Simulator

## Stakeholder experience
A dedicated Budget Simulator tab in Streamlit.

## Inputs
- Total additional marketing budget (e.g. EUR 50,000)
- Planning horizon (default: 30 days)
- Business objective: contribution, revenue, acquisitions, qualified leads
- Eligible channels selected or deselected by stakeholders
- Optional manual allocation by eligible channel

## Scenarios
1. Existing budget baseline
2. Stakeholder-defined additional allocation
3. Model-recommended allocation
4. Side-by-side comparison

## Allocation rules
- The amount entered is a shared budget pool, not a channel-specific amount.
- Excluded channels receive zero additional budget.
- Respect campaign-level budget floors and ceilings.
- Report unallocated budget if constraints prevent full allocation.
- Use diminishing-return response models, not fixed historical ROAS.
- Estimate ecommerce and B2B outcomes separately before consolidating.
- Treat awareness objectives using appropriate measurement limitations.

## CRM distinction
Salesforce-style CRM data describes leads, opportunities and sales.
CRM/Email marketing investment requires a separate activity, cost
and outcome model before it becomes an eligible budget channel.

## Outputs
- Recommended allocation by channel and campaign
- Projected incremental conversions, qualified leads and revenue
- Projected incremental contribution and marginal returns
- Scenario comparisons, uncertainty and assumptions
- Gemini explanation grounded in deterministic Python calculations

## Data limitations
All current data is synthetic.
Model forecasts are scenarios, not guaranteed or experimentally
verified causal effects.
