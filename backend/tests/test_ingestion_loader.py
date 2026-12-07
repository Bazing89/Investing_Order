from pathlib import Path

import pytest

from app.services.ingestion.loader import LoadError, MarkdownLoader

SAMPLES = Path(__file__).parent / "fixtures" / "ingestion"
PERSONA = {"document_id": 7, "employee_id": 3, "persona": "Bob Reynolds"}


def test_word_headings_become_markdown_headings() -> None:
    [doc] = MarkdownLoader(SAMPLES / "review.docx", PERSONA).load()

    assert doc.page_content.startswith("# Stonegate Bid Review")
    assert "## Recommendation\n\nMy read is no-go." in doc.page_content
    assert doc.metadata == {**PERSONA, "source": "review.docx"}


def test_pdf_gives_one_document_per_page() -> None:
    docs = MarkdownLoader(SAMPLES / "notes.pdf", PERSONA).load()

    assert [d.metadata["page"] for d in docs] == [1, 2]
    assert docs[1].page_content == "Page two: recommend driven piles for the abutments."


@pytest.mark.parametrize(
    ("name", "content", "expected"),
    [
        # windows line endings, extra blank lines and a NUL, which postgres rejects
        ("notes.md", b"# Notes\r\n\r\n\r\n\r\nFirst point.\x00", "# Notes\n\nFirst point."),
        ("page.html", b"<h1>Lessons</h1><p>Never bid low.</p>", "# Lessons\n\nNever bid low."),
    ],
)
def test_text_formats_are_normalized_markdown(
    tmp_path: Path, name: str, content: bytes, expected: str
) -> None:
    path = tmp_path / name
    path.write_bytes(content)

    [doc] = MarkdownLoader(path).load()

    assert doc.page_content == expected


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("empty.txt", b"  \n\n", "empty.txt: no text found"),
        ("old.doc", b"anything", "old.doc: file type not supported"),
        ("broken.pdf", b"%PDF-1.4 not really a pdf", "broken.pdf: file is damaged"),
        ("broken.docx", b"PK\x03\x04 not really a docx", "broken.docx: file is damaged"),
        ("gone.md", None, "gone.md: file could not be read"),  # None: never created
    ],
)
def test_bad_files_raise_a_clear_error(
    tmp_path: Path, name: str, content: bytes | None, message: str
) -> None:
    path = tmp_path / name
    if content is not None:
        path.write_bytes(content)

    with pytest.raises(LoadError, match=message):
        MarkdownLoader(path).load()
