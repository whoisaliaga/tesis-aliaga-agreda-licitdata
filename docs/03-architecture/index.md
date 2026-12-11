# Architecture

This section describes the software architecture of LicitData: how the system is
decomposed, how its parts communicate at runtime, which external systems it depends on,
and which quality attributes drive the structure. It follows a top-down view inspired by
the C4 model (context, containers, components) and complements it with runtime flows and
a discussion of cross-cutting concerns.

LicitData is a thesis project developed by Manuel Aliaga and Oscar Agreda at the
Pontificia Universidad Católica del Perú (PUCP), Peru.

## Contents

| Page | What it covers |
|---|---|
| [System context](context.md) | Actors, external systems, trust boundaries and the scope of the platform |
| [Containers and deployment units](containers.md) | Runtime processes, Docker Compose services, networks, volumes and startup order |
| [Backend architecture](backend.md) | The modular monolith, its business modules, layering rules and shared kernel |
| [Frontend architecture](frontend.md) | The single-page application, routing, server-state management and the API client |
| [Flow: authentication and sessions](flow-authentication.md) | Login, second factor, token rotation, logout and administrator-managed recovery |
| [Flow: SECOP ingestion](flow-ingestion.md) | Daily and queued synchronization, idempotent upserts, participation and retention |
| [Flow: documents and text extraction](flow-documents.md) | Document indexing, secure download, manual upload, PDF/OCR/ZIP extraction |
| [Flow: AI-assisted analysis](flow-analysis.md) | The analysis queue, evidence collection, prompt construction, validation and review |
| [Flow: opportunity vigilance](flow-vigilance.md) | Rule-first scoring, AI screening of the grey band and Telegram alerts |
| [Quality attributes and cross-cutting concerns](quality-attributes.md) | Security, reliability, concurrency, observability, performance, limitations |

## Architecture at a glance

LicitData is a web platform that supports the commercial analysis of Colombian public
procurement. It ingests open data published by SECOP II (the Colombian electronic public
procurement system) through the official open-data portal `datos.gov.co`, stores it in a
PostgreSQL read model, downloads procurement documents from the official document
service, and produces a structured, AI-assisted assessment of each opportunity that a
human analyst reviews before any decision is taken.

```mermaid
flowchart LR
    subgraph Users
        B[Browser]
    end
    subgraph LicitData
        WEB[web<br/>Nginx + React SPA]
        API[api<br/>FastAPI]
        SW[worker<br/>ingestion + vigilance]
        AW[analisis-worker<br/>analysis queue]
        DB[(PostgreSQL 16)]
        S3[(MinIO<br/>documents, avatars)]
        R[(Redis<br/>rate limits, cache)]
    end
    subgraph External
        SODA[datos.gov.co<br/>SODA API]
        DOCS[SECOP document<br/>download service]
        LLM[OpenAI-compatible<br/>AI provider]
        TG[Telegram Bot API]
    end
    B -->|HTTPS| WEB
    WEB -->|/api proxy| API
    API --> DB
    API --> S3
    API --> R
    SW --> DB
    SW --> S3
    SW --> SODA
    SW --> LLM
    SW --> TG
    AW --> DB
    AW --> S3
    AW --> SODA
    AW --> DOCS
    AW --> LLM
```

The main architectural characteristics are:

- **One deployable backend, several processes.** The backend is a single Python package
  (`backend/src/licitdata`) organised as a modular monolith. The same image runs three
  roles: the HTTP API (`uvicorn licitdata.main:app`), the ingestion/vigilance worker
  (`python -m licitdata.workers.sync_diario`) and the analysis worker
  (`python -m licitdata.workers.analisis`). See
  [ADR-0001](../04-design-decisions/adr-0001-modular-monolith.md).
- **PostgreSQL as the system of record and the work queue.** Long-running jobs
  (synchronizations and analyses) are rows in PostgreSQL claimed with
  `FOR UPDATE SKIP LOCKED`; there is no separate message broker. See
  [ADR-0007](../04-design-decisions/adr-0007-database-backed-work-queues.md).
- **A generated contract.** FastAPI produces the OpenAPI document and the frontend
  types are generated from it. See
  [ADR-0002](../04-design-decisions/adr-0002-generated-openapi-contract.md) and the
  [API section](../07-api/index.md).
- **Official sources only.** The platform consumes official open datasets and the
  official document download endpoint; it does not scrape web pages or solve CAPTCHAs.
- **Human-in-the-loop AI.** AI output is validated against a schema, its citations are
  checked against the collected evidence, and a human records a review. See
  [ADR-0008](../04-design-decisions/adr-0008-ai-integration-and-validation.md).
- **Cost-aware automation.** The vigilance worker decides most candidates with
  deterministic rules and sends only an uncertain "grey band" to the AI model, under a
  daily cap. See [ADR-0013](../04-design-decisions/adr-0013-rule-first-vigilance.md).

## Technology stack

| Layer | Technology | Where it is declared |
|---|---|---|
| Backend language and runtime | Python 3.12 | `backend/pyproject.toml`, `backend/Dockerfile` |
| HTTP framework | FastAPI, Uvicorn, Pydantic v2, pydantic-settings | `backend/pyproject.toml` |
| Database access | psycopg 3 with `psycopg_pool`, explicit SQL | `backend/src/licitdata/shared/db.py` |
| Schema migrations | Alembic (linear history) | `backend/migrations/` |
| Authentication | PyJWT (HS256), argon2-cffi, TOTP | `backend/src/licitdata/shared/security.py`, `shared/totp.py` |
| Document processing | pypdf, pdf2image + Poppler, pytesseract + Tesseract (`spa+eng`), python-docx, openpyxl | `backend/src/licitdata/modules/analisis/application/extractor.py` |
| Object storage | MinIO (S3 API) through the `minio` client | `backend/src/licitdata/shared/storage.py` |
| Cache and rate limiting | Redis 7.4 (optional in development, required in production) | `backend/src/licitdata/shared/ratelimit.py`, `shared/cache.py` |
| Metrics | `prometheus-client`, Prometheus, Grafana | `backend/src/licitdata/shared/metrics.py`, `observability/` |
| Logs | Structured JSON logs, Loki, Grafana Alloy | `backend/src/licitdata/shared/logging.py`, `observability/` |
| Frontend | React 19, TypeScript, Vite, Ant Design 6, TanStack Query, React Router 7 | `frontend/package.json` |
| Web server | Nginx (static SPA and reverse proxy) | `frontend/Dockerfile` |
| Database | PostgreSQL 16 with `pg_stat_statements`, `pg_trgm`, `unaccent` | `docker-compose.yml`, `backend/migrations/versions/` |
| Packaging and orchestration | Docker, Docker Compose (development and production overlays) | `docker-compose*.yml`, `Makefile` |

## Architectural drivers

The structure of the system follows from a small number of drivers. They are expanded in
[Quality attributes](quality-attributes.md) and in the
[design decisions](../04-design-decisions/index.md).

| Driver | Consequence in the architecture |
|---|---|
| Business rules must be readable and testable | Rules live in Python domain and application layers, never in stored procedures or triggers |
| A small team operates the platform on a single host | One codebase, one image, Docker Compose, no service mesh or broker |
| External sources are slow, rate-limited and occasionally incomplete | Keyset pagination, bounded retries, recorded evidence of every source query |
| AI calls cost money and may produce invalid output | Dedicated queue, per-user quota, schema validation, rule-first vigilance, daily caps |
| Analyses and synchronizations must survive restarts | Job state persisted in PostgreSQL, workers resume or release interrupted jobs on start |
| Documents are untrusted input | Host allowlist, HTTPS only, size caps, ZIP-bomb guards, prompt-injection rules |
| Commercial information must be protected | Short-lived tokens, rotating refresh cookies, encrypted secrets, audit trails |

## Relationship with other sections

- Requirements that motivate the architecture: [Requirements](../02-requirements/index.md).
- Rationale for each major decision: [Design decisions](../04-design-decisions/index.md).
- Module-level implementation details: [Implementation](../05-implementation/index.md).
- Database schema and data lifecycle: [Data](../06-data/index.md).
- HTTP contract: [API](../07-api/index.md).
- Security controls and governance: [Security and governance](../09-security-and-governance/index.md).
- Installation, configuration and observability operations: [Operations](../10-operations/index.md).
