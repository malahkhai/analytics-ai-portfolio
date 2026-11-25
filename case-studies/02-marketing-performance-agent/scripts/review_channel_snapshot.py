
"""Approve a human-reviewed Flavie campaign assessment.

Uses the original Gemini draft and matching historical evidence.
Never calls Gemini.
"""

import argparse
import json
from pathlib import Path

from src.dashboard_reporting import campaign_evidence
from src.flavie_snapshot_store import (
    evidence_fingerprint,
    load_snapshot,
    save_snapshot,
    snapshot_path,
)
from src.streamlit_budget_adapter import (
    campaign_history,
    channel_history,
    load_inputs,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def local_path(value):
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path


def main():
    parser = argparse.ArgumentParser(
        description="Approve a reviewed historical channel assessment."
    )
    parser.add_argument("--channel", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--draft",
        help="Path to a completed Gemini draft",
    )
    source.add_argument(
        "--manual",
        action="store_true",
        help="Approve an analyst-authored, evidence-validated assessment",
    )

    parser.add_argument("--summary-file", required=True)
    args = parser.parse_args()

    data = load_inputs()

    available = [
        row["Channel"]
        for row in channel_history(data)
    ]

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
    view_key = "campaign_" + channel.lower().replace(" ", "_")

    campaigns = campaign_history(data, channel)
    evidence = campaign_evidence(campaigns, channel)

    draft_path = local_path(args.draft) if args.draft else None
    summary_path = local_path(args.summary_file)
    destination = snapshot_path(view_key)

    # Do not replace previously approved work.
    if destination.exists():
        raise RuntimeError(
            f"Snapshot already exists: {destination}"
        )
    summary = summary_path.read_text(
        encoding="utf-8"
    ).strip()

    if args.manual:
        # No completed Gemini assessment exists.
        # Use the historical evidence IDs directly.
        evidence_ids = [item["id"] for item in evidence]

        review_metadata = {
            "status": "analyst_authored_evidence_checked",
            "origin": "analyst_authored",
            "description": (
                "Prepared from verified synthetic evidence. "
                "The Gemini attempt was incomplete and was "
                "not used as a completed assessment."
            ),
        }

    else:
        # Preserve the existing safeguards for Gemini drafts.
        draft = json.loads(
            draft_path.read_text(encoding="utf-8")
        )

        if (
            draft.get("kind") != kind
            or draft.get("view_key") != view_key
            or draft.get("evidence_sha256")
            != evidence_fingerprint(evidence)
        ):
            raise ValueError(
                "Draft metadata or evidence fingerprint mismatch"
            )

        if draft.get("finish_reason") != "STOP":
            raise ValueError(
                "The Gemini draft was not completed normally"
            )

        original = json.loads(draft["raw_response"])

        if not isinstance(original, dict):
            raise ValueError(
                "Original draft is not a JSON object"
            )

        evidence_ids = original["evidence_ids"]

        review_metadata = {
            "status": "human_reviewed",
            "origin": "gemini_generated_human_reviewed",
            "source_draft": draft_path.name,
            "description": (
                "Gemini draft reviewed for financial accuracy, "
                "campaign objectives and attribution limitations."
            ),
        }

    reviewed = {
        "summary": summary,
        "evidence_ids": evidence_ids,
    }

    # save_snapshot validates the narrative and references.
    # Validation failure prevents publication.
    saved = save_snapshot(
        kind=kind,
        view_key=view_key,
        evidence=evidence,
        result=reviewed,
    )

    payload = json.loads(saved.read_text(encoding="utf-8"))

    payload["review"] = review_metadata

    saved.write_text(
        json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
            sort_keys=True,
        ) + "\n",
        encoding="utf-8",
    )

    # Verify that the published snapshot remains valid.
    verified = load_snapshot(kind, view_key, evidence)

    if verified["summary"] != summary:
        raise RuntimeError("Saved assessment verification failed")

    print(f"\nApproved channel: {channel}")
    print("Validation: PASS")
    print("Evidence IDs:", verified["evidence_ids"])
    print("Saved snapshot:", saved)
    print("\n=== APPROVED ASSESSMENT ===")
    print(verified["summary"])


if __name__ == "__main__":
    main()
