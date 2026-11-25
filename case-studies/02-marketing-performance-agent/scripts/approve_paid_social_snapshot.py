
"""Approve Flavie's human-reviewed Paid Social assessment.

Uses the captured Gemini draft and verified historical evidence.
Does not call Gemini.
"""

import json
from pathlib import Path

from src.dashboard_reporting import campaign_evidence
from src.streamlit_budget_adapter import (
    campaign_history,
    load_inputs,
)
from src.flavie_snapshot_store import (
    evidence_fingerprint,
    load_snapshot,
    save_snapshot,
    snapshot_path,
)


KIND = "campaign_investigation"
VIEW_KEY = "campaign_paid_social"
CHANNEL = "Paid Social"

# Reconstruct the evidence displayed in Streamlit.
data = load_inputs()
campaigns = campaign_history(data, CHANNEL)
evidence = campaign_evidence(campaigns, CHANNEL)

# Read the original rejected Gemini draft.
draft_path = Path(
    "outputs/flavie_drafts/"
    "campaign_paid_social_1795442213586388000.json"
)

draft = json.loads(draft_path.read_text(encoding="utf-8"))

# Ensure we are reviewing the correct assessment and dataset.
if draft["kind"] != KIND or draft["view_key"] != VIEW_KEY:
    raise ValueError("Draft does not match the Paid Social view.")

if draft["evidence_sha256"] != evidence_fingerprint(evidence):
    raise ValueError("Draft evidence no longer matches the dataset.")

original = json.loads(draft["raw_response"])

# Human-reviewed interpretation, based on the verified evidence.
approved_summary = (
    "Key finding:\n\n"
    "Paid Social has 5 synthetic campaigns with an overall "
    "indicative contribution of €-111,112.24; 2 of 5 "
    "campaigns have negative indicative contribution. "
    "C008 (Leads) ranks highest at €157,766.47, while "
    "C010 (Awareness) ranks lowest at €-177,604.65.\n\n"

    "Business implication:\n\n"
    "C008 (Leads) has €1,006,156.42 in associated revenue "
    "and 68 won deals, supporting further investigation "
    "of its lead-focused performance. "
    "C010 (Awareness) has €-177,604.65 in indicative "
    "contribution, but its potential brand and "
    "assisted-conversion effects are not measured by "
    "these figures. These synthetic, observational "
    "results do not establish incremental returns.\n\n"

    "Recommended action:\n\n"
    "Audit campaign attribution and cost assumptions, "
    "then evaluate C010 (Awareness) with a suitable "
    "lift or matched-market test before materially "
    "reallocating spend."
)

approved = {
    "summary": approved_summary,
    "evidence_ids": original["evidence_ids"],
}

# Refuse accidental overwrite of an existing approved snapshot.
destination = snapshot_path(VIEW_KEY)

if destination.exists():
    raise RuntimeError(
        f"Snapshot already exists. Review before replacing: {destination}"
    )

# Validate financial claims and references before saving.
path = save_snapshot(
    kind=KIND,
    view_key=VIEW_KEY,
    evidence=evidence,
    result=approved,
)

# Record the editorial review.
payload = json.loads(path.read_text(encoding="utf-8"))

payload["review"] = {
    "status": "human_reviewed",
    "description": (
        "Gemini-generated draft revised to correct financial "
        "sign formatting and cautious business interpretation."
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

# Verify the saved snapshot against its original evidence.
verified = load_snapshot(KIND, VIEW_KEY, evidence)

assert verified["summary"] == approved_summary

print("Paid Social snapshot approved and verified.")
print("Evidence IDs:", verified["evidence_ids"])
print("Saved to:", path)
