# Repository layout

LicitData is a single repository that contains the backend, the frontend, the
infrastructure definitions, the observability configuration, the operational scripts and
the documentation. Keeping everything together means that one commit can change an
endpoint, its generated frontend types, its tests and its documentation at the same time,
and that the whole system can be verified from one checkout.

## Top level

```text
backend/                     FastAPI application, Alembic migrations, tests, QA seed
frontend/                    React application, unit tests, Playwright end-to-end suite
observability/               Prometheus, Grafana, Loki, Alloy and Blackbox configuration
scripts/                     Backup, restore, smoke, budgets, environment and docs checks
docs/                        Project documentation (this site)
docker-compose.yml           Base stack definition shared by every environment
docker-compose.dev.yml       Development overlay: core services only, profiles for the rest
docker-compose.prod.yml      Server overlay (staging and production)
docker-compose.rehearsal.yml Overlay used by the TLS and external-backup rehearsal scripts
docker-compose.test.yml      Disposable Redis for the integration suite
env.example                  Template of the local `.env`
env.production.example       Template of the server `.env`
Makefile                     Entry point for every development and verification task
mkdocs.yml                   Documentation site configuration
.githooks/                   commit-msg, pre-commit and pre-push hooks
```

## Backend

The backend is a Python 3.12 package named `licitdata`, installed from
`backend/src/licitdata` as the distribution `licitdata-backend` (see
`backend/pyproject.toml`). It is a modular monolith: one deployable process with internal
module boundaries.

```text
backend/
  pyproject.toml           Dependencies, pytest, ruff and mypy configuration
  uv.lock                  Locked dependency set used by `uv sync`
  requirements-tools.txt   Hash-pinned build tooling used by the Docker image
  alembic.ini, migrations/ Alembic environment and versioned schema migrations
  openapi.json             Generated OpenAPI document (`make contract`)
  scripts/qa_seed.py       Deterministic QA data for the end-to-end suite
  src/licitdata/
    main.py                Application factory (`create_app`) and the ASGI `app`
    cli.py                 Administrative command line (`python -m licitdata.cli`)
    workers/               Long-running processes: daily synchronisation and analysis queue
    shared/                Cross-cutting infrastructure (config, db, errors, security, ...)
    modules/               Business modules, one directory per bounded area
  tests/                   pytest suite and in-memory fakes
```

### Business modules

| Module | Responsibility |
| --- | --- |
| `catalogos` | Master catalogues: procurement states, types, currencies, business areas, departments |
| `identidad` | Users, roles, sessions, refresh-token rotation, TOTP second factor, password policy |
| `licitaciones` | Read model of procurement opportunities, search and filters, follow, CSV export |
| `ingesta` | Synchronisation from the official SECOP II open-data datasets, retention, participation marking |
| `documentos` | Document indexing, safe download, manual upload, text extraction (PDF, OCR, ZIP) |
| `ofertas` | Bidders per procurement process |
| `notificaciones` | Close-date alerts and user alert preferences |
| `analisis` | Shared per-process analysis: input collection, AI report, questions and human review |
| `ia` | AI provider client, prompts and response validation |
| `configuracion_ia` | AI provider selection and encrypted API keys |
| `vigilancia` | Opportunity vigilance: rule scoring, AI for the grey band, Telegram alerts |
| `auditoria` | Activity log of business actions per user |

The module descriptions are expanded in [Implementation](../05-implementation/index.md).

### The four layers

Every module that exposes HTTP endpoints has the same four sub-packages. The `ia` module is
an internal service and has no `api` layer.

```mermaid
flowchart LR
    api["api<br/>routers, request and response schemas"] --> application
    application["application<br/>use cases, services, ports"] --> domain
    infrastructure["infrastructure<br/>PostgreSQL repositories, HTTP clients, storage"] --> application
    infrastructure --> domain
    domain["domain<br/>entities, value objects, pure rules"]
```

| Layer | Contains | Depends on |
| --- | --- | --- |
| `domain` | Dataclasses, enumerations and pure functions (for example the vigilance scoring in `modules/vigilancia/domain/scoring.py`) | Nothing outside the standard library |
| `application` | Use cases and services that orchestrate the domain through ports (protocols) | `domain` |
| `infrastructure` | Implementations of the ports: SQL repositories on psycopg 3, SODA and document clients, MinIO storage, AI HTTP clients | `domain`, `application`, `shared` |
| `api` | FastAPI routers, Pydantic schemas and dependency providers that assemble the use case | `application`, `shared` |

The dependency direction is what makes the backend testable without a database: a router
obtains its use case through a FastAPI dependency (for example `get_use_case` in
`modules/catalogos/api/router.py`), and a test replaces that dependency with an
application service built on an in-memory fake from `backend/tests/fakes/`.

### Shared infrastructure

`backend/src/licitdata/shared/` holds only cross-cutting concerns: configuration
(`config.py`, pydantic-settings), the connection pool and helpers (`db.py`), the uniform
error envelope (`errors.py`), base schemas with camelCase aliases (`schemas.py`), JWT and
password security (`security.py`), TOTP (`totp.py`), encryption of stored secrets
(`secrets.py`), object storage (`storage.py`), rate limiting and quotas (`ratelimit.py`,
`redis.py`), caching (`cache.py`), safe CSV generation (`csv_seguro.py`), health checks
(`health.py`), JSON logging (`logging.py`) and Prometheus metrics (`metrics.py`).

## Frontend

The frontend is a React 19 and TypeScript application built with Vite, using Ant Design for
components, TanStack Query for server state and React Router for navigation (see
`frontend/package.json`).

```text
frontend/
  src/
    main.tsx              Entry point
    app/                  Router, application layout, themed root
    features/             One folder per product feature
      admin/ analisis/ auth/ catalogos/ inicio/ licitaciones/
      notificaciones/ perfil/ usuarios/
    shared/
      api/                HTTP client and the generated `schema.d.ts`
      auth/               Route guards (`ProtectedRoute`, `RoleRoute`)
      hooks/ theme/ ui/   Reusable hooks, theme provider, presentational components
  e2e/                    Playwright specs, fixtures, global setup, visual baselines
  vite.config.ts          Build, vendor chunking and the development proxy
  vitest.config.ts        Unit test runner and coverage thresholds
  playwright.config.ts    End-to-end projects and options
  eslint.config.js        Lint rules
```

Feature folders keep a page, its API calls and its unit tests together, for example
`features/licitaciones/api.ts` next to `features/licitaciones/api.test.ts`.

## Scripts

The `scripts/` directory contains operational and verification tools. The ones used during
development are listed below; the operational ones (backup, restore, cron installation,
rehearsals) are described in [Operations](../10-operations/index.md).

| Script | Purpose |
| --- | --- |
| `test_integration.sh` | Runs the integration suite with a disposable Redis (`make test-integration`) |
| `smoke_stack.sh` | Read-mostly smoke test of a running stack |
| `uat_evidencia.sh` | Runs the acceptance checks and writes an evidence report |
| `load_baseline.py` | Latency baseline of the search endpoint (`make load-baseline`) |
| `check_bundle_budget.py`, `check_lazy_route_budget.py` | Frontend payload budgets (`make budget`) |
| `check_docs.py` | Rejects emojis and absolute local paths in Markdown |
| `generar_referencia_api.py` | Generates the API reference page from the OpenAPI document |
| `verificar_secretos.py` | Scans the working tree (and optionally Git history) for credentials |
| `check_env_produccion.py`, `check_compose_configuracion.py` | Validate a production `.env` and the production Compose file |
