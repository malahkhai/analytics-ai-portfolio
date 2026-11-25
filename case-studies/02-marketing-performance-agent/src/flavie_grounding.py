"""Ensure Flavie only repeats exact numbers found in her cited source evidence.

This guards quantitative claims; it cannot automatically prove every qualitative
inference. Always display verified source facts separately from AI commentary.
"""
from __future__ import annotations

import re

_NUMBER = re.compile(
    r"(?<![\w])(?:[€$]\s*)?[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)"
    r"(?:\.\d+)?(?:%|x|pt)?(?![\w])"
)
_CAMPAIGN = re.compile(r"(?<![A-Za-z0-9])C\d{3,8}\b")
_CAUSAL = re.compile(r"\b(proves?|guarantees?|caused?|causes?|definitely|certainly)\b", re.I)

# Reject ambiguous Unicode dashes or minus signs before numbers.
# Gemini must use the exact signed formatting from the evidence.
_AMBIGUOUS_NUMERIC_SIGN = re.compile(
    r"[\u2010-\u2015\u2212]\s*(?:[€$]\s*)?[+-]?\s*(?=\d)"
)



def validate_grounded_narrative(payload: dict, evidence: list[dict]) -> dict:
    """Reject invented numbers, improperly rounded amounts and uncited IDs."""
    if not isinstance(payload, dict):
        raise ValueError("Flavie returned an invalid narrative object")
    summary, ids = payload.get("summary"), payload.get("evidence_ids")
    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("Flavie returned no text summary")
    if not (25 <= len(summary.strip()) <= 1800):
        raise ValueError("Flavie returned an invalid summary length")
    if (not isinstance(ids, list) or not ids or
        any(not isinstance(i, str) for i in ids) or
        len(ids) != len(set(ids))):
        raise ValueError("Flavie returned invalid evidence references")
    # Reject nonstandard numeric signs before checking exact values.
    # A Unicode dash must not make a positive value appear negative.
    if _AMBIGUOUS_NUMERIC_SIGN.search(summary):
        raise ValueError(
            "Flavie used an ambiguous Unicode numeric sign. "
            "Financial amounts must preserve the exact signed "
            "format used in the verified evidence."
        )
    catalog = {item["id"]: item["text"] for item in evidence}
    if not set(ids).issubset(catalog):
        raise ValueError("Flavie cited a non-existent evidence record")
    cited: str = " ".join(catalog[i] for i in ids)
    # Preserve exact values while allowing a cited monetary figure
    # to appear without its currency prefix in the narrative.
    cited_number_tokens = set(_NUMBER.findall(cited))
    valid_numbers = set(cited_number_tokens)

    for source_token in cited_number_tokens:
        if source_token.startswith(("€", "$")):
            bare_token = re.sub(
                r"^[€$]\s*", "", source_token
            )
            valid_numbers.add(bare_token)

    valid_campaigns = set(_CAMPAIGN.findall(cited))
    for token in _NUMBER.findall(summary):
        if token not in valid_numbers:
            matching_source_ids = [
                item["id"]
                for item in evidence
                if token in item["text"]
            ]
            raise ValueError(
                f"Unsupported numerical claim: {token} "
                "(numbers outside cited evidence; "
                f"cited IDs: {', '.join(ids)}; "
                f"source records containing amount: "
                f"{', '.join(matching_source_ids) or 'none'})"
            )

    for token in _CAMPAIGN.findall(summary):
        if token not in valid_campaigns:
            raise ValueError(f"Unsupported campaign reference: {token} (not in cited evidence)")
    match = _CAUSAL.search(summary)
    if match:
        raise ValueError(
            "Flavie used an unsupported causal or certainty claim "
            f"(blocked term: {match.group(0).lower()})"
        )
    return {"summary": summary.strip(), "evidence_ids": ids}
