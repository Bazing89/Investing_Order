"""Project the searchable chunk embeddings into 3D for the embedding map.

The coordinates aren't stored: they're computed when the map is asked for and kept in memory
until the set of chunks changes. See README.md.
"""

import asyncio
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import numpy as np
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import Chunk, Document, Employee, Persona, PersonaSource, Section, User
from app.services.document_access import visible_to
from app.services.persona_access import persona_visible_to

LOG = logging.getLogger(__name__)

PREVIEW_CHARS = 200
PCA_DIMS = 50
CACHE_SIZE = 2

GroupBy = Literal["employee", "persona"]

# (stage, overall fraction 0..1). called from the worker thread too, so it must be cheap and
# thread-safe (the route only stores the latest value)
Progress = Callable[[str, float], None]

# how much of the bar each stage fills, so the umap epochs (the slow part once compiled) get
# most of it and the bar never runs backwards
LOADING, REDUCING, NEIGHBOURS = 0.05, 0.15, 0.25
LAYOUT_START, LAYOUT_END, GROUPING = 0.3, 0.95, 0.97


def _ignore(stage: str, fraction: float) -> None:
    pass


@dataclass(frozen=True)
class Point:
    id: int
    x: float
    y: float
    z: float
    category: str
    text_preview: str


@dataclass(frozen=True)
class Projection:
    points: list[Point]
    # more chunks exist than settings.embedding_map_max_points allows
    truncated: bool
    group_by: GroupBy = "employee"


# one chunk's place on the map, before it's coloured by employee or persona
@dataclass(frozen=True)
class _Placed:
    id: int
    document_id: int
    employee: str
    preview: str
    xyz: tuple[float, float, float]


@dataclass(frozen=True)
class _Layout:
    placed: list[_Placed]
    truncated: bool


# the same chunks chat search can find (retrieval.searchable_chunks), so the map shows
# what the bot actually searches
def _visible(query: Select, user: User, settings: Settings) -> Select:
    return (
        query.join(Section, Section.id == Chunk.section_id)
        .join(Document, Document.id == Section.document_id)
        .where(
            Chunk.embedding.is_not(None),
            Document.status == "indexed",
            Document.searchable,
            Document.embedding_model == settings.embed_model,
            visible_to(user),
        )
    )


class _EpochWriter:
    """A file for umap's tqdm bar: turns its "n/total" text into layout progress."""

    def __init__(self, report: Progress) -> None:
        self.report = report

    def write(self, text: str) -> None:
        found = re.findall(r"(\d+)/(\d+)", text)
        if found:
            done, total = (int(n) for n in found[-1])
            if total:
                share = min(done / total, 1.0)
                self.report("layout", LAYOUT_START + share * (LAYOUT_END - LAYOUT_START))

    def flush(self) -> None:
        pass


def project(vectors: np.ndarray, report: Progress = _ignore) -> np.ndarray:
    """Squash (n, d) embeddings to (n, 3) coordinates. Blocking, run it in a thread."""
    n = len(vectors)
    if n == 0:
        return np.zeros((0, 3), dtype=np.float32)
    # umap needs more points than neighbours, so a tiny map is just spread on a line
    if n < 4:
        return np.array([[i, 0.0, 0.0] for i in range(n)], dtype=np.float32)

    # imported here: umap loads numba, which is slow and only this route needs it
    import umap
    from sklearn.decomposition import PCA

    report("reducing", REDUCING)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    unit = vectors / np.where(norms == 0, 1, norms)
    # pca first: umap on 50 dimensions is far faster than on 1536 and keeps the clusters
    reduced = PCA(n_components=min(PCA_DIMS, n - 1), random_state=42).fit_transform(unit)
    # the neighbour search (and the numba compile on a first run) has no progress of its own
    report("neighbours", NEIGHBOURS)
    reducer = umap.UMAP(
        n_components=3,
        metric="cosine",
        n_neighbors=min(15, n - 1),
        min_dist=0.1,
        # fixed so the layout doesn't jump between refreshes. a seed means one thread anyway
        random_state=42,
        n_jobs=1,
        # pinned: umap's next default changes the layout algorithm and so every map
        compatibility_layout=True,
        # the epoch bar is the only progress umap gives; it goes to our writer, not stderr
        tqdm_kwds={
            "disable": False,
            "file": _EpochWriter(report),
            "bar_format": "{n}/{total}",
            "mininterval": 0.1,
        },
    )
    return reducer.fit_transform(reduced).astype(np.float32)


# Include the visible chunk IDs as well as counts: a permission change can swap which
# chunks are visible without changing either the count or newest ID.
_cache: dict[tuple, _Layout] = {}
_lock = asyncio.Lock()


def clear_cache() -> None:
    _cache.clear()


async def _layout(db: AsyncSession, user: User, settings: Settings, report: Progress) -> _Layout:
    limit = settings.embedding_map_max_points
    count, newest = (
        await db.execute(_visible(select(func.count(Chunk.id), func.max(Chunk.id)), user, settings))
    ).one()
    # admins all see the same chunks, so they share one entry
    who = "all" if user.role == "admin" else str(user.user_id)
    visible_ids = tuple(
        await db.scalars(_visible(select(Chunk.id), user, settings).order_by(Chunk.id).limit(limit))
    )
    key = (who, settings.embed_model, limit, count, newest, visible_ids)

    if _lock.locked():
        report("waiting", 0.0)
    async with _lock:
        if key in _cache:
            return _cache[key]

        report("loading", LOADING)
        rows = (
            await db.execute(
                _visible(
                    select(
                        Chunk.id,
                        Chunk.embedding,
                        Document.id,
                        Employee.full_name,
                        func.left(Chunk.content, PREVIEW_CHARS),
                    ).select_from(Chunk),
                    user,
                    settings,
                )
                .join(Employee, Employee.id == Document.employee_id)
                .order_by(Chunk.id)
                .limit(limit)
            )
        ).all()
        started = time.perf_counter()
        vectors = np.array([row[1] for row in rows], dtype=np.float32)
        coords = await asyncio.to_thread(project, vectors, report)
        # counts and timing only, chunk text never goes in the log
        LOG.info("projected %d chunks in %.1fs", len(rows), time.perf_counter() - started)

        layout = _Layout(
            placed=[
                _Placed(
                    id=row[0],
                    document_id=row[2],
                    employee=row[3],
                    preview=row[4],
                    xyz=(float(xyz[0]), float(xyz[1]), float(xyz[2])),
                )
                for row, xyz in zip(rows, coords, strict=True)
            ],
            truncated=count > limit,
        )
        while len(_cache) >= CACHE_SIZE:
            _cache.pop(next(iter(_cache)))
        _cache[key] = layout
        return layout


# document id -> names of the personas that answer from it. read fresh every time: it's one
# small query, and a persona gaining a source doesn't change the layout
async def _personas_by_document(
    db: AsyncSession, document_ids: set[int], user: User
) -> dict[int, list[str]]:
    if not document_ids:
        return {}
    rows = await db.execute(
        select(PersonaSource.document_id, Persona.name)
        .join(Persona, Persona.id == PersonaSource.persona_id)
        .where(PersonaSource.document_id.in_(document_ids), persona_visible_to(user))
        .order_by(Persona.name)
    )
    names: dict[int, list[str]] = {}
    for document_id, name in rows:
        names.setdefault(document_id, []).append(name)
    return names


def _point(placed: _Placed, category: str) -> Point:
    x, y, z = placed.xyz
    return Point(placed.id, x, y, z, category, placed.preview)


async def embedding_map(
    db: AsyncSession,
    user: User,
    settings: Settings,
    group_by: GroupBy = "employee",
    report: Progress = _ignore,
) -> Projection:
    """The 3D points of every chunk the user may read, coloured by employee or by persona.

    By persona, a chunk shows once for each persona built from its document, and chunks that
    no persona uses are left out. Both views use the same layout, so switching keeps every
    chunk where it was.
    """
    layout = await _layout(db, user, settings, report)
    if group_by == "employee":
        points = [_point(placed, placed.employee) for placed in layout.placed]
    else:
        report("grouping", GROUPING)
        personas = await _personas_by_document(db, {p.document_id for p in layout.placed}, user)
        points = [
            _point(placed, name)
            for placed in layout.placed
            for name in personas.get(placed.document_id, [])
        ]
    report("done", 1.0)
    return Projection(points=points, truncated=layout.truncated, group_by=group_by)
