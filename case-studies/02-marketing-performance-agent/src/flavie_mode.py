"""Control whether Flavie uses demo or live AI behavior."""

import os

VALID_MODES = {"demo", "live"}


def current_mode() -> str:
    """Return the active Flavie execution mode."""

    mode = os.getenv("FLAVIE_MODE", "demo").strip().lower()

    if mode not in VALID_MODES:
        raise ValueError(
            f"Invalid FLAVIE_MODE: {mode!r}. "
            "Choose 'demo' or 'live'."
        )

    return mode


def uses_live_gemini() -> bool:
    """Allow live Gemini generation only in live mode."""

    return current_mode() == "live"

def guarded_generate(kind, evidence, generator):
    """Call Gemini only when Flavie is explicitly in Live Mode."""

    if not uses_live_gemini():
        raise RuntimeError(
            "Gemini generation is disabled in Demo Mode."
        )

    return generator(kind, evidence)