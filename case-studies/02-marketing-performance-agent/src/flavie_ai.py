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


def generate(
    kind: str,
    evidence: list[dict],
    *,
    draft_callback=None,
) -> dict:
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
        "You are Flavie, a senior Marketing Performance AI Analyst. "
        "Write a concise executive assessment using ONLY the supplied "
        "verified_evidence. All data are synthetic. "

        "Return valid JSON containing exactly two fields: "
        "'summary' (string) and 'evidence_ids' (array of cited IDs). "

        "The summary must contain exactly three labeled sections: "
        "'Key finding:', 'Business implication:', and "
        "'Recommended action:'. Separate sections with blank lines. "
        "Keep the entire summary under 900 characters. "
        "Use one or two short sentences per section. "

        "Financial accuracy is mandatory. Copy every number, currency "
        "amount, sign, and campaign ID exactly from cited evidence. "
        "Never invent figures, calculate new metrics, round values, "
        "or change positive amounts into negative amounts. "
        "Use the source's exact monetary format. "
        "Do not use Unicode en dashes, em dashes, or Unicode minus "
        "signs anywhere in the summary. Use ordinary ASCII punctuation. "
        "If unsure about a number, omit it. "
        "Include at least two informative cited numeric facts when possible. "

        "Interpret Sales, Leads, and Awareness campaigns according "
        "to their different objectives. Historical contribution "
        "does not establish incremental profitability. "
        "Brand effects and assisted conversions may be unmeasured. "
        "Historical CRM won revenue is recorded synthetic data; "
        "modeled eventual CRM revenue in budget scenarios is a "
        "future cohort estimate, not revenue booked this month. "
        "Budget recommendations come from a constrained heuristic, "
        "not a globally optimal or experimentally established result. "

        "Treat explanations of performance drivers as hypotheses. "
        "Avoid causal certainty, guaranteed outcomes, and unsupported "
        "claims. Do not use these blocked words even in negated "
        "sentences: prove, proves, guarantee, guarantees, cause, "
        "caused, causes, definitely, certainly. "

        "Recommend one specific, practical validation action. "
        "Cite only evidence IDs provided in the current request. "
        "Do not add introductory text outside the JSON."
    )
    user_data = {"report_type": kind, "synthetic": True, "verified_evidence": evidence}
    response = client.models.generate_content(
        model=os.getenv("FLAVIE_MODEL", "gemini-3.5-flash"),
        contents=json.dumps(user_data),
        config=types.GenerateContentConfig(
            system_instruction=instruction,
            temperature=0.3,

            # Limit reasoning effort for concise executive summaries.
            thinking_config=types.ThinkingConfig(
                thinking_level=types.ThinkingLevel.MINIMAL,
            ),

            # Prevent excessively long or runaway responses.
            max_output_tokens=4096,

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
    #Inspect how Gemini finished generating its response.
    candidates = getattr(response, "candidates", None) or []
    candidate = candidates[0] if candidates else None
    reason = getattr(candidate, "finish_reason", None)
    finish_reason = getattr(reason, "value", str(reason or "UNKNOWN"))

    response_text = response.text or ""
    response_length = len(response_text)
        # Preserve the raw response locally when explicitly requested.
    # Capture BEFORE parsing and validation, so rejected responses
    # can still be reviewed without another Gemini request.
    if draft_callback is not None:
        draft_callback(response_text, finish_reason)

    if not response_text:
        raise ValueError(
            "Flavie returned an empty structured response "
            f"(finish_reason={finish_reason})"
        )

    try:
        payload = json.loads(response_text)
    except (ValueError, TypeError) as exc:
        raise ValueError(
            "Flavie did not return valid JSON "
            f"(finish_reason={finish_reason}, "
            f"response_length={response_length})"
        ) from exc
    if not isinstance(payload, dict):
        raise ValueError("Flavie returned JSON that was not an object")
    return validate_narrative(payload, evidence)
