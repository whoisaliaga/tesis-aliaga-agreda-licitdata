# Environment setup

This page prepares a workstation for LicitData development. There are two ways to work:
run the whole system in Docker (the default, closest to a server), or run the backend and
frontend directly on the host against the databases started by Docker (fastest feedback
while editing code). Both share the same `.env` file and the same ports.

## Requirements

| Tool | Version | Used for |
| --- | --- | --- |
| Docker Engine with Docker Compose v2 | Recent stable | The development stack, integration tests, end-to-end tests |
| Python | 3.12 or newer (`requires-python = ">=3.12"` in `backend/pyproject.toml`) | Backend outside Docker, tests, scripts |
| `uv` | Recent stable | Python dependency management (`backend/uv.lock`) |
| Node.js and npm | 22 (the frontend image builds on `node:22-alpine`) | Frontend outside Docker, unit and end-to-end tests |
| GNU Make | Any | Task entry point (`Makefile`) |

Optional system packages for running OCR outside Docker: Tesseract and Poppler, used by
`pytesseract` and `pdf2image`. The backend image installs them, so they are only needed
when document extraction is exercised directly on the host.

## One-time setup

```bash
cp env.example .env
make setup
```

`make setup` runs `uv sync --extra dev` in `backend/`, `npm ci` in `frontend/`, and
`git config core.hooksPath .githooks`, which activates the repository Git hooks (see
[Development workflow](workflow.md)). Git does not activate hooks automatically after a
clone, so this step matters.

`env.example` contains development values only. It is safe for a workstation and must
never be used on a server; the server template is `env.production.example`, described in
[Operations](../10-operations/index.md).

## Docker development stack

```bash
make up
```

`make up` runs `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build`.
The development overlay `docker-compose.dev.yml` lowers memory and connection limits to the
scale of one developer and places the heavy services behind Compose profiles, so a laptop
runs only what local work needs.

| Command | Services started |
| --- | --- |
| `make up` | Core: `db`, `minio`, `redis`, `api`, `web`, `worker`, plus the one-shot `db-init`, `minio-init` and `migrate` |
| `make up-obs` | Core plus the `observability` profile: `prometheus`, `grafana`, `loki`, `alloy`, `socket-proxy`, `postgres-exporter`, `node-exporter`, `blackbox-exporter` |
| `make up-ia` | Core plus the `ia` profile: `analisis-worker` |
| `make up-all` | Every service |
| `make down` | Stops the stack and keeps the volumes |
| `make logs` | Follows the logs of `api` and `web` |

The one-shot services run in order before the application starts: `db-init` creates the
least-privilege database roles, `minio-init` creates the bucket and the application service
account, and `migrate` applies the Alembic migrations. The `api`, `worker` and
`analisis-worker` services wait for `migrate` to finish successfully, so a schema change is
never applied concurrently by several containers.

```mermaid
flowchart LR
    db[(db)] --> dbinit[db-init]
    minio[(minio)] --> minioinit[minio-init]
    dbinit --> migrate
    migrate --> api
    migrate --> worker
    migrate --> aw[analisis-worker]
    minioinit --> api
    api --> web
```

Analyses are queued by the API and executed by `analisis-worker`. With `make up` alone, an
analysis request is accepted and waits in the queue; start `make up-ia` (or `make up-all`)
to process it.

The daily synchronisation worker can be disabled during local work with
`SYNC_ENABLED=false` in `.env`.

### Local endpoints

Every published port except the web interface listens on `127.0.0.1` only
(`docker-compose.yml`).

| Service | Address |
| --- | --- |
| Web interface | <http://localhost:8183> |
| API | <http://localhost:5099> |
| Swagger UI (local environments only) | <http://localhost:5099/docs> |
| PostgreSQL | `localhost:5435` |
| MinIO API | <http://localhost:9200> |
| MinIO console | <http://localhost:9201> |
| Grafana (with `make up-obs`) | <http://localhost:3000> |
| Prometheus (with `make up-obs`) | <http://localhost:9090> |

If port 9090 is already used by another local stack, set `PROMETHEUS_PUERTO=9091` (or any
free port) in `.env`. Only the host port changes; inside the Compose network Grafana keeps
reaching Prometheus at `prometheus:9090`.

### First administrator

The application has no default account. Create the first superadmin with the command line
interface in `backend/src/licitdata/cli.py`:

```bash
docker compose exec api python -m licitdata.cli crear-admin \
  --email admin@example.com --nombre "Admin" --password "A-Long-Password-2026"
```

If `--password` is omitted, the command reads `LICITDATA_ADMIN_PASSWORD` from the
environment or, on an interactive terminal, prompts for it. The password is validated
against the same policy as the web interface. `make crear-admin EMAIL=... NOMBRE=...` runs
the same command outside Docker.

Then sign in at <http://localhost:8183>. Analyses need an AI provider key: either set one of
`MINIMAX_API_KEY`, `LLMAPI_API_KEY`, `OPENROUTER_API_KEY` or `SUBQ_API_KEY` in `.env`, or enter
it as a superadmin in the AI configuration page. Without a key, an analysis collects its
inputs and finishes in the `sin_ia` state.

## Running the backend on the host

The database, object storage and Redis keep running in Docker; the API runs on the host with
auto-reload.

```bash
make up                      # db, minio and redis must be running
cd backend
uv sync --extra dev
DATABASE_URL=postgresql://postgres:postgres@localhost:5435/licitdata uv run alembic upgrade head
DATABASE_URL=postgresql://postgres:postgres@localhost:5435/licitdata \
  uv run uvicorn licitdata.main:app --reload --port 5099
```

`make migrate` and `make api` are shortcuts for the last two commands and read
`DATABASE_URL` from the environment. Stop the `api` container first (`docker compose stop api`)
or the host process cannot bind port 5099.

The application validates its configuration at start-up (`backend/src/licitdata/shared/config.py`).
`JWT_SECRET` must be defined. When `ENVIRONMENT` is not one of the known local environments,
or when `EXIGIR_SECRETOS=true`, the validation becomes strict: the application refuses to
start while `JWT_SECRET` or `SECRETS_KEY` is missing, keeps its development default or is
shorter than 32 characters, or while recovery links are exposed in the logs. A misspelt
environment name does not disable the check; it is deliberately restrictive.

## Running the frontend on the host

```bash
cd frontend
npm install
npm run dev                  # same as `make web`
```

The Vite development server listens on port 5173 and proxies `/api` and `/health` to
`http://localhost:5099` (`frontend/vite.config.ts`). Set `VITE_API_PROXY_TARGET` to point the
proxy at another API.

## QA data

```bash
make qa-seed
```

`backend/scripts/qa_seed.py` writes a deterministic data set used by the end-to-end suite
and for manual exploration. It does not call SECOP or any AI provider: it inserts
opportunities, documents, bidders and already processed analyses. Every record uses the
`QA-` prefix (for example `QA-OPEN-001`, `QA-FOLLOW-002`, `QA-CLOSED-003`) so it can be
removed safely with `--clean`.

| Account | Role |
| --- | --- |
| `qa-admin@licitdata.test` | `superadmin` |
| `qa-analista@licitdata.test` | `analista` |

The QA password is a constant in `backend/scripts/qa_seed.py` and in
`frontend/e2e/fixtures.ts`. It exists for local and end-to-end use only and must never be
used on a server.

## Troubleshooting

| Symptom | Likely cause and action |
| --- | --- |
| `api` exits at start-up | `JWT_SECRET` is missing or shorter than 32 characters, or a production environment still has development secrets. Read `docker compose logs api` |
| Database connection error | Check that `db` is healthy (`docker compose ps`) and that `DATABASE_URL` points to `localhost:5435` when running on the host |
| `api`, `worker` or `analisis-worker` never start | `migrate` failed. Read `docker compose logs migrate` |
| Object storage errors | Check that `minio` is healthy and that `minio-init` completed |
| An analysis stays queued | `analisis-worker` is not running; start it with `make up-ia` |
| A port is already in use | Stop the conflicting process, or change the host port in `.env` (Prometheus) or in `docker-compose.yml` |
| The frontend cannot reach the API | The API is not on port 5099, or `VITE_API_PROXY_TARGET` points elsewhere |
| Login fails repeatedly after running the smoke test | `scripts/smoke_stack.sh` deliberately triggers the per-IP login limit, which lasts five minutes |
