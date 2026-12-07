from langchain_core.documents import Document

from app.services.ingestion.splitter import SectionSplitter, word_count

PERSONA = {"persona": "Bob Reynolds", "source": "review.md"}


def sentences(count: int, word: str) -> str:
    """count ten-word sentences."""
    return " ".join(f"{word} " * 9 + f"{word}{i}." for i in range(count))


def test_sections_follow_headings() -> None:
    text = (
        "# Bid Review\n\n## Risks\n\nSoft clay.\n\n### Schedule\n\nTight.\n\n## Decision\n\nNo-go."
    )

    chunks = SectionSplitter().split_documents([Document(text, metadata=PERSONA)])

    assert [c.metadata["section"] for c in chunks] == ["Risks", "Risks > Schedule", "Decision"]
    assert [c.metadata["section_index"] for c in chunks] == [0, 1, 2]
    assert chunks[1].page_content == "### Schedule\n\nTight."
    assert chunks[1].metadata["context_header"] == "[Bob Reynolds | Bid Review | Risks > Schedule]"
    assert chunks[1].metadata["source"] == "review.md"


def test_long_sections_are_chunked_with_one_sentence_overlap() -> None:
    text = f"## Notes\n\n{sentences(20, 'alpha')}\n\n{sentences(20, 'beta')}"

    chunks = SectionSplitter(chunk_words=210).split_documents([Document(text, metadata=PERSONA)])

    assert [c.metadata["chunk_index"] for c in chunks] == [0, 1]
    assert chunks[1].page_content.startswith("alpha " * 9 + "alpha19.\n\nbeta")
    assert {c.metadata["section_text"] for c in chunks} == {text}


def test_speaker_turns_are_never_split() -> None:
    turns = [f"**[08:0{i}] Bob:** {sentences(5, 'pile')}" for i in range(6)]

    doc = Document("\n\n".join(turns), metadata=PERSONA)
    chunks = SectionSplitter(chunk_words=100, window_words=200).split_documents([doc])

    assert [c.metadata["section_index"] for c in chunks] == [0, 0, 1, 1]
    assert all(c.page_content.endswith("pile4.") for c in chunks)


def test_tables_are_capped_at_whole_rows() -> None:
    rows = "\n".join(f"B-{i} 12ft silty clay N14" for i in range(300))  # 1500 words, no "."

    doc = Document(rows, metadata=PERSONA)
    chunks = SectionSplitter(chunk_words=60, window_words=300).split_documents([doc])

    assert {c.metadata["section_index"] for c in chunks} == {0, 1, 2, 3, 4}
    assert {word_count(c.metadata["section_text"]) for c in chunks} == {300}
    assert {word_count(c.page_content) for c in chunks} == {60}
    assert all(len(row.split()) == 5 for c in chunks for row in c.page_content.splitlines())


def test_pages_without_headings_are_sections_named_after_the_file() -> None:
    pages = [Document(f"Page {n} text.", metadata={**PERSONA, "page": n}) for n in (1, 2)]

    chunks = SectionSplitter().split_documents(pages)

    assert [c.metadata["section"] for c in chunks] == ["review", "review"]
    assert [(c.metadata["section_index"], c.metadata["page"]) for c in chunks] == [(0, 1), (1, 2)]
    assert chunks[0].metadata["context_header"] == "[Bob Reynolds | review]"
