"""Split loaded Markdown into sections and chunks, the same way as retrieval/chunking.py."""

import re
from collections.abc import Sequence
from itertools import pairwise
from pathlib import PurePosixPath
from typing import Any

from langchain_core.documents import BaseDocumentTransformer, Document

DISCLAIMER_RE = re.compile(r"(?i)synthetic|fictional")
DISCLAIMER_CONTEXT_RE = re.compile(r"(?i)knowledge factory|capstone")
RULE_RE = re.compile(r"^\s*-{3,}\s*$")  # a --- divider line
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
TURN_RE = re.compile(r"^\*\*\[\d{1,2}:\d{2}(?::\d{2})?\]", re.MULTILINE)  # **[08:00:14] Name:**
SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+")
PARAGRAPH_RE = re.compile(r"\n\s*\n")

FIT_FACTOR = 1.3  # a section up to 1.3 x chunk_words stays one chunk (keeps every Q&A pair whole)
MIN_CHUNK_WORDS = 60  # a smaller leftover at the end of a section joins the chunk before it
MAX_OVERLAP_WORDS = 50  # no overlap when the previous chunk's last sentence is longer


def word_count(text: str) -> int:
    return len(text.split())


def clean(text: str) -> str:
    """Removes the synthetic data's disclaimer lines and --- dividers."""
    kept = [
        line
        for line in text.splitlines()
        if not RULE_RE.match(line)
        and not (DISCLAIMER_RE.search(line) and DISCLAIMER_CONTEXT_RE.search(line))
    ]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def split_title(text: str, source: str) -> tuple[str, str]:
    """Take the first '# ' heading as the title or fall back to the file name."""
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        return lines[0][2:].strip(), "\n".join(lines[1:]).strip()
    return PurePosixPath(source).stem.replace("_", " "), text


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
        n = word_count(piece)
        if current and words + n > max_words:
            groups.append(sep.join(current))
            current, words = [], 0
        current.append(piece)
        words += n
    if current:
        groups.append(sep.join(current))
    return groups


def cut(text: str, max_words: int) -> list[str]:
    """Last resort for text with no sentence ends, like a table: whole lines where they fit,
    otherwise every max_words words."""
    if word_count(text) <= max_words:
        return [text]
    lines = text.splitlines()
    if len(lines) == 1:
        words = text.split()
        return [" ".join(words[i : i + max_words]) for i in range(0, len(words), max_words)]
    return pack([part for line in lines for part in cut(line, max_words)], max_words, sep="\n")


def split_turns(text: str) -> list[str]:
    """Cut text at each speaker turn."""
    bounds = [0, *(m.start() for m in TURN_RE.finditer(text)), len(text)]
    return [text[a:b].strip() for a, b in pairwise(bounds) if text[a:b].strip()]


def split_sections(text: str, window_words: int) -> list[tuple[str, str]]:
    """Heading sections; sections with speaker turns are cut into windows of whole turns.
    Text before the first turn (attendees, purpose) becomes its own section. Other sections
    longer than window_words are cut into windows of whole paragraphs."""
    out = []
    for section, body in split_headings(text):
        if not TURN_RE.search(body):
            if word_count(body) <= window_words * FIT_FACTOR:
                out.append((section, body))
            else:
                windows = pack(pieces_for(body, window_words), window_words)
                out.extend((section, window) for window in windows)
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


def pieces_for(text: str, chunk_words: int) -> list[str]:
    """Speaker turns if there are any, paragraphs otherwise.
    A piece too big for one chunk is cut at sentence ends, and a sentence that is still too
    big is cut by cut()."""
    if TURN_RE.search(text):
        pieces = split_turns(text)
    else:
        pieces = [p.strip() for p in PARAGRAPH_RE.split(text) if p.strip()]
    out = []
    for piece in pieces:
        if word_count(piece) > chunk_words * FIT_FACTOR:
            sentences = SENTENCE_END_RE.split(piece)
            parts = [part for sentence in sentences for part in cut(sentence, chunk_words)]
            out.extend(pack(parts, chunk_words, sep=" "))
        else:
            out.append(piece)
    return out


def split_chunks(text: str, chunk_words: int) -> list[str]:
    """One section's chunks, each starting with the last sentence of the chunk before it."""
    if word_count(text) <= chunk_words * FIT_FACTOR:
        return [text]
    texts = pack(pieces_for(text, chunk_words), chunk_words)
    if len(texts) > 1 and word_count(texts[-1]) < MIN_CHUNK_WORDS:
        tail = texts.pop()
        texts[-1] += "\n\n" + tail
    overlapped = texts[:1]
    for previous, current in pairwise(texts):
        last = SENTENCE_END_RE.split(previous.strip())[-1]
        overlapped.append(
            current if word_count(last) > MAX_OVERLAP_WORDS else f"{last}\n\n{current}"
        )
    return overlapped


def context_header(*parts: str) -> str:
    """[Persona | Document | Section], skipping any part that is missing."""
    return "[" + " | ".join(part for part in parts if part) + "]"


class SectionSplitter(BaseDocumentTransformer):
    """LangChain splitter that keeps sections whole for the model and cuts them into chunks.

    Args:
        chunk_words: Target chunk size in words.
        window_words: Longest section in words.
    """

    def __init__(self, chunk_words: int = 250, window_words: int = 800) -> None:
        self.chunk_words = chunk_words
        self.window_words = window_words

    def split_documents(self, documents: Sequence[Document]) -> list[Document]:
        """Chunks of one file's Documents (all pages of one PDF, for example), in order.

        Each chunk keeps its Document's metadata and adds:
            title: the first "# " heading, or the file name.
            section: the heading path, or the title if the text had no heading.
            section_index: the section's position in the file, counted across pages.
            section_text: the whole section, which is what the model reads.
            chunk_index: the chunk's position in its section.
            context_header: [Persona | Document | Section], searched along with the chunk.
        """
        chunks, section_index = [], 0
        for document in documents:
            title, body = split_title(clean(document.page_content), document.metadata["source"])
            for section, section_text in split_sections(body, self.window_words):
                header = context_header(document.metadata.get("persona"), title, section)
                for chunk_index, text in enumerate(split_chunks(section_text, self.chunk_words)):
                    metadata = {
                        **document.metadata,
                        "title": title,
                        "section": section or title,
                        "section_index": section_index,
                        "section_text": section_text,
                        "chunk_index": chunk_index,
                        "context_header": header,
                    }
                    chunks.append(Document(page_content=text, metadata=metadata))
                section_index += 1
        return chunks

    def transform_documents(self, documents: Sequence[Document], **kwargs: Any) -> list[Document]:
        """The name LangChain pipelines call; the same as split_documents."""
        return self.split_documents(documents)
