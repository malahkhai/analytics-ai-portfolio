
"""Fix Online Video's storytelling headings.

Preserves verified evidence, snapshot metadata and financial figures.
Makes no Gemini API requests.
"""

import json
import re
from pathlib import Path

from src.streamlit_budget_adapter import (
    load_inputs,
    campaign_history,
)
from src.dashboard_reporting import campaign_evidence
from src.flavie_snapshot_store import (
    load_snapshot,
    snapshot_path,
)
from src.flavie_ai import validate_narrative
from src.flavie_storytelling import split_flavie_story


ROOT = Path(__file__).resolve().parents[1]

channel = "Online Video"
kind = "campaign_investigation"
key = "campaign_online_video"

# Rebuild the exact historical evidence.
evidence = campaign_evidence(
    campaign_history(load_inputs(), channel),
    channel,
)

# Verify the existing approved snapshot.
existing = load_snapshot(kind, key, evidence)

if existing is None:
    raise RuntimeError("Online Video snapshot not found.")

# Read our reviewed assessment.
review_path = (
    ROOT / "outputs/flavie_reviews/campaign_online_video.txt"
)

summary = review_path.read_text(encoding="utf-8").strip()

# Add missing colons without changing the narrative.
headings = [
    "Key finding",
    "Business implication",
    "Recommended action",
]

for heading in headings:
    summary = re.sub(
        rf"(?m)^{re.escape(heading)}[ \t]*$",
        f"{heading}:",
        summary,
    )

# Validate all financial claims and references.
validated = validate_narrative(
    {
        "summary": summary,
        "evidence_ids": existing["evidence_ids"],
    },
    evidence,
)

# Check compatibility with Streamlit storytelling.
sections = split_flavie_story(validated["summary"])

if len(sections) != 3:
    raise RuntimeError(
        f"Expected 3 sections, found {len(sections)}"
    )

# Update the snapshot while preserving its review metadata.
path = snapshot_path(key)
payload = json.loads(path.read_text(encoding="utf-8"))
payload["assessment"] = validated

path.write_text(
    json.dumps(
        payload,
        indent=2,
        ensure_ascii=False,
        sort_keys=True,
    ) + "\n",
    encoding="utf-8",
)

# Keep the local reviewed text synchronized.
review_path.write_text(summary + "\n", encoding="utf-8")

# Verify again after saving.
verified = load_snapshot(kind, key, evidence)
verified_sections = split_flavie_story(verified["summary"])

assert len(verified_sections) == 3

print("\nOnline Video snapshot: VERIFIED")
print("Storytelling sections:", len(verified_sections))

for title, body in verified_sections:
    print(f"{title}: {len(body)} characters")
