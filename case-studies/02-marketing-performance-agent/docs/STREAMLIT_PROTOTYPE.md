# Streamlit stakeholder prototype — v0.1

This iteration adds **five tabs**: Executive Overview, Channel Performance, Campaign Investigation, Budget Simulator, and AI Analyst (not connected yet).

The **Budget Simulator** is functional and uses the existing, tested `src.budget_comparison.compare_allocations` engine. Stakeholders choose a single shared additional budget, eligible channels, business objective, and manual channel-level allocations. The app compares manual, objective-driven heuristic, and proportional plans; presents projected purchases, MQLs, ecommerce revenue, eventual CRM won revenue, indicative contribution, unspent budget, and JSON export.

## Local launch

From the `02-marketing-performance-agent` folder, with `.venv` active:

```bash
python -m pip install -r requirements-ui.txt
python -m streamlit run streamlit_app.py
```

If response calibration has not been generated yet, first run `python -m src.budget_response_model`.

## Data source and limits

The prototype reads the **versioned local synthetic case-study CSV inputs** and `outputs/response_calibration.json` instead of querying BigQuery from the Streamlit process. This enables local presentation without exposing Google Cloud credentials. BigQuery/dbt modeling and tests were validated independently. A future publication step should pin versioned calibration and data snapshots in the repository rather than relying on untracked local `outputs/` files.

No Gemini integration is active yet. The Campaign Investigation tab displays the latest local deterministic evidence snapshot rather than launching a new BigQuery investigation from the UI. No uncertainty intervals, causal lift or production forecasting are claimed.

Only the six existing advertising channels are eligible. Salesforce-style CRM is used for **outcome reporting**, not as a seventh marketing spending channel.
