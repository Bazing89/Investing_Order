"""Turns any uploaded file into Markdown text, as LangChain Documents.

Every format becomes Markdown so the splitter can find sections by heading: Word and HTML
headings become "#" headings. PDFs have no reliable headings, so each page is its own
Document with a page number.
"""

import re
from collections.abc import Iterator
from pathlib import Path

from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document
from markitdown import StreamInfo
from markitdown.converters import DocxConverter, HtmlConverter, PdfConverter

from app.core.config import Settings, get_settings
from app.services.ingestion.image import IMAGE_SUFFIXES, ImageReadError, extract_text

# a specific converter per type: MarkItDown's general convert() falls back to reading a
# damaged file as plain text, which would index its raw bytes
CONVERTERS = {
    ".pdf": PdfConverter(),
    ".docx": DocxConverter(),
    ".html": HtmlConverter(),
    ".htm": HtmlConverter(),
}
TEXT_SUFFIXES = {".md", ".txt"}
SUPPORTED_SUFFIXES = TEXT_SUFFIXES | CONVERTERS.keys() | IMAGE_SUFFIXES
PAGE_BREAK = "\f"  # the PDF converter separates pages with a form feed
BLANK_LINES_RE = re.compile(r"\n{3,}")


class LoadError(Exception):
    """The file couldn't be turned into text."""


def read_text(path: Path) -> str:
    """Read a text file as UTF-8, falling back to Windows-1252 for older files."""
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8-sig")  # -sig drops the byte-order mark some editors add
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def to_markdown(path: Path, name: str | None = None, *, settings: Settings | None = None) -> str:
    """Convert one file to Markdown.

    Args:
        path: The file on disk.
        name: The name to use in error messages, e.g. the uploaded name of a stored file.
            Defaults to the file's own name.

    Raises:
        LoadError: If the type is unsupported, or the file is unreadable or damaged.
    """
    name = name or path.name
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise LoadError(f"{name}: file type not supported")
    if suffix in IMAGE_SUFFIXES:
        try:
            return extract_text(path, name, settings or get_settings())
        except ImageReadError as error:
            raise LoadError(str(error)) from error
    try:
        if suffix in TEXT_SUFFIXES:
            return read_text(path)
        with path.open("rb") as file:
            info = StreamInfo(extension=suffix, filename=path.name)
            return CONVERTERS[suffix].convert(file, info).markdown
    except OSError as error:
        raise LoadError(f"{name}: file could not be read") from error
    except Exception as error:  # each converter's library raises its own errors
        raise LoadError(f"{name}: file is damaged or not a valid {suffix} file") from error


def normalize(text: str) -> str:
    """Same line endings and spacing for every format, so the splitter sees one shape."""
    # postgres can't store NUL characters, so they're dropped here
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    lines = [line.rstrip() for line in text.split("\n")]
    return BLANK_LINES_RE.sub("\n\n", "\n".join(lines)).strip()


def from_text(text: str, metadata: dict) -> list[Document]:
    """Documents for text that isn't a file, such as an approved interview transcript.

    Raises:
        LoadError: If there is no text.
    """
    content = normalize(text)
    if not content:
        raise LoadError(f"{metadata.get('source', 'text')}: no text found")
    return [Document(page_content=content, metadata=metadata)]


class MarkdownLoader(BaseLoader):
    """Loads one file as Markdown Documents: one per PDF page, otherwise one per file.

    Args:
        path: The stored file.
        metadata: Added to every Document, e.g. document id and persona. The loader adds
            "source" (the file name, unless given) and "page" for PDFs.
    """

    def __init__(
        self, path: str | Path, metadata: dict | None = None, *, settings: Settings | None = None
    ) -> None:
        self.settings = settings
        self.path = Path(path)
        self.metadata = {"source": self.path.name, **(metadata or {})}

    def lazy_load(self) -> Iterator[Document]:
        """Raises LoadError for unsupported, unreadable, damaged or empty files."""
        markdown = to_markdown(self.path, self.metadata["source"], settings=self.settings)
        if self.path.suffix.lower() != ".pdf":
            yield from from_text(markdown, self.metadata)
            return
        pages = [(n, normalize(page)) for n, page in enumerate(markdown.split(PAGE_BREAK), 1)]
        pages = [(n, text) for n, text in pages if text]  # numbers stay true to the PDF
        if not pages:
            raise LoadError(f"{self.metadata['source']}: no text found (it may be a scanned PDF)")
        for n, text in pages:
            yield Document(page_content=text, metadata={**self.metadata, "page": n})
