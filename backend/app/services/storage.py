import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

# what the ingestion portal accepts (prd 6.1: pdfs, word docs, e-mails, blog posts, transcripts)
# FILE TYPES CAN BE DELETED OR ADDED AS NEEDED -dan
ALLOWED_SUFFIXES = {
    ".pdf",
    ".docx",
    ".txt",
    ".md",
    ".html",
    ".htm",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
}
# removed .doc, .eml and .msg: the ingestion loader can't read them, so they'd always fail


class FileTooLarge(Exception):
    pass


@dataclass
class StoredFile:
    path: Path
    size: int
    sha256: str


# local disk for now, swap this file out for azure blob later (prd 8: "connect the wires")
# files get a random name so two uploads called report.pdf can't overwrite each other
# plain blocking io, so routes call it through run_in_threadpool
def save(source: BinaryIO, folder: Path, suffix: str, max_bytes: int) -> StoredFile:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}{suffix}"
    digest = hashlib.sha256()
    size = 0
    try:
        with path.open("wb") as out:
            while chunk := source.read(1024 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    raise FileTooLarge
                digest.update(chunk)
                out.write(chunk)
    except BaseException:
        # never leave half-written files behind
        path.unlink(missing_ok=True)
        raise
    return StoredFile(path=path, size=size, sha256=digest.hexdigest())


def delete(path: str | Path) -> None:
    Path(path).unlink(missing_ok=True)


# turns a stored raw_path into a real path. uploads are saved relative to the storage root,
# older rows and imported documents can still hold an absolute path
def locate(raw_path: str, root: Path) -> Path:
    path = Path(raw_path)
    return path if path.is_absolute() else root / path


# true if the path is somewhere under root, used so delete only ever touches files we stored
def is_inside(path: str | Path, root: str | Path) -> bool:
    return Path(path).resolve().is_relative_to(Path(root).resolve())
