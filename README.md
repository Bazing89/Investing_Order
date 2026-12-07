# Akasha

Every command below starts from the `LanganCapstone` repository root.

## One-time setup

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and keep it
running. Then create the two settings files from their templates:

```bash
cp .env.example .env
cp backend/.env.example backend/.env
```

(On Windows PowerShell use `copy` instead of `cp`.)

Open `backend/.env` and replace `JWT_SECRET_KEY=change-me` with a real secret. This
prints one (use `python` instead of `python3` on Windows):

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

Add `AZURE_OPENAI_BASE_URL` and `AZURE_OPENAI_API_KEY` there too if you want the chat to answer.
Never commit either `.env` file.

If port 5432 is already in use on your machine (for example by a Postgres you
installed outside Docker), set `POSTGRES_PORT` in the root `.env` to a free port such
as 5434.

## Run the app

Akasha keeps the existing Docker Compose project name so rebuilding reuses the
same PostgreSQL volume and uploaded files. If you previously set a custom
Compose project name, continue using that name.

```bash
docker compose up --build
```

This starts PostgreSQL with pgvector, the backend (which creates every table with
Alembic on start), the assessment worker and the frontend. The first run downloads images and packages, so
it needs internet and takes a few minutes. This terminal now shows the logs; open a
second terminal and wait until `docker compose ps` shows the backend as `healthy`:

- App: **http://localhost:5173**
- Backend API documentation: **http://localhost:8000/scalar**

To stop: press `Ctrl+C`, or run `docker compose down` (keeps the data).
`docker compose down -v` also deletes the database. Uploaded files are kept in
`backend/data/` either way.

Code changes only show up after another `docker compose up --build`.

## Run without Docker (for development)

The containers don't reload when you edit code, so while coding run only the
database in Docker and the backend and frontend directly. Both ways use the same
database and the same `backend/data/` folder, so you can switch between them.

### 1. Install prerequisites

- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- Node.js 22.13+ and npm (24 recommended, same as CI)
- Docker Desktop, plus the one-time setup above

### 2. Install dependencies

```bash
cd backend
uv sync --group dev
```

```bash
cd frontend
npm ci
```

### 3. Start the database

If the full app is already running in Docker, stop its backend and frontend first,
or they keep ports 8000 and 5173:

```bash
docker compose stop backend frontend coverage-worker
```

Then:

```bash
docker compose up -d db
```

### 4. Start the backend

Open `backend/.env` and make `DATABASE_URL` match the root `.env`: same user,
password, port (`POSTGRES_PORT`) and database name. Then:

```bash
cd backend
uv run alembic upgrade head
uv run fastapi dev app/main.py
```

### 5. Start the assessment worker

In another terminal, using the same backend settings:

```bash
cd backend
uv run python -m app.services.coverage_worker
```

Keep this running for automatic document readiness assessments.

### 6. Start the frontend

In another terminal:

```bash
cd frontend
npm run dev
```

Open **http://localhost:5173**.

## If something fails

| You see | What to do |
| --- | --- |
| `env file ... backend/.env not found` | Do the one-time setup above. |
| `Cannot connect to the Docker daemon` | Start Docker Desktop and wait until it says it's running. |
| `ports are not available ... address already in use` | Something else uses that port. For 5432, set `POSTGRES_PORT` in the root `.env`. For 8000 or 5173, stop the other program (often a `fastapi dev` or `npm run dev` left running). `lsof -nP -iTCP:8000 -sTCP:LISTEN` shows who has it (macOS/Linux). |
| `dependency failed to start: container ... is unhealthy` | Read the reason with `docker compose logs backend`. |
| `password authentication failed for user "app"` | `POSTGRES_PASSWORD` changed after the database was first created. Postgres only reads it once: `docker compose down -v` starts over with an empty database. |
| The page loads but login says it can't reach the server | Check `docker compose ps`: the backend must be `healthy`. |

## More

See [backend/README.md](backend/README.md) for API setup, endpoints, tests and the AI
pipeline evaluation. [retrieval/README.md](retrieval/README.md) is the archived S2
retrieval experiments; the app doesn't use them.
