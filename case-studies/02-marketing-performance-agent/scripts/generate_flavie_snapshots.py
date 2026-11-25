
"""Generate approved Gemini snapshots for Flavie's public demo.

Run locally in Live Mode only.
No Gemini requests are made without --generate.
"""
import json
import time
from pathlib import Path
import argparse

from src.dashboard_reporting import (
    overview_evidence,
    campaign_evidence,
)
from src.flavie_ai import configured, generate
from src.flavie_mode import uses_live_gemini
from src.flavie_snapshot_store import (
    evidence_fingerprint,
    load_snapshot,
    save_snapshot,
    snapshot_path,
)
from src.streamlit_budget_adapter import (
    channel_history,
    campaign_history,
    load_inputs,
)


def main():
    parser = argparse.ArgumentParser(
        description="Generate Flavie's approved overview assessment."
    )
    parser.add_argument(
        "--generate",
        action="store_true",
        help="Call Gemini once and save the validated response.",
    )
    parser.add_argument(
    "--channel",
    type=str,
    help=(
        "Generate or preview a historical channel assessment. "
        "Example: --channel 'Paid Social'"
    ),
    )
    args = parser.parse_args()


    # Load the same historical data used by Streamlit.
    data = load_inputs()
    history = channel_history(data)

    if args.channel:
        # Match channel names without requiring exact capitalization.
        available_channels = [
            row["Channel"] for row in history
        ]

        matching_channels = [
            name
            for name in available_channels
            if name.casefold() == args.channel.strip().casefold()
        ]

        if not matching_channels:
            raise SystemExit(
                f"Unknown channel: {args.channel!r}. "
                f"Available channels: {', '.join(available_channels)}"
            )

        channel = matching_channels[0]

        # Exactly the same campaign evidence as Streamlit.
        campaigns = campaign_history(data, channel)
        evidence = campaign_evidence(campaigns, channel)

        kind = "campaign_investigation"
        view_key = (
            "campaign_"
            + channel.lower().replace(" ", "_")
        )

    else:
        # Existing executive overview behavior remains unchanged.
        evidence = overview_evidence(history)

        kind = "executive_overview"
        view_key = "executive_overview"

    destination = snapshot_path(view_key)

    print("\n=== FLAVIE SNAPSHOT PREVIEW ===")
    print("View:", view_key)
    print("Evidence count:", len(evidence))
    print("Evidence fingerprint:", evidence_fingerprint(evidence))
    print("Destination:", destination)

    for item in evidence:
        print(f"{item['id']}: {item['text']}")

    if not args.generate:
        print("\nPreview only. No Gemini request made.")
        return

    # Require explicit Live Mode before making an API request.
    if not uses_live_gemini():
        raise SystemExit(
            "Generation requires FLAVIE_MODE=live."
        )

    if not configured():
        raise SystemExit(
            "Gemini is not configured in this terminal."
        )

    # Never overwrite an approved snapshot automatically.
    if destination.exists():
        raise SystemExit(
            f"Snapshot already exists: {destination}"
        )

        print("\nRequesting one validated Gemini assessment...")

    def capture_draft(raw_text, finish_reason):
        # Drafts are local development artifacts, not public snapshots.
        project_root = Path(__file__).resolve().parents[1]
        draft_dir = project_root / "outputs" / "flavie_drafts"
        draft_dir.mkdir(parents=True, exist_ok=True)

        draft_path = draft_dir / f"{view_key}_{time.time_ns()}.json"

        draft = {
            "status": "unapproved",
            "kind": kind,
            "view_key": view_key,
            "evidence_sha256": evidence_fingerprint(evidence),
            "finish_reason": finish_reason,
            "raw_response": raw_text,
        }

        draft_path.write_text(
            json.dumps(
                draft,
                indent=2,
                ensure_ascii=False,
            ) + "\n",
            encoding="utf-8",
        )

        print("Local unapproved draft saved:", draft_path)

    result = generate(
        kind,
        evidence,
        draft_callback=capture_draft,
    )

    saved = save_snapshot(
        kind=kind,
        view_key=view_key,
        evidence=evidence,
        result=result,
    )

    # Read it back to verify the saved evidence matches.
    verified = load_snapshot(kind, view_key, evidence)

    print("\nSnapshot saved:", saved)
    print("Verification: PASS")
    print("Evidence IDs:", verified["evidence_ids"])
    print("\n=== SAVED ASSESSMENT ===")
    print(verified["summary"])


if __name__ == "__main__":
    main()
