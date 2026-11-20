"""Optional evidence-grounded Gemini commentary for the Flavie analyst.

The app always shows the immutable Python facts separately from AI prose.
Numeric facts remain in the verified evidence panel, not in model prose.
"""
from __future__ import annotations

import json
import os
import re


def configured() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY") or
                (os.environ.get("FLAVIE_VERTEXAI") == "1" and os.environ.get("GOOGLE_CLOUD_PROJECT")))


def validate_narrative(payload: dict, evidence: list[dict]) -> dict:
    """Validate structured narrative and every numerical claim against cited facts."""
    from src.flavie_grounding import validate_grounded_narrative
    return validate_grounded_narrative(payload, evidence)


def generate(kind: str, evidence: list[dict]) -> dict:
    """On-demand LLM analysis. Fails closed if credentials/SDK are missing."""
    if not configured():
        raise RuntimeError("Gemini credentials not configured; no AI narrative was generated")
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise RuntimeError("Install the optional Gemini SDK: python -m pip install google-genai") from exc

    if os.environ.get("GEMINI_API_KEY"):
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    else:
        client = genai.Client(vertexai=True,
                              project=os.environ["GOOGLE_CLOUD_PROJECT"],
                              location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"))

    # Versioned policy: numbers are allowed ONLY when copied from cited evidence.
    # executive-storytelling-v1: preserve numeric guardrails; request a concise 3-part analysis.
    instruction = (
        'You are Flavie, the Marketing Performance AI Analyst. Use only verified_evidence supplied in '
        'the current request. All data are synthetic. Write a clear, concise executive assessment '
        'suitable for a Marketing Director: what the evidence shows, why it may matter, and a useful '
        'next validation check. You MAY include exact currency amounts, counts and campaign IDs when '
        'copied character-for-character from evidence items you cite in evidence_ids. Include at '
        'least two informative, cited numeric facts when available. Never invent or calculate new '
        'figures, derive percentages, abbreviate, round monetary amounts, change signs, or make '
        'unsupported forecasts. Every numerical claim must be present in at least one cited evidence '
        'item. Cite only IDs supplied with the current report, never a different channel. Historical '
        'CRM closed-won revenue is a recorded outcome in the SYNTHETIC case-study dataset, not a '
        'future projection. In budget scenarios, additional CRM won revenue is a MODELED EVENTUAL '
        'cohort outcome, NOT sales booked within the planning month. Interpret individual campaigns '
        'relative to their objectives: Sales, Leads or Awareness. Negative direct contribution from '
        'an Awareness campaign is not evidence that its longer-term brand or assisted effects are '
        'worthless. The allocation is a constrained GREEDY HEURISTIC, not a proven global optimum or '
        'causal ROI. Hypotheses, attribution gaps, audience intent and recommended checks must be '
        'labeled as unverified, not presented as observed causes. Do not claim live monitoring, a '
        "real experiment, or guarantees. Return valid JSON with fields 'summary' (string) and "
        "'evidence_ids' (list of supporting IDs). Executive-storytelling-v1 format: inside the JSON "
        'summary string, write three short, explicitly labeled paragraphs in this order: "Key '
        'finding:", "Business implication:", and "Recommended action:". Separate paragraphs with two '
        'newline characters (escaped as \\n\\n in JSON). Keep wording decisive but restrained, and aim '
        'for no more than 3 sentences per paragraph and no more than 1500 characters overall. Do not '
        'merely repeat the KPI list. Explain what the selected business objective changes: for '
        'example, a contribution-oriented recommendation can rationally have fewer purchases than a '
        'purchases-oriented scenario, but ONLY make that comparison when the relevant scenario '
        'numbers exist in verified_evidence. Do not claim that negative contribution is typical for '
        'Awareness, that short-term results prove a channel inefficient, or that high relative '
        'contribution demonstrates causal efficiency. State unresolved effects as hypotheses, and '
        'recommend one specific future validation check. All numeric and campaign references in ALL '
        'three sections must appear character-for-character in your cited evidence records. '
    )
    user_data = {"report_type": kind, "synthetic": True, "verified_evidence": evidence}
    response = client.models.generate_content(
        model=os.getenv("FLAVIE_MODEL", "gemini-3.5-flash"),
        contents=json.dumps(user_data),
        config=types.GenerateContentConfig(
            system_instruction=instruction, temperature=0,
            response_mime_type="application/json",
            response_schema={
                "type": "OBJECT",
                "properties": {
                    "summary": {"type": "STRING"},
                    "evidence_ids": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                    },
                },
                "required": ["summary", "evidence_ids"],
            },
        ),
    )
    if not response.text:
        raise ValueError("Flavie returned an empty structured response")
    try:
        payload = json.loads(response.text)
    except (ValueError, TypeError) as exc:
        raise ValueError("Flavie did not return valid JSON") from exc
    if not isinstance(payload, dict):
        raise ValueError("Flavie returned JSON that was not an object")
    return validate_narrative(payload, evidence)
