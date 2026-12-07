# Akasha API (backend)

FastAPI backend for Akasha, the Langan capstone project.

## run everything with docker

the easiest way to run the whole app (postgres + pgvector, this backend and the frontend). only needs [Docker Desktop](https://www.docker.com/products/docker-desktop/). do the one-time setup in the [root README](../README.md) first (both `.env` files and a real `JWT_SECRET_KEY`), then from the repo root, not `backend/`:

```bash
docker compose up --build
```

- app: http://localhost:5173
- api docs (scalar): http://localhost:8000/scalar
- health check: http://localhost:8000/api/health/db

the backend runs `alembic upgrade head` on every start, so the tables are always there. it reads `backend/.env` for secrets, compose overrides `DATABASE_URL` and `STORAGE_ROOT` itself. `docker compose down` stops everything and keeps the data, `docker compose down -v` also wipes the database. uploads live in `backend/data/` (mounted into the container), so they survive both.

if port 5432 is already taken on your machine (say, a postgres you installed natively), set `POSTGRES_PORT` in the root `.env` to a free one like 5434.

## run locally (without docker)

needs Python 3.12 and [uv](https://docs.astral.sh/uv/) (on mac `brew install uv`), plus a postgres + pgvector database. the simplest one is the docker one: `docker compose up -d db` from the repo root. if the full docker app is running, stop its backend first (`docker compose stop backend frontend`) or it keeps port 8000. it uses the same database and the same `backend/data/` uploads as the docker backend, so you can switch between the two.

```bash
cd backend
cp .env.example .env    # skip if you already made it in the one-time setup
uv sync
```

before going on, edit `backend/.env`:

- `DATABASE_URL` has to match your database: user, password, port and database name. for the docker one that's `postgresql://app:app_local_only@localhost:<POSTGRES_PORT>/appdb`
- put a real secret in `JWT_SECRET_KEY`, you can make one with:

```bash
uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
```

then:

```bash
uv run alembic upgrade head
uv run fastapi dev app/main.py
```

alembic creates every table the app uses.

- api: http://127.0.0.1:8000
- api docs (scalar): http://127.0.0.1:8000/scalar
- health check: http://127.0.0.1:8000/api/health

## Azure OpenAI

Chat, the interview agent and document embeddings all use Azure OpenAI. Set
`AZURE_OPENAI_BASE_URL` (the v1 endpoint, ending in `/openai/v1/`) and `AZURE_OPENAI_API_KEY`
in `backend/.env`. `CHAT_MODEL` and `EMBED_MODEL` are the deployment names. The embedding
deployment must return 1536 numbers, the size of the chunks table. The key stays on the
backend. With Docker Compose, recreate the backend container after changing its environment.

Chat search only uses documents embedded with `EMBED_MODEL`. After changing it, process the
older documents again:

```bash
uv run python -m app.services.ingestion.reindex
```

It prints how many were indexed or failed. `SIMILARITY_CUTOFF` depends on the embedding model,
so check it again too.

Persona chats let the chat model plan their searches first (`app/services/persona_agent.py`):
up to `AGENT_MAX_SEARCHES` (default 3, at most 5) a question, each shown in the chat as "Searching: …",
before the answer is written as usual. `AGENT_ENABLED=false` (then restart the backend) goes
back to one search of the question.

## auth endpoints

- `POST /api/auth/register` takes email, password (8+ chars) and name. 409 if the email is already taken
- `POST /api/auth/login` takes email and password, gives back an access token (lasts 60 min by default)
- `GET /api/users/me` needs `Authorization: Bearer <token>`, 401 without it

## documents endpoints

all need a login. you only see public documents, documents on your own profile, ones you uploaded, and ones someone granted you (admins see everything)

- `GET /api/documents` lists them, newest first. optional filters `employee_id` and `project_no`
- `POST /api/documents` uploads one or more files (multipart, field name `files`). they go on your own employee profile, which gets made on your first upload. admins can pass `employee_id` to upload for someone else. each file is then processed in the background (read, split into sections, embedded) so the chat can search it
- `GET /api/documents/{id}` one document plus its status (`uploaded`, `processing`, `ready` or `failed`)
- `GET /api/documents/{id}/download` the original file
- `DELETE /api/documents/{id}` admins, the uploader, or the person the file is about. removes the file too
- `PATCH /api/documents/{id}` with `{"confidentiality": "public"}` or `"private"`. admins for any document, executives for the ones they uploaded

uploaded files are saved under `STORAGE_ROOT`, which defaults to `backend/data/` (a relative value always counts from `backend/`, not from where you start the server). in docker the same folder is mounted at `/data`. the database stores each path relative to that folder, so a file uploaded in docker downloads fine from the local backend and the other way round. use synthetic files only.

## roles and the admin page

every account has a role. every role check goes through `app/services/roles.py` (`is_admin(user)`, `can_set_privacy(user, doc)` and so on), never a `user.role == "admin"` of its own, so changing what a role may do is one edit:

- **user** (every new account): chats with the team personas, their own persona and the ones shared with them by name. their uploads stay private unless an admin makes them public
- **executive**: also sees every persona shared with everyone, creates personas, and makes the documents they uploaded public or private
- **admin**: sees and changes everything, on the admin page

make the first admin from the command line, after registering the account in the app. after that, admins change roles on the admin page:

```bash
uv run python -m app.scripts.make_admin someone@langan.com
```

the admin endpoints (`app/api/routes/admin.py`) are a 403 for everyone but admins:

- `GET /api/admin/users?q=` and `PUT /api/admin/users/{id}/role` with `{"role": "executive"}`. the last admin can't step down
- leaving the company: `POST /api/users/me/leave` closes your own account, `PUT /api/admin/users/{id}/account` with `{"active": false}` closes someone else's and `{"active": true}` reopens it. a closed account can't sign in and its old token stops working, but everything it uploaded or made stays under its name (`services/accounts.py`). the last admin who can sign in can't be closed, and `make_admin` reopens a closed account
- `GET /api/admin/users/{id}/access` the documents and personas shared with someone by name
- `GET /api/admin/documents?q=` every document with its owner and how many people it's shared with
- `GET` and `PUT /api/admin/documents/{id}/access` with `{"user_ids": [...]}`, and `DELETE /api/admin/documents/{id}/access/{user_id}`
- `GET /api/admin/personas?q=` every persona with its owner, who it's shared with and whether it's paused. admins change the sharing with the persona's own `PUT /api/personas/{id}/sharing`
- `GET /api/admin/personas/{id}/blockers` the sources of its live (or newest) version that someone who'd see it can't open, and who
- `POST /api/admin/personas/{id}/grant-sources` gives each of those people a grant. send a sharing body (`{"availability": "named", "user_ids": [...]}`) to grant what that sharing would need and share it that way in the same save. a 409 for a persona shared with everyone: its sources have to be made public one by one instead
- `GET /api/admin/log?before=` the access log, newest first

every change of a role, a document's access or privacy, and a persona's sharing is written to the access log (`app/services/access_log.py`). a persona never answers someone who can't open what it was built from, and there are two rules for keeping it that way (`app/services/access_changes.py`):

- **a change to documents or people** (a source made private, a grant taken back, an admin role taken away) is allowed, and every published persona it breaks is paused: chats get "This persona is unavailable right now, we're working on the issue" until everyone who sees it can open its sources again, and then it answers by itself. publishing it again also clears it
- **a change to the persona's own audience** (its sharing or contributors) that would add someone who can't open a source is refused with a 409. for an admin the 409's `detail` is `{"message": ..., "blockers": ...}` with the documents and who's missing them, and the admin page offers "Grant these and share" (the grant-sources call above). everyone else gets just the message

a deleted document doesn't count: nobody can open it, so it never pauses a persona or blocks a change, and deleting the one source someone couldn't open lets a paused persona answer again

grants made before the admin page have no date or granter (`granted_at` and `granted_by` are null), since nobody knows them

## Automatic knowledge coverage

After ingestion settles, the document step shows progress until the complete AI
assessment is ready. There is no intermediate basic check or keyword-based verdict.
The assessment includes readiness, strengths/gaps by area, and next steps.

The worker makes one model call per collection fingerprint, sampling at most 12,000
characters across up to 40 documents with an 1800-token output cap and 25-second AI
deadline. Failures show an unavailable message and allow interview entry without
publishing partial results. No provider retries are made. Unchanged collections
reuse the cached assessment. Source access and job generations are checked before
publication. Enough requires two supported areas and a third at least partial,
with substantive depth; it means ready to begin, not complete persona knowledge.

Docker Compose starts the worker. For local development, run from backend alongside
the API and frontend:

```bash
uv run alembic upgrade head
uv run python -m app.services.coverage_worker
```

ASSESSMENT_MODEL optionally selects a faster deployed Azure model; blank uses
CHAT_MODEL. Former ASSESSMENT_MAX_CHARS, ASSESSMENT_OUTPUT_TOKENS,
ASSESSMENT_TIMEOUT_SECONDS and ASSESSMENT_CONCURRENCY settings are no longer used.
The old document_evidence table is retained for migration compatibility but is no
longer read or written. Logs record suggestion timing and token usage, not content.
The /current endpoint returns cached results and repairs missing jobs using local
scheduling only; /check remains a deprecated scheduling alias.

## testing in scalar (wayy better than swagger UI)

start the server and go to http://127.0.0.1:8000/scalar

1. register with something like
   ```json
   {"email": "ucid@njit.edu", "password": "themostsecretpasswordever", "name": "John Doe"}
   ```
   should get a 201. send it again and you should get a 409
2. log in with the same email and password and copy the access_token
3. try `/api/users/me` with no token first, should be a 401. then add the token under authentication (bearer) and it should give you your user back

you can also watch the status codes come through in the terminal running the server.

## tests and lint

tests make their own database next to yours (`appdb` -> `appdb_test`), so your dev data is safe. they need a local postgres running, the docker one works.

```bash
uv run pytest
uv run ruff check .
uv run ruff format .
```

## AI pipeline evaluation

uploads every synthetic persona in `sample-data/synthetic/` through the api, lets ingestion run, then asks questions from their evaluation guides through the chat and prints the results (about a minute):

```bash
uv run pytest -m eval -s
```

the questions are in `tests/eval_questions.py`. the chat model is fake and the embeddings only match shared words, so it needs no api key and gives the same numbers every run. it checks the pipeline end to end, not answer quality. it fails if a document doesn't get indexed or an answer cites another persona's file.

## conventions

- routes go in `app/api/routes/<feature>.py` and get registered in `app/main.py`
- the `/api` prefix is set once in `main.py`, don't add it on individual routers
- new settings go in `app/core/config.py` plus a line in `.env.example`
- db access goes through sqlalchemy
- to make a route login only, add `current_user: CurrentUser` from `app/api/deps.py`, or `admin: AdminUser` for admins only
- to rebuild personas' RAPTOR trees after the response, add `rebuild_trees: RebuildTrees` from `app/api/deps.py` and call `rebuild_trees([persona ids])` after the commit
- the db doesn't filter by user, so filter by `current_user.user_id` yourself in any query on user data
- schema changes go in a new alembic migration, never edit one that's already merged
