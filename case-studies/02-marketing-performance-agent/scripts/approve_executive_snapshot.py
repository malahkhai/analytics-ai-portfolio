
"""Apply a human-reviewed executive assessment.

Uses the existing verified evidence and snapshot validation.
Does not call Gemini.
"""

import json

from src.dashboard_reporting import overview_evidence
from src.streamlit_budget_adapter import (
    channel_history,
    load_inputs,
)
from src.flavie_snapshot_store import (
    load_snapshot,
    save_snapshot,
)

KIND = "executive_overview"
VIEW_KEY = "executive_overview"

evidence = overview_evidence(
    channel_history(load_inputs())
)

original = load_snapshot(KIND, VIEW_KEY, evidence)

if original is None:
    raise RuntimeError("Original Gemini snapshot not found.")

approved_summary = (
    "Key finding:\n\n"
    "Synthetic paid media spend totals €3,108,776.31, "
    "alongside €8,336,125.27 in combined marketing-associated "
    "revenue from distinct synthetic ecommerce and historical "
    "CRM streams. Paid Search has the highest indicative "
    "contribution at €788,539.14, while Online Video has "
    "the lowest at €-602,326.24.\n\n"

    "Business implication:\n\n"
    "The marketing mix shows substantial differences in "
    "indicative contribution, with an overall combined "
    "contribution of €599,178.13. These historical "
    "associations do not establish incremental returns. "
    "Online Video's negative indicative contribution also "
    "leaves its potential longer-term brand and assisted "
    "effects unresolved.\n\n"

    "Recommended action:\n\n"
    "Review channel attribution and cost assumptions, "
    "then consider a holdout or matched-market experiment "
    "to estimate Online Video's incremental impact before "
    "materially reallocating investment."
)

approved = {
    "summary": approved_summary,
    "evidence_ids": original["evidence_ids"],
}

# Validates numerical claims and references before saving.
path = save_snapshot(
    kind=KIND,
    view_key=VIEW_KEY,
    evidence=evidence,
    result=approved,
)

# Document the human review without changing the fingerprint.
payload = json.loads(path.read_text(encoding="utf-8"))
payload["review"] = {
    "status": "human_reviewed",
    "description": (
        "Gemini-generated assessment revised for cautious "
        "attribution and causal interpretation."
    ),
}

path.write_text(
    json.dumps(
        payload,
        indent=2,
        ensure_ascii=False,
        sort_keys=True,
    ) + "\n",
    encoding="utf-8",
)

# Verify the edited snapshot can still be loaded.
verified = load_snapshot(KIND, VIEW_KEY, evidence)

assert verified["summary"] == approved_summary

print("Executive snapshot approved and verified.")
print("Evidence IDs:", verified["evidence_ids"])
print("Saved to:", path)
