
"""Store validated Gemini assessments for Flavie's public demo.

Snapshot files are generated locally, then committed to Git.
Public Demo Mode only reads them; it never calls Gemini.
"""

import hashlib
import json
import re
from pathlib import Path

from src.flavie_ai import validate_narrative


PROJECT_ROOT = Path(__file__).resolve().parents[1]

SNAPSHOT_DIR = (
    PROJECT_ROOT / "artifacts" / "flavie_snapshots"
)

SNAPSHOT_VERSION = 1


def evidence_fingerprint(evidence: list[dict]) -> str:
    """Create a reproducible SHA-256 fingerprint of evidence."""

    encoded = json.dumps(
        evidence,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def snapshot_path(
    view_key: str,
    snapshot_dir: Path = SNAPSHOT_DIR,
) -> Path:
    """Return a safe filename for a saved assessment."""

    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}", view_key):
        raise ValueError("Invalid Flavie snapshot key")

    return Path(snapshot_dir) / f"{view_key}.json"


def save_snapshot(
    kind: str,
    view_key: str,
    evidence: list[dict],
    result: dict,
    snapshot_dir: Path = SNAPSHOT_DIR,
) -> Path:
    """Validate and save a Gemini response with its evidence fingerprint."""

    validated = validate_narrative(result, evidence)

    payload = {
        "snapshot_version": SNAPSHOT_VERSION,
        "kind": kind,
        "view_key": view_key,
        "evidence_sha256": evidence_fingerprint(evidence),
        "assessment": validated,
    }

    destination = snapshot_path(view_key, snapshot_dir)
    destination.parent.mkdir(parents=True, exist_ok=True)

    destination.write_text(
        json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
            sort_keys=True,
        ) + "\n",
        encoding="utf-8",
    )

    return destination


def load_snapshot(
    kind: str,
    view_key: str,
    evidence: list[dict],
    snapshot_dir: Path = SNAPSHOT_DIR,
) -> dict | None:
    """Load a snapshot only when its current evidence matches."""

    path = snapshot_path(view_key, snapshot_dir)

    if not path.is_file():
        return None

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid Flavie snapshot file") from exc

    if (
        payload.get("snapshot_version") != SNAPSHOT_VERSION
        or payload.get("kind") != kind
        or payload.get("view_key") != view_key
    ):
        raise ValueError("Flavie snapshot metadata mismatch")

    expected = evidence_fingerprint(evidence)

    if payload.get("evidence_sha256") != expected:
        raise ValueError(
            "Flavie snapshot is outdated: evidence has changed"
        )

    return validate_narrative(payload["assessment"], evidence)
