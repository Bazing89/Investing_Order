"""Select bounded, contiguous passages for the document readiness prompt."""

import re
from collections import defaultdict

DOCUMENT_BUDGET = 48_000
PASSAGE_LIMIT = 3_600
EVIDENCE = (
    re.compile(r"\b(decision|decided|chose|recommended|alternative|instead of)\b", re.I),
    re.compile(r"\b(because|trade.?off|constraint|risk|reason|compared)\b", re.I),
    re.compile(r"\b(outcomes?|results?|savings|saved|reduced|learned|lessons?)\b", re.I),
)
BOUNDARY = re.compile(r"(?<=[.!?])\s+|\n+")


def priority(text):
    # This ranks candidate evidence only. Readiness is judged by the existing rubric.
    return (sum(bool(pattern.search(text)) for pattern in EVIDENCE),
            len(text) <= PASSAGE_LIMIT, min(len(text), PASSAGE_LIMIT))


def passage(text, limit):
    if len(text) <= limit:
        return text
    end = max((m.start() for m in BOUNDARY.finditer(text) if m.start() <= limit), default=0)
    if not end:
        end = text.rfind(" ", 0, limit + 1)
    return text[:end if end > 0 else limit].rstrip()


def select_excerpts(rows):
    candidates = defaultdict(list)
    for row in rows:
        text = row["text"].strip()
        if text and text not in candidates[row["document_id"]]:
            candidates[row["document_id"]].append(text)
    if not candidates:
        return []

    for parts in candidates.values():
        parts.sort(key=priority, reverse=True)
    # Guarantee space for every sampled file. Spend the rest on complete sections
    # from sources with evidence across multiple dimensions, reusing unused space.
    baseline = min(PASSAGE_LIMIT, DOCUMENT_BUDGET // (2 * len(candidates)))
    extra = DOCUMENT_BUDGET - baseline * len(candidates)
    excerpts = []
    for doc_id, parts in sorted(candidates.items(), key=lambda item: priority(item[1][0]),
                                reverse=True):
        limit = min(PASSAGE_LIMIT, baseline + extra)
        chosen = passage(parts[0], limit)
        for part in parts[1:]:
            if len(chosen) + 2 + len(part) <= limit:
                chosen += "\n\n" + part
        extra += baseline - len(chosen)
        excerpts.append({"document_id": doc_id, "text": chosen})
    return excerpts
