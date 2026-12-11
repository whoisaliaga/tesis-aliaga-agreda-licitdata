# Containers and Deployment Units

This page describes the runtime building blocks of LicitData (level 2 of the C4 model):
the processes that run, the data stores they use, how they are wired together in Docker
Compose, and in which order they start. Installation and day-to-day operation are covered
in [Operations](../10-operations/index.md).

## Runtime containers

All services are declared in `docker-compose.yml` (Compose project `name: licitdata`).
The development overlay `docker-compose.dev.yml` and the production overlay
`docker-compose.prod.yml` adjust ports, resources and profiles on top of it.

| Service | Image or build | Responsibility | Published port (base file) | Memory limit (base file) |
|---|---|---|---|---|
| `web` | `./frontend` (Node build stage, Nginx runtime) | Serves the built SPA, proxies `/api` and `/health` to the API, terminates TLS in production | `8183:80` | 128 MiB |
| `api` | `./backend` | FastAPI application: authentication, authorization, all HTTP endpoints, enqueues analyses and synchronizations, exposes state gauges | `127.0.0.1:5099:8000` | 768 MiB |
| `worker` | `./backend` | Ingestion worker: daily synchronization, queued synchronizations, bidders refresh, close-date alerts, document indexing of open processes, identity retention, opportunity vigilance and Telegram dispatch | none | 768 MiB |
| `analisis-worker` | `./backend` | Analysis worker: claims queued analyses, collects documents and bidders, extracts text (including OCR) and calls the AI provider | none | 1536 MiB |
| `migrate` | `./backend` | One-shot `alembic upgrade head` before the application starts | none | 512 MiB |
| `db` | `postgres:16-alpine` | PostgreSQL with `pg_stat_statements` and a 500 ms slow-query log | `127.0.0.1:5435:5432` | 2 GiB |
| `db-init` | `postgres:16-alpine` | Idempotent creation of the least-privilege roles (`scripts/init_db_role.sql`) | none | 256 MiB |
| `minio` | MinIO server | S3-compatible object storage for documents and avatars | `127.0.0.1:9200:9000`, `127.0.0.1:9201:9001` | 512 MiB |
| `minio-init` | MinIO client | Creates the bucket and configures versioning and lifecycle | none | 256 MiB |
| `redis` | `redis:7.4-alpine` | In-memory store (no persistence, 64 MB, `allkeys-lru`) for rate limits, the analysis quota and the catalogue cache | none | 96 MiB |
| `prometheus` | `prom/prometheus` | Scrapes metrics and evaluates recording rules (`observability/prometheus/`) | `127.0.0.1:9090` | 512 MiB |
| `grafana` | `grafana/grafana` | Provisioned dashboards (`observability/grafana/dashboards/`) | `127.0.0.1:3000` | 512 MiB |
| `loki` | `grafana/loki` | Log storage | none | 512 MiB |
| `alloy` | `grafana/alloy` | Collects container logs through the socket proxy and ships them to Loki | none | 1 GiB |
| `socket-proxy` | `tecnativa/docker-socket-proxy` | Read-only, filtered access to the Docker API for Alloy | none | 64 MiB |
| `postgres-exporter`, `node-exporter`, `blackbox-exporter` | Prometheus exporters | Database, host and HTTP probe metrics | none | 64–128 MiB |

All host ports except `web` are bound to `127.0.0.1` in the base file; the production
overlay removes every published port except the HTTP and HTTPS ports of `web`.

## One image, three application roles

The backend image built from `backend/Dockerfile` (Python 3.12 slim, with Tesseract
including the Spanish language pack and Poppler) is used by four services with different
commands:

| Service | Command | Metrics port (`METRICS_PORT`) |
|---|---|---|
| `api` | `uvicorn licitdata.main:app --host 0.0.0.0 --port 8000 --proxy-headers ...` | 9100 |
| `worker` | `python -m licitdata.workers.sync_diario` | 9101 |
| `analisis-worker` | `python -m licitdata.workers.analisis` | 9102 |
| `migrate` | `alembic upgrade head` | — |

Running the same code in separate processes isolates failure domains and resource
profiles without splitting the codebase: an OCR-heavy analysis cannot exhaust the memory
of the API process, and restarting the API does not interrupt a synchronization or an
analysis. The rationale is recorded in
[ADR-0007](../04-design-decisions/adr-0007-database-backed-work-queues.md).

## Container diagram

```mermaid
flowchart TB
    browser[Browser]

    subgraph front [network: front]
        web[web<br/>Nginx + SPA]
        api[api<br/>FastAPI :8000]
    end

    subgraph back [network: back]
        db[(db<br/>PostgreSQL 16)]
        minio[(minio<br/>S3 storage)]
        redis[(redis)]
        worker[worker<br/>sync_diario]
        aw[analisis-worker]
        migrate[migrate]
        dbinit[db-init]
        minit[minio-init]
    end

    subgraph obs [network: obs]
        prom[prometheus]
        graf[grafana]
        loki[loki]
        alloy[alloy]
        sp[socket-proxy]
        exp[exporters]
    end

    browser -->|HTTP/HTTPS| web
    web -->|/api, /health| api
    api --> db
    api --> minio
    api --> redis
    worker --> db
    worker --> minio
    aw --> db
    aw --> minio
    migrate --> db
    dbinit --> db
    minit --> minio
    prom -->|scrape :9100| api
    prom -->|scrape :9101| worker
    prom -->|scrape :9102| aw
    prom --> exp
    graf --> prom
    graf --> loki
    alloy --> sp
    alloy --> loki
```

## Networks

`docker-compose.yml` defines three bridge networks with fixed subnets:

| Network | Members | Purpose |
|---|---|---|
| `front` | `web`, `api` | The only path from the reverse proxy to the API. `web` has a fixed address so the API can trust its forwarded headers (`--forwarded-allow-ips`). |
| `back` | `api`, workers, `db`, `db-init`, `minio`, `minio-init`, `migrate`, `redis`, `postgres-exporter` | Data plane: database, object storage and cache are reachable only here. |
| `obs` | `api`, workers, Prometheus, Grafana, Loki, Alloy, socket proxy, exporters | Observability plane: metrics endpoints are scraped here and never exposed through `web`. |

The browser reaches only `web`. The metrics ports are not part of the public API and
are not part of the OpenAPI contract.

## Storage

| Volume | Content | Used by |
|---|---|---|
| `pgdata` | PostgreSQL data directory | `db` |
| `minio_data` | Document files (`documentos/<codigo>/...`) and user avatars | `minio` |
| `prometheus_data` | Metric time series | `prometheus` |
| `grafana_data` | Grafana state | `grafana` |
| `loki_data` | Log chunks and index | `loki` |

Redis is configured without persistence (`--save ''`, `--appendonly no`): its content is
derived state that can be lost without data loss.

## Database roles

The schema is owned by the `postgres` user, which `migrate` uses to apply migrations.
`db-init` creates two least-privilege roles with `scripts/init_db_role.sql`:

| Role (default name) | Privileges | Used by |
|---|---|---|
| `licitdata_app` | `LOGIN`, no superuser, no `CREATEDB`/`CREATEROLE`; CRUD on tables of schema `public` and usage of its sequences | `api`, `worker`, `analisis-worker` |
| `licitdata_exporter` | Read-only plus `pg_monitor` | `postgres-exporter` |

A leaked application credential therefore cannot alter roles, extensions or the schema.

## Startup sequence

Compose dependencies (`depends_on` with `service_healthy` and
`service_completed_successfully` conditions) enforce the following order:

```mermaid
sequenceDiagram
    participant DB as db
    participant DI as db-init
    participant M as minio
    participant MI as minio-init
    participant MG as migrate
    participant R as redis
    participant API as api
    participant W as worker / analisis-worker
    participant WEB as web

    DB->>DB: healthcheck passes
    DB->>DI: create least-privilege roles
    M->>M: healthcheck passes
    M->>MI: create bucket, versioning, lifecycle
    DI->>MG: alembic upgrade head
    R->>R: healthcheck passes
    MG->>API: start Uvicorn
    MG->>W: start workers
    API->>WEB: start Nginx
```

1. `db` and `minio` become healthy.
2. `db-init` creates the roles; `minio-init` prepares the bucket.
3. `migrate` applies every pending Alembic revision and exits successfully.
4. `api`, `worker` and `analisis-worker` start once the migrations, storage
   initialization and Redis are ready.
5. `web` starts after `api`.

At startup each backend process validates its configuration
(`validar_configuracion` in `backend/src/licitdata/shared/config.py`) and refuses to
start outside local environments when secrets are missing or still hold development
defaults. The workers additionally recover from a previous crash: the analysis worker
puts analyses left in `recopilando`/`analizando` back into the queue, and the ingestion
worker closes synchronizations left in `en_curso` as `error`.

## Compose profiles in development

The `Makefile` wraps the development overlay:

| Target | Services started |
|---|---|
| `make up` | Core services (database, storage, cache, migrations, API, ingestion worker, web) |
| `make up-ia` | Core plus `analisis-worker` (profile `ia`) |
| `make up-obs` | Core plus the observability stack (profile `observability`) |
| `make up-all` | Core plus both profiles |

In the base and production files every service runs without profiles.

## Health endpoints

| Endpoint | Meaning | Implementation |
|---|---|---|
| `GET /health` | Liveness: the API process answers | `backend/src/licitdata/shared/health.py` |
| `GET /health/ready` | Readiness: the API can execute `SELECT 1` on PostgreSQL (`503` otherwise) | `backend/src/licitdata/shared/health.py` |
