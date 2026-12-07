# Chat storage

Saves every user's chats so they can reopen, continue, rename and delete them, and records
how long they spend chatting. Analytics (`analytics/`) is read from these same tables, so
nothing else records chats.

All of it uses async SQLAlchemy through FastAPI dependencies: `DbSession` for the request,
and `get_sessionmaker` for the save that runs after the reply has streamed. The only psycopg
left in `/api/chat` is the document-text lookup (`load_context`) and retrieval, which were
there before.

## Folder layout

```text
ChatStorage/
├── __init__.py
├── conversations.py   # claim ownership, conversation titles, reading/typing time
├── history.py         # list/load private history, pagination, source visibility, bulk delete
├── status.py          # shared complete/no_answer/error/cancelled values
├── transcript.py      # collect streamed replies and save each turn atomically
├── README.md
└── analytics/
    ├── __init__.py
    ├── metrics.py     # aggregate saved messages for the analytics summary
    ├── topics.py      # classify question topics when saving
    └── README.md
```

`routes/chat.py` claims the conversation through `conversations.py`, then wraps the reply
with `transcript.recorded()`. The transcript saves both messages after the stream ends.
`routes/chats.py` uses `history.py` to load and manage private conversations.
`routes/analytics.py` reads the summary from `analytics/metrics.py`.

`status.py` has no storage dependencies, so analytics can share reply status values without
importing the stream recorder. Stream parsing remains shared in `app/services/sse_reader.py`.
Tables and migrations remain in the backend's central `models/` and `migrations/` directories.

| Integration | Where |
| --- | --- |
| Chat tables | migration `20261103_chat_storage`, models `ChatConversation` / `ChatMessageRow` |
| Frontend API | `src/api/chats.ts`, `src/api/analytics.ts` |
| Frontend stream state | `src/hooks/useChatStream.ts` |
| Backend tests | `tests/test_chats.py`, `tests/test_chat_claim_fallback.py`, `tests/test_analytics.py` |
| Frontend tests | `src/tests/ChatStream.test.tsx`, `src/tests/AppAuth.test.tsx` |

## Database

Two tables in `public`, created by Alembic revision `20261103_chat_storage`
(`backend/migrations/versions/20261103_chat_storage.py`, after `20261030_ingestion`). The
SQLAlchemy models are `ChatConversation` and `ChatMessageRow` in `app/models/models.py`.
Nothing in the retrieval schema changes, so `database/init/001_schema.sql` is untouched.

```text
users (user_id) 1 ──< chat_conversations (id) 1 ──< chat_messages
                      ON DELETE CASCADE              ON DELETE CASCADE
```

### `chat_conversations`: one row per chat

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | `uuid` | no | | PK. The `conversation_id` the frontend sends (or one generated for it) |
| `user_id` | `uuid` | no | | FK `users(user_id) ON DELETE CASCADE`, the owner |
| `title` | `text` | no | | the first question cut to 80 chars, renamable. `CHECK (length(title) BETWEEN 1 AND 200)` |
| `model` | `text` | yes | | model of the latest turn |
| `persona_id` | `bigint` | yes | | the persona the chat is with, fixed for the whole chat. null = all documents. FK `personas(id) ON DELETE SET NULL`. Added by `20261117_personas` |
| `message_count` | `integer` | no | `0` | `+2` per saved turn. `0` hides the chat from the list |
| `usage_ms` | `bigint` | no | `0` | total time spent in this chat, the sum of its messages' `usage_ms` |
| `created_at` | `timestamptz` | no | `now()` | |
| `updated_at` | `timestamptz` | no | `now()` | set when a turn is saved. Sorts the list and starts the next turn's think time |

Indexes:
- `chat_conversations_user_updated_idx (user_id, updated_at DESC, id DESC)`: the chat list
  and its paging.
- `chat_conversations_persona_id_idx (persona_id)`: finding a persona's chats, for example
  when deleting it. Added by `20261117_personas`.

### `chat_messages`: two rows per turn, the question then the reply

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | `bigint` identity | no | | PK. Also the order inside a conversation |
| `conversation_id` | `uuid` | no | | FK `chat_conversations(id) ON DELETE CASCADE` |
| `message_id` | `uuid` | yes | | replies only, `UNIQUE`. The same id sent in the `metadata` event |
| `role` | `text` | no | | `CHECK (role IN ('user','assistant'))` |
| `content` | `text` | no | | full text. A stopped reply keeps what had streamed. Error text is never stored |
| `status` | `text` | no | | `CHECK (status IN ('complete','no_answer','error','cancelled'))`. Questions are always `complete` |
| `model` | `text` | yes | | replies only |
| `document_ids` | `bigint[]` | no | `'{}'` | question: documents attached. Reply: documents the answer used (attached ones it read, plus ones found by search) |
| `sources` | `jsonb` | no | `'[]'` | replies only: the `metadata` event's sources (`rank`, `score`, `document_id`, `document_ids`, `filename`, `section`, `excerpt`). `excerpt` is up to 280 characters of the section's text for the citation preview; it stays after its document is deleted but is never returned then, since history only returns sources whose documents the user can still open |
| `topic` | `text` | yes | | questions only: keyword label from `analytics/topics.py`. `NULL` when nothing matched |
| `duration_ms` | `integer` | yes | | replies only: from the request arriving until the reply finished or was stopped |
| `usage_ms` | `integer` | yes | | replies only: the time this turn counts as usage (see below) |
| `created_at` | `timestamptz` | no | `now()` | when the turn was saved (the end of the reply) |

Indexes:
- `chat_messages_conversation_idx (conversation_id, id)`: loading one chat in order.
- `chat_messages_created_at_idx (created_at)`: analytics date ranges.

There are no foreign keys to `documents` or `employees`. Deleting a file never deletes or
blocks chat history, and the read API re-checks access instead.

**Deletes:** deleting a user deletes their conversations, and deleting a conversation deletes
its messages. Tests need no extra cleanup, because `conftest.py` truncates `users ... CASCADE`.

## Usage time

For each turn, `usage_ms = think time + duration_ms`:

- `duration_ms`: from the request arriving until the reply finished (or the user stopped it).
- think time: the gap since the previous reply ended, which is reading it and typing the next
  question. A gap longer than `CHAT_IDLE_MINUTES` (default 5) is a break and counts as 0.
  The first question in a chat counts as 0, because we can't see when they started typing.

`chat_conversations.usage_ms` is the running total for the chat. The analytics summary
adds up `chat_messages.usage_ms` inside the chosen date range. That is the "Time in chat" tile.

## Rules

- **Owner only.** Not even admins can read someone else's chats. Anything that isn't yours
  returns 404, so ids can't be probed. Using another user's `conversation_id` in `/api/chat`
  returns 404 before the model is called.
- **A chat keeps its persona.** Every turn of a saved chat searches the persona it started
  with, even if the client leaves `persona_id` out. Naming a different persona is a 409 (also
  when two first turns of a new chat race with different personas). The persona's access is
  checked again on every turn, so once you lose access (your grant is removed, or it's
  unpublished and you're not its owner, a contributor or an admin) the next turn is a 404.
  Only published personas answer: its owner, contributors and admins get a 409 for a draft.
  A persona people have chatted with can't be deleted, only unpublished. With history off
  (`CHAT_HISTORY_ENABLED=false`) nothing new is saved: a chat saved earlier still keeps its
  persona, and any other turn uses the `persona_id` it sends.
- **Attached documents add to a persona's search.** A chat with a persona (or an
  `employee_id`) still searches it, and the attached documents go in front of what it finds.
  If that search finds nothing relevant, or fails, the answer comes from the attached
  documents alone. A plain chat answers from its attachments only and doesn't search. If none of the attachments are
  processed yet, the chat says so instead of answering. Every attachment and found section gets
  a share of `MAX_CONTEXT_CHARS`, and the reply only cites what the model was sent.
- **Sources are checked again on read.** Documents you can no longer read drop out of
  `sources` / `document_ids`. The reply text stays.
- **Saving never breaks a chat.** Errors are logged without their text (it can contain the
  question), and the turn's two rows are written in one transaction or not at all. A failed
  claim write is rolled back; the route verifies ownership with a separate session and
  answers without saving. If ownership cannot be verified, the request returns 503.
- **No `conversation_id` from the client** means the question is still saved, as its own chat.
- **`CHAT_HISTORY_ENABLED=false`** stops saving. It also stops new analytics, since analytics
  reads these tables.
- **Deleting a chat removes it from analytics too.**

## API

| Request | What it does |
| --- | --- |
| `GET /api/chats?limit=30&before=…` | your chats, most recently used first. Pass `next_cursor` as `before`. Narrow with `project_id`, `q` (title or message text), or `persona` (a persona id, or `none` for chats with all documents) |
| `GET /api/chats/personas` | who your chats are with: `[{persona_id, name, kind, chats}]`, most recently used first. `kind` is `individual` or `team` (the sidebar's one-person or three-people icon). `name` and `kind` are null for a persona you can't see any more |
| `GET /api/chats/{id}` | one chat and its messages |
| `PATCH /api/chats/{id}` `{"title": …}` | rename |
| `DELETE /api/chats/{id}` | delete one |
| `DELETE /api/chats` | delete all of yours |

## Local frontend testing

Set `VITE_ENABLE_CHAT_TESTING=true` in the ignored `frontend/.env` to enable the connected
chat UI. `src/workspace/ChatSession.tsx` shares the stream state between the page and sidebar.
Send/Stop, reopening saved chats, New chat, and refreshing recent conversations are wired.
The OpenAI API key stays in the ignored `backend/.env`.

History loading is guarded against stale responses, and sending is blocked while loading.
Saved failure/cancellation statuses remain available for display; empty assistant messages
are excluded from outgoing requests.

The sidebar supports pagination, chat deletion, and private project folders. Each chat shows the persona it's with under its title, and Recents can be narrowed to one persona. Chats stay in Recents when filed. Project deletion unfiles its chats. Chat renaming remains API-only.

## Upgrading a database from earlier versions of this branch

Earlier versions had a `20261102_analytics` revision with separate analytics tables, and an
older `chat_*` layout. If you applied either, reset to the ingestion schema once. This deletes
saved chats, which on this branch were only ever test data:

```bash
psql "$DATABASE_URL" -c "DROP TABLE IF EXISTS chat_messages, chat_conversations"
uv run alembic stamp --purge 20261030_ingestion   # --purge: the old revision id no longer exists
uv run alembic upgrade head                       # also drops any old analytics_chat_* tables
```
