import re
from collections import defaultdict
from dataclasses import dataclass
from itertools import pairwise
from pathlib import PurePosixPath

from config import get_settings
from load import SourceFile, load_all

DISCLAIMER_RE = re.compile(r"(?i)synthetic|fictional")
DISCLAIMER_CONTEXT_RE = re.compile(r"(?i)knowledge factory|capstone")
RULE_RE = re.compile(r"^\s*-{3,}\s*$")  # a --- divider line
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
TURN_RE = re.compile(r"^\*\*\[\d{1,2}:\d{2}(?::\d{2})?\]", re.MULTILINE)  # **[08:00:14] Name:**
SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+")

FIT_FACTOR = 1.3  # a parent up to 1.3 x chunk_words stays one chunk (keeps every Q&A pair whole)
MIN_CHUNK_WORDS = 60  # a smaller leftover at the end of a parent joins the chunk before it
MAX_OVERLAP_WORDS = 50  # skips overlap condition if the chunk's sentence is longer


@dataclass(frozen=True)
class Parent:
    persona: str
    path: str
    doc_type: str
    title: str
    section: str  # heading path inside the document
    ordinal: int  # position within the document
    text: str


@dataclass(frozen=True)
class Chunk:
    parent: Parent
    ordinal: int  # position within the parent
    header: str  # [Persona | Document | Section], used only by the advanced method
    text: str


def clean(text: str) -> str:
    """Removes disclaimer lines, dividers, and collapses blank lines."""
    kept = [
        line
        for line in text.splitlines()
        if not RULE_RE.match(line)
        and not (DISCLAIMER_RE.search(line) and DISCLAIMER_CONTEXT_RE.search(line))
    ]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def split_title(text: str, path: str) -> tuple[str, str]:
    """Take the first '# ' heading as the title or fall back to the file name."""
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        return lines[0][2:].strip(), "\n".join(lines[1:]).strip()
    return PurePosixPath(path).stem.replace("_", " "), text


def has_body(text: str) -> bool:
    """True if the text has something besides heading lines."""
    return any(line.strip() and not HEADING_RE.match(line) for line in text.splitlines())


def split_headings(text: str) -> list[tuple[str, str]]:
    """Cut at every heading. Returns (heading path, text) with the heading line kept in the text.
    A heading with no text of its own is dropped, but stays in its children's paths."""
    sections, stack, current = [], [], []
    for line in text.splitlines() + ["# end"]:
        match = HEADING_RE.match(line)
        if match:
            body = "\n".join(current).strip()
            if has_body(body):
                sections.append((" > ".join(h for _, h in stack), body))
            level = len(match[1])
            stack = [s for s in stack if s[0] < level] + [(level, match[2])]
            current = [line]
        else:
            current.append(line)
    return sections


def pack(pieces: list[str], max_words: int, sep: str = "\n\n") -> list[str]:
    """Join pieces in order into groups of up to max_words; a piece is never split."""
    groups, current, words = [], [], 0
    for piece in pieces:
        n = len(piece.split())
        if current and words + n > max_words:
            groups.append(sep.join(current))
            current, words = [], 0
        current.append(piece)
        words += n
    if current:
        groups.append(sep.join(current))
    return groups


def split_turns(text: str) -> list[str]:
    """Cut text at each speaker turn."""
    bounds = [0, *(m.start() for m in TURN_RE.finditer(text)), len(text)]
    return [text[a:b].strip() for a, b in pairwise(bounds) if text[a:b].strip()]


def split_transcript(text: str, window_words: int) -> list[tuple[str, str]]:
    """Heading sections; sections with speaker turns are cut into windows of whole turns.
    Text before the first turn (attendees, purpose) becomes its own parent."""
    out = []
    for section, body in split_headings(text):
        if not TURN_RE.search(body):
            out.append((section, body))
            continue
        turns = split_turns(body)
        if not TURN_RE.match(turns[0]):
            lead = turns.pop(0)
            if has_body(lead):
                out.append((section, lead))
            else:
                turns[0] = lead + "\n\n" + turns[0]
        out.extend((section, window) for window in pack(turns, window_words))
    return out


def parents_for(file: SourceFile, window_words: int) -> list[Parent]:
    title, body = split_title(clean(file.text), file.path)
    if file.doc_type == "transcript":
        sections = split_transcript(body, window_words)
    else:
        sections = split_headings(body)
    return [
        Parent(file.persona, file.path, file.doc_type, title, section, i, text)
        for i, (section, text) in enumerate(sections)
    ]


def all_parents() -> list[Parent]:
    window = get_settings().transcript_window_words
    return [p for files in load_all().values() for f in files for p in parents_for(f, window)]


def word_count(text: str) -> int:
    return len(text.split())


def context_header(parent: Parent) -> str:
    parts = [parent.persona.replace("_", " "), parent.title, parent.section]
    return "[" + " | ".join(part for part in parts if part) + "]"


def pieces_for(parent: Parent, chunk_words: int) -> list[str]:
    """Speaker turns for transcripts, paragraphs otherwise.
    A piece too big for one chunk is cut at sentence ends."""
    if parent.doc_type == "transcript":
        pieces = split_turns(parent.text)
    else:
        pieces = [p.strip() for p in re.split(r"\n\s*\n", parent.text) if p.strip()]
    out = []
    for piece in pieces:
        if word_count(piece) > chunk_words * FIT_FACTOR:
            out.extend(pack(SENTENCE_END_RE.split(piece), chunk_words, sep=" "))
        else:
            out.append(piece)
    return out


def chunks_for(parent: Parent, chunk_words: int) -> list[Chunk]:
    if word_count(parent.text) <= chunk_words * FIT_FACTOR:
        texts = [parent.text]
    else:
        texts = pack(pieces_for(parent, chunk_words), chunk_words)
        if len(texts) > 1 and word_count(texts[-1]) < MIN_CHUNK_WORDS:
            tail = texts.pop()
            texts[-1] += "\n\n" + tail
    # one-sentence overlap: start each chunk with the last sentence of the chunk before it
    overlapped = texts[:1]
    for previous, text in pairwise(texts):
        last = SENTENCE_END_RE.split(previous.strip())[-1]
        overlapped.append(text if word_count(last) > MAX_OVERLAP_WORDS else f"{last}\n\n{text}")
    header = context_header(parent)
    return [Chunk(parent, i, header, text) for i, text in enumerate(overlapped)]


def all_chunks() -> list[Chunk]:
    chunk_words = get_settings().chunk_words
    return [c for p in all_parents() for c in chunks_for(p, chunk_words)]


if __name__ == "__main__":
    groups = defaultdict(list)
    for c in all_chunks():
        groups[(c.parent.persona, c.parent.doc_type)].append(word_count(c.text))
    for (persona, doc_type), words in sorted(groups.items()):
        words.sort()
        print(
            f"{persona:15} {doc_type:13} {len(words):4} chunks  "
            f"words min/median/max {words[0]}/{words[len(words) // 2]}/{words[-1]}"
        )
