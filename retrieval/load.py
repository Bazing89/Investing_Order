"""Read the synthetic persona files that are allowed into the index."""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from config import get_settings

DOC_TYPES = {
    "01": "profile",
    "02": "email",
    "03": "transcript",
    "04": "interview_qa",
    "05": "knowledge_doc",
}


@dataclass(frozen=True)
class SourceFile:
    persona: str
    path: str
    doc_type: str
    text: str


def is_excluded(path: PurePosixPath, patterns: list[str]) -> bool:
    return any(path.match(pattern) for pattern in patterns)


def load_persona(persona_dir: Path, patterns: list[str]) -> list[SourceFile]:
    files = []
    for file in sorted(persona_dir.rglob("*.md")):
        rel = PurePosixPath(file.relative_to(persona_dir).as_posix())
        if is_excluded(rel, patterns):
            continue
        doc_type = DOC_TYPES.get(rel.parts[0][:2])
        if doc_type is None:
            raise ValueError(
                f"{persona_dir.name}/{rel}: unknown folder, add it to DOC_TYPES or exclude it"
            )
        text = file.read_text(encoding="utf-8")
        files.append(SourceFile(persona_dir.name, str(rel), doc_type, text))
    return files


def load_all() -> dict[str, list[SourceFile]]:
    settings = get_settings()
    persona_dirs = sorted(d for d in settings.data_dir.iterdir() if d.is_dir())
    return {d.name: load_persona(d, settings.exclude_patterns) for d in persona_dirs}


if __name__ == "__main__":
    for persona, files in load_all().items():
        counts = Counter(f.doc_type for f in files)
        print(f"{persona:15} {len(files):3} files  {dict(counts)}")
