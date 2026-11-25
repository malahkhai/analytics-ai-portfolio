
"""Human-review an existing validated Flavie channel snapshot.

Preserves original output locally and never calls Gemini.
"""

import argparse
import json
import shutil
from pathlib import Path

from src.dashboard_reporting import campaign_evidence
from src.flavie_ai import validate_narrative
from src.flavie_snapshot_store import load_snapshot, snapshot_path
from src.flavie_storytelling import split_flavie_story
from src.streamlit_budget_adapter import (
    campaign_history,
    channel_history,
    load_inputs,
)

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", required=True)
    parser.add_argument("--summary-file", required=True)
    args = parser.parse_args()

    data = load_inputs()
    available = [r["Channel"] for r in channel_history(data)]

    channel = next(
        (
            name for name in available
            if name.casefold() == args.channel.strip().casefold()
        ),
        None,
    )

    if channel is None:
        parser.error(f"Unknown channel: {args.channel}")

    kind = "campaign_investigation"
    key = "campaign_" + channel.lower().replace(" ", "_")

    evidence = campaign_evidence(
        campaign_history(data, channel),
        channel,
    )

    # Verify the original snapshot before any modification.
    original = load_snapshot(kind, key, evidence)

    if original is None:
        raise RuntimeError("No validated snapshot exists.")

    path = snapshot_path(key)
    payload = json.loads(path.read_text(encoding="utf-8"))

    # Prevent unintended replacement of previously reviewed work.
    if payload.get("review", {}).get("status") in (
        "human_reviewed",
        "analyst_authored_evidence_checked",
    ):
        raise RuntimeError("Snapshot was already reviewed.")

    review_path = Path(args.summary_file)
    if not review_path.is_absolute():
        review_path = ROOT / review_path

    summary = review_path.read_text(
        encoding="utf-8"
    ).strip()

    # Include all six verified evidence records.
    reviewed = validate_narrative(
        {
            "summary": summary,
            "evidence_ids": [item["id"] for item in evidence],
        },
        evidence,
    )

    sections = split_flavie_story(reviewed["summary"])
    if len(sections) != 3:
        raise ValueError(
            f"Expected three storytelling sections, got {len(sections)}"
        )

    # Back up the original Gemini assessment outside public artifacts.
    backup_dir = ROOT / "outputs" / "flavie_backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backup_dir / f"{key}.original.json"

    if backup_path.exists():
        raise RuntimeError("Original backup already exists.")

    shutil.copy2(path, backup_path)

    # Preserve snapshot version, kind, key and evidence fingerprint.
    payload["assessment"] = reviewed
    payload["review"] = {
        "status": "human_reviewed",
        "origin": "gemini_generated_human_reviewed",
        "description": (
            "Gemini assessment reviewed for financial accuracy, "
            "campaign objectives and attribution limitations."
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

    # Confirm the modified snapshot is still valid.
    verified = load_snapshot(kind, key, evidence)
    assert verified["summary"] == summary

    print(f"\nApproved channel: {channel}")
    print("Validation: PASS")
    print("Storytelling sections:", len(sections))
    print("Evidence IDs:", verified["evidence_ids"])
    print("Original backup:", backup_path)
    print("Approved snapshot:", path)


if __name__ == "__main__":
    main()
