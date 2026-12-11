# Solution overview

This page describes LicitData end to end at a level suitable for a thesis
introduction. The [architecture](../03-architecture/index.md) and
[implementation](../05-implementation/index.md) sections go into detail.

## System context

```mermaid
flowchart LR
    analyst([Analyst])
    admin([Administrator])
    subgraph LicitData
        web[Web SPA<br/>React + Ant Design]
        api[API<br/>FastAPI]
        worker[Ingestion worker<br/>sync + vigilance]
        aworker[Analysis worker]
        db[(PostgreSQL)]
        s3[(MinIO<br/>object storage)]
        redis[(Redis<br/>optional)]
    end
    soda[[datos.gov.co<br/>SECOP open data]]
    archive[[SECOP document<br/>archive / hosts]]
    llm[[AI provider<br/>OpenAI-compatible]]
    tg[[Telegram]]

    analyst --> web
    admin --> web
    web --> api
    api --> db
    api --> s3
    api --> redis
    worker --> soda
    worker --> db
    worker --> llm
    worker --> tg
    aworker --> db
    aworker --> s3
    aworker --> archive
    aworker --> soda
    aworker --> llm
```

- The **web** application is a single-page application served by nginx. It talks
  only to the API.
- The **API** (`backend/src/licitdata/main.py`) serves the REST contract under
  `/api/v1`, authenticates users and enqueues analyses. It never runs the long AI
  work itself, so restarting or redeploying the API does not interrupt analyses.
- The **ingestion worker** (`backend/src/licitdata/workers/sync_diario.py`)
  synchronizes SECOP II processes every 24 hours over the last two days
  (`SYNC_INTERVAL_HOURS`, `SYNC_DIAS_ATRAS`), executes synchronizations queued by
  administrators, refreshes bidders, generates close-date alerts, indexes documents,
  and, when enabled, runs the opportunity vigilance.
- The **analysis worker** (`backend/src/licitdata/workers/analisis.py`) takes
  queued analyses, collects documents and bidders, extracts text and calls the AI
  provider.
- **PostgreSQL 16** holds all relational data; **MinIO** stores document files
  and avatars; **Redis** (optional in development, required in production) shares
  rate limits, the analysis quota and the catalog cache across processes.

## Capability map

| Capability | User-facing page | Backend module(s) |
| --- | --- | --- |
| Authentication, sessions, profile, second factor | Login, **Mi perfil** | `identidad` |
| Master catalogs | **Catálogos** | `catalogos` |
| Opportunity search and tracking | **Inicio**, **Licitaciones** | `licitaciones` |
| Ingestion of SECOP II processes | **Administración / Sincronización** | `ingesta` |
| Documents and text extraction | Analysis sources panel | `documentos`, `analisis` (extractor) |
| Bidders | Analysis sources panel | `ofertas` |
| AI analysis, review, questions | **Análisis** | `analisis`, `ia` |
| AI provider configuration | **Administración / Configuración IA** | `configuracion_ia` |
| Close-date alerts | Bell, **Notificaciones**, **Mi perfil** | `notificaciones` |
| Opportunity vigilance | **Administración / Criterios de vigilancia**; Telegram | `vigilancia` |
| Access audit and activity log | **Administración / Auditoría**, **Actividad** | `identidad`, `auditoria` |

Each backend module lives under `backend/src/licitdata/modules/<module>/` and is
organized in four layers: `domain` (entities and rules), `application` (use cases
and ports), `infrastructure` (PostgreSQL, HTTP clients, storage) and `api`
(FastAPI routers and schemas). Business rules live in Python, not in database
procedures.

## Main flow: from open data to a decision

```mermaid
sequenceDiagram
    autonumber
    participant W as Ingestion worker
    participant S as datos.gov.co
    participant U as Analyst (web)
    participant A as API
    participant Q as Analysis worker
    participant L as AI provider

    W->>S: Query SECOP II processes (last 2 days)
    W->>W: Upsert processes, mark participation, refresh bidders,<br/>generate close-date alerts, index documents
    U->>A: Search and filter processes
    U->>A: Open a process and request its analysis
    A->>A: Reuse existing analysis or enqueue a new one (pendiente)
    Q->>S: Query bidders and document index
    Q->>Q: Download documents, extract text / OCR (recopilando)
    Q->>L: Send context with untrusted text and JSON schema (analizando)
    L-->>Q: Structured JSON report
    Q->>Q: Validate the report and store it (listo)
    U->>A: Read report, open cited pages, answer questions
    U->>A: Record human review (agreement + notes)
```

The analysis moves through explicit states, shown to the user in Spanish:

```mermaid
stateDiagram-v2
    [*] --> pendiente: requested
    pendiente --> recopilando: worker takes it
    recopilando --> analizando: inputs collected
    recopilando --> sin_ia: no AI key configured
    analizando --> listo: valid report
    analizando --> error: provider or validation failure
    listo --> pendiente: regenerate (inputs changed or user request)
    error --> pendiente: retry
    sin_ia --> pendiente: regenerate after configuring AI
```

When the inputs of a finished analysis change (new documents, new bidders or
updated process data), the analysis is flagged as **outdated** (*desactualizado*)
and the user is invited to regenerate it.

## The AI report

The AI must answer with a JSON object that follows a fixed schema
(`backend/src/licitdata/modules/ia/application/prompts.py`). The backend validates
it before storing it.

| Field | Meaning |
| --- | --- |
| `resumenEjecutivo` | Executive summary |
| `informacionClave` | Key facts of the process |
| `riesgos` | Risks identified |
| `preguntasEntidad` | Questions to ask the contracting entity |
| `relacionEmpresa` | Company-versus-requirements matrix: `servicio`, `evidencia`, `brecha` (gap), `accion` |
| `competencia` | Known competition |
| `evidencia` | Citations: `documento`, `pagina`, `cita` |
| `recomendacion` | `decision` (`participar`, `no_participar`, `analizar_mas`), `confianza` (0–100), `condiciones`, `justificacion` |

## Technology stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.12+, FastAPI, Uvicorn, psycopg 3 (with connection pool), Pydantic 2, Alembic |
| Security libraries | PyJWT, argon2-cffi, cryptography |
| Document processing | pypdf, pdf2image and pytesseract (OCR), python-docx, openpyxl |
| Frontend | React 19, TypeScript 5, Vite, Ant Design 6, TanStack Query 5, React Router 7 |
| API contract | OpenAPI generated by FastAPI; frontend types generated with `openapi-typescript` |
| Data | PostgreSQL 16 (full-text search, `unaccent`, `pg_trgm`), MinIO (S3-compatible), Redis 7 |
| AI | OpenAI-compatible providers configured in `backend/src/licitdata/modules/configuracion_ia/domain/politica.py` |
| Observability | Prometheus, Grafana, Loki, Grafana Alloy, postgres/node/blackbox exporters |
| Packaging | Docker images and Docker Compose (`docker-compose.yml` plus development and production overlays) |
| Testing | pytest, Vitest, Playwright (end-to-end, accessibility with axe, visual regression) |

## Repository layout

```text
backend/            FastAPI application, Alembic migrations, tests
  src/licitdata/
    main.py         API application factory
    cli.py          Administrative command line (create admin, sync, backfill, MFA…)
    workers/        Ingestion worker and analysis worker
    shared/         Configuration, database, security, rate limiting, storage, metrics
    modules/        catalogos, identidad, licitaciones, ingesta, documentos, ofertas,
                    notificaciones, configuracion_ia, analisis, ia, vigilancia, auditoria
  migrations/       Alembic schema migrations and seed data
frontend/           React application, unit tests and Playwright end-to-end tests
  src/app/          Router and application shell
  src/features/     One folder per functional area
  src/shared/       API client, generated schema, theme, shared UI
observability/      Prometheus, Grafana, Loki and Alloy configuration
scripts/            Backup, restore, environment checks, budgets, documentation checks
docs/               This documentation
```

## Where to go next

- The precise behavior the system must exhibit: [requirements](../02-requirements/index.md).
- How the parts fit together: [architecture](../03-architecture/index.md).
- How to use the application: [user guide](../11-user-guide/index.md).
- How to install and run it: [operations](../10-operations/index.md).
