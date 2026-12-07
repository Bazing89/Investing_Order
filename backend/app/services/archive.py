"""Turns an upload's files, zips included, into one flat list of files to store.

A zip is opened, never extracted: each member is streamed straight into storage.save under
a random name, so a member path like "../../etc/passwd" can't escape the uploads folder.
Plain blocking io, so the upload route calls it through run_in_threadpool.
"""

import re
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import BinaryIO

from app.services import storage

ZIP_SUFFIX = ".zip"
# persona portfolios keep the eval answers and a catalogue of the corpus here. indexing them
# would hand chat the ground truth, so they're left out
SKIPPED_FOLDERS = {"evaluation", "metadata"}
SKIPPED_NAMES = re.compile(r"ground_truth|evaluation_guide|metadata_catalog", re.IGNORECASE)


class ArchiveError(Exception):
    """The zip can't be used. The message is safe to show the user."""


@dataclass
class Entry:
    """One file to store: a plain upload or a zip member."""

    name: str
    open: Callable[[], BinaryIO]
    source_path: str | None = None  # where it sat inside its zip
    from_zip: bool = False
    # files from one portfolio: a zip's top folder ("jane.zip/Jane_Doe"), "" for plain files.
    # a persona profile in the group decides whose employee row they all go on
    group: str = ""


def rewound(file: BinaryIO) -> BinaryIO:
    """A plain upload, read from the start: it may already have been read for its name."""
    file.seek(0)
    return file


def check_name(raw: str) -> str:
    """The file's own name, without folders. Raises ValueError with a user-facing reason."""
    name = PurePosixPath(raw.replace("\\", "/")).name.strip()
    if not name:
        raise ValueError("A file has no name")
    # postgres text can't hold NUL bytes, without this the insert crashes with a 500
    if "\x00" in name:
        raise ValueError("A file name has invalid characters")
    return name


def is_skipped(path: str) -> bool:
    """Junk and eval files a zip may carry, which are never uploaded."""
    parts = PurePosixPath(path.replace("\\", "/")).parts
    if not parts or "__MACOSX" in parts or any(p.startswith(".") for p in parts):
        return True
    # "06_Evaluation" → "evaluation"
    folders = {re.sub(r"^[\d_]+", "", part.lower()) for part in parts[:-1]}
    return bool(folders & SKIPPED_FOLDERS) or bool(SKIPPED_NAMES.search(parts[-1]))


def members(source: BinaryIO, zip_name: str, max_files: int, max_total_bytes: int) -> list[Entry]:
    """The supported files inside one zip, checked before anything is stored.

    Unsupported types are skipped rather than failing the zip: a portfolio may hold
    spreadsheets next to its supported documents and images.

    Raises:
        ArchiveError: If it isn't a zip, has too many files, or unpacks too large.
    """
    try:
        archive = zipfile.ZipFile(source)
    except (zipfile.BadZipFile, OSError):
        raise ArchiveError(f"{zip_name}: not a valid zip file") from None
    entries, total = [], 0
    for info in archive.infolist():
        if info.is_dir() or is_skipped(info.filename):
            continue
        try:
            name = check_name(info.filename)
        except ValueError:
            continue
        if PurePosixPath(name).suffix.lower() not in storage.ALLOWED_SUFFIXES:
            continue  # zips inside zips too
        # the declared size, checked early. storage.save counts the real bytes as well
        total += info.file_size
        if total > max_total_bytes:
            raise ArchiveError(f"{zip_name}: unpacks to more than the upload limit")
        parts = PurePosixPath(info.filename.replace("\\", "/")).parts
        # a zip of one portfolio usually wraps it in a folder, a zip of several has one each
        top = parts[0] if len(parts) > 1 else ""
        entries.append(
            Entry(
                name,
                lambda info=info: archive.open(info),
                source_path=f"{zip_name}/{info.filename}",
                from_zip=True,
                group=f"{zip_name}/{top}".rstrip("/"),
            )
        )
        if len(entries) > max_files:
            raise ArchiveError(f"{zip_name}: more than {max_files} files")
    if not entries:
        raise ArchiveError(f"{zip_name}: no supported files inside")
    return entries
