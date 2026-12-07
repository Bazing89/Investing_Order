"""Keyword topics for the "Common topics" panel, classified when each question is saved."""

import re

# Dictionary order sets priority when a question contains keywords from several topics.
# Each question receives at most one label, so put the more specific topics first.
TOPICS: dict[str, tuple[str, ...]] = {
    "Project handover": ("handover", "hand over", "handoff", "hand-off", "closeout", "lessons"),
    "Foundation decisions": ("foundation", "pile", "footing", "caisson", "bearing", "settlement"),
    "Site investigation": ("boring", "geotech", "soil", "groundwater", "subsurface", "test pit"),
    "Stormwater and drainage": ("stormwater", "drainage", "runoff", "flood", "culvert"),
    "Environmental": ("environmental", "contamina", "remediation", "wetland"),
    "Risk and governance": ("risk", "governance", "compliance", "liability", "permit", "safety"),
    "Cybersecurity": ("cyber", "phishing", "password", "breach", "malware"),
}
# \b only at the start, so "piles" and "footings" still match
# Compile once at import time; escaping keeps keywords literal if punctuation is added.
_PATTERNS = {
    topic: re.compile(r"\b(?:" + "|".join(map(re.escape, words)) + ")", re.IGNORECASE)
    for topic, words in TOPICS.items()
}


def classify(question: str) -> str | None:
    """The first topic whose keywords appear in the question, or None."""
    # Unmatched questions stay unlabeled and are excluded from the common-topics panel.
    return next((topic for topic, pattern in _PATTERNS.items() if pattern.search(question)), None)
