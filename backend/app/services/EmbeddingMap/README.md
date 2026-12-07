# Embedding map

An interactive 3D scatter of every searchable chunk embedding, coloured by employee
or by persona (a dropdown on the page; nothing is computed until the user presses Generate).
It shows how the captured knowledge clusters: whose documents cover the same ground, which
topics sit apart, and odd chunks (empty headers, boilerplate) that land far from everything
else.

It is our own build on open-source parts: [UMAP](https://github.com/lmcinnes/umap) (`umap-learn`,
BSD-3) for the projection and [Plotly.js](https://github.com/plotly/plotly.js) (MIT) for the
chart. The look is inspired by the memory cluster map in PewDiePie's Odysseus workspace, but no
code is taken from it (Odysseus is AGPL-3.0 and built on ChromaDB).

## Folder layout

```text
EmbeddingMap/
├── __init__.py
├── projection.py   # load visible chunks, PCA -> UMAP to 3D, in-memory cache, progress
└── README.md
```

The route is `app/api/routes/embeddings.py`. The map is the last section of Analytics
(`#/analytics`), implemented in `frontend/src/components/analytics/EmbeddingMap.tsx`. Only
admins see or generate it; both API endpoints return 403 for other signed-in users.
Old `#/embeddings` links open Analytics, where the map remains hidden for nonadmins.

## API

`GET /api/embeddings/3d?group_by=employee|persona` (admin bearer token, default
`employee`)

```json
{
  "points": [
    { "id": 812, "x": 4.1, "y": -0.7, "z": 2.3, "category": "Bob Reynolds",
      "text_preview": "first 200 characters of the chunk" }
  ],
  "truncated": false,
  "group_by": "employee"
}
```

- `group_by=employee`: `category` is `employees.full_name` of the document's owner. Every chunk
  appears once.
- `group_by=persona`: `category` is `personas.name` for each persona whose `persona_sources`
  include the chunk's document and are visible to the user. A chunk used by two visible personas
  appears twice (same `id`, same coordinates); chunks no visible persona uses are left out.
- Both views use the same layout, so a chunk sits in the same place whichever is picked.

`GET /api/embeddings/3d/stream?group_by=…` returns the same map as server-sent events, which
is what the page uses so it can show a progress bar:

```text
data: {"type": "progress", "stage": "layout", "progress": 0.62}
data: {"type": "result", "map": { ...same body as /3d... }}
```

or a final `{"type": "error", "message": "Could not compute the embedding map."}`. Stages, in
order: `starting`, `waiting` (another request holds the lock), `loading`, `reducing` (PCA),
`neighbours` (neighbour graph, and the numba compile on a first run; no progress inside it),
`layout` (UMAP epochs, real progress from umap's tqdm bar), `grouping` (persona only), `done`.
A cache hit jumps straight to `done`. The stream sends the latest value every 0.25 s.
- The raw 1536-number vectors never leave the backend.
- `truncated` is true when more chunks exist than `EMBEDDING_MAP_MAX_POINTS` (default 10000).
  Only the first chunks by id are projected.
- Both endpoints require a login (**401** otherwise). Chunks are filtered through
  `document_access.visible_to`: public documents, the user's own documents, uploads, and grants.
  Admins see all documents. Persona grouping also applies `persona_visible_to`, so private
  or unpublished personas only appear for users who can access them.

## Which chunks

The same ones chat search can find (`retrieval.searchable_chunks`): documents that are
`indexed`, `searchable`, embedded with the configured `EMBED_MODEL`, and visible to the user.
Chunks from an older embedding model are left out, because their vectors live in a different
space.

## How the points are computed

On request, not stored. There are no x/y/z columns and no migration, and ingestion doesn't know
the map exists.

1. Load `id, embedding, persona, left(content, 200)` for the visible chunks.
2. L2-normalise, then PCA down to 50 dimensions. UMAP on 50 dimensions is much faster than on
   1536, and the clusters survive.
3. `umap.UMAP(n_components=3, metric="cosine", n_neighbors=min(15, n-1), min_dist=0.1,
   random_state=42, compatibility_layout=True)`.
   - The fixed seed keeps the layout the same on every refresh.
   - `compatibility_layout` pins UMAP's current algorithm, since its next default would change
     every map.
4. With fewer than 4 chunks UMAP can't run, so the points are spread along a line.

The UMAP work runs in a thread (`asyncio.to_thread`), so the API keeps answering other requests.

### Cache

The layout is kept in memory, keyed on
`(viewer, embed model, max points, chunk count, newest chunk id, visible chunk ids)`.
The grouping isn't part of the key: switching between employee and persona reuses the layout,
and the persona names are read fresh with one small query, so a persona gaining a source
never forces a recompute.

- All admins share one entry; other users have separate entries.
- Before loading any vectors, lightweight queries check `count(*), max(id)` and the selected
  visible chunk IDs. Uploads, deletes, reprocessing, and changes to document access invalidate
  the layout. Checking IDs prevents stale access when the count and newest ID stay the same.
- Only the last 2 entries are kept, and a lock stops two requests from computing at once.
- The cache is per process. With several uvicorn workers each one computes its own (identical)
  layout.

## Timing

- **First request after a backend start: about 30 s.** umap-learn compiles itself with numba on
  first use. The progress bar sits on "Finding neighbours…" during that time.
- After that, a few hundred chunks take under a second, and 10k chunks take a few seconds. A
  cache hit costs lightweight SQL queries without loading vectors.

## Why on the fly, not stored x/y/z columns

| | On the fly (what we do) | Stored columns |
|---|---|---|
| Schema | unchanged | migration on `chunks` |
| Ingestion | untouched | must re-run UMAP after each upload (debounce, locks, backfill) |
| Freshness | always matches what's indexed | new chunks have no coordinates until the next run |
| First view | slow (numba compile) | instant |
| Scale | fine up to ~10k chunks | any size |

Both approaches shift the layout when chunks are added, because UMAP is refit on the whole set.
The fixed seed only keeps it stable while the chunks don't change.

**When to switch:** once there are well over 10k chunks, or the first-load delay matters. Add
nullable `x, y, z real` to `chunks`, compute them after ingestion with the same `project()`, and
have the route read the columns. The API response stays the same, so the frontend needn't
change.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `EMBEDDING_MAP_MAX_POINTS` | 10000 | most chunks projected (1–50000) |

## Tests

`tests/test_embeddings_map.py` covers:

- 401 without a login; 403 for regular users and executives, including the stream
- document and persona access, separate user caches, and access-change invalidation
- the employee and persona categories and the response shape, with no vector in it
- the persona view: chunks per persona, unused chunks left out, the same coordinates
- the stream: progress that only goes up, then the map, or an error
- empty and tiny maps
- leaving out other embedding models
- the cap
- cache reuse and invalidation

The vectors come from `DeterministicFakeEmbedding`, so nothing calls Azure.
