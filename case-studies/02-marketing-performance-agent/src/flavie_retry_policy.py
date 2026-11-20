"""Limit automatic retries to malformed Gemini output or transient service errors."""


def is_retryable_flavie_error(exc: Exception) -> bool:
    """Never immediately retry quota, permissions, auth or bad-request errors."""
    name = type(exc).__name__.lower()
    message = str(exc).lower()
    if any(term in message for term in (
        "429", "resource_exhausted", "quota exceeded", "quota_exceeded",
        "permission_denied", "permission denied", "403", "401", "unauthenticated",
        "invalid api key", "invalid argument", "400", "billing",
    )):
        return False
    if isinstance(exc, ValueError):
        # Invalid Gemini JSON/schema, missing evidence citations, overlong text.
        # A fresh generation can succeed without changing validation rules.
        return True
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True
    return any(tag in name for tag in ("servererror", "timeout", "connectionerror")) or any(
        term in message for term in ("503", "502", "500", "temporarily unavailable", "deadline exceeded")
    )


def safe_error_label(exc: Exception) -> str:
    """Display validation detail, but avoid exposing SDK request bodies or secrets."""
    if isinstance(exc, ValueError):
        return f"{type(exc).__name__}: {str(exc)[:180]}"
    return type(exc).__name__
