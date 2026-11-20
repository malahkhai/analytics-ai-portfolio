"""Presentation-only parsing of Flavie's validated summary text.

No values, calculations, attributions, or inferences are added. Only explicit
section labels in the generated text determine the displayed sections.
"""
from __future__ import annotations

import re

_LABEL = re.compile(
    r"(?<![A-Za-z0-9])(?:\*\*)?"
    r"(Key finding|Executive assessment|Business implication|Why it matters|"
    r"Recommended action|Next validation check|Next validation|Next step)"
    r"\s*:(?:\*\*)?\s*",
    flags=re.IGNORECASE,
)
_SECTIONS = {
    "key finding": "Key finding",
    "executive assessment": "Key finding",
    "business implication": "Business implication",
    "why it matters": "Business implication",
    "recommended action": "Recommended action",
    "next validation check": "Recommended action",
    "next validation": "Recommended action",
    "next step": "Recommended action",
}
_ORDER = ("Key finding", "Business implication", "Recommended action")


def split_flavie_story(summary: str) -> list[tuple[str, str]]:
    """Split explicitly labeled content, never fabricate missing sections.

    Previously generated one-paragraph assessments remain readable under a
    neutral 'Assessment' heading; newly generated narratives request 3 labels.
    """
    if not isinstance(summary, str):
        raise TypeError("A Flavie summary must be text")
    text = summary.strip()
    if not text:
        return []
    matches = list(_LABEL.finditer(text))
    if not matches:
        return [("Assessment", text)]
    by_section: dict[str, list[str]] = {heading: [] for heading in _ORDER}
    prefix = text[:matches[0].start()].strip()
    if prefix:
        by_section["Key finding"].append(prefix)
    for i, match in enumerate(matches):
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        content = text[start:end].strip()
        if content:
            heading = _SECTIONS[match.group(1).lower()]
            by_section[heading].append(content)
    result = [(heading, "\n\n".join(by_section[heading])) for heading in _ORDER if by_section[heading]]
    return result or [("Assessment", text)]
