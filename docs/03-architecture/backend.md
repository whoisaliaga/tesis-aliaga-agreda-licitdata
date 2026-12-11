# Backend Architecture

The backend is a **modular monolith**: one Python package, `backend/src/licitdata`,
divided into business modules (verticals) that each own their domain model, use cases,
adapters and HTTP layer. This page describes the decomposition, the dependency rules
and the shared kernel. The design rationale is in
[ADR-0001](../04-design-decisions/adr-0001-modular-monolith.md); module-by-module
implementation details are in [Implementation](../05-implementation/index.md).

## Package layout

```text
backend/
  src/licitdata/
    main.py              FastAPI application factory (create_app) and router wiring
    cli.py               Operational CLI (python -m licitdata.cli ...)
    workers/
      sync_diario.py     Ingestion and vigilance worker loop
      analisis.py        Analysis worker loop
    modules/
      <module>/
        domain/          Entities, value objects, business rules (no I/O)
        application/     Use cases (services) and ports (Protocols)
        infrastructure/  PostgreSQL repositories, SODA, S3, AI and Telegram adapters
        api/             FastAPI routers and Pydantic schemas
    shared/              Cross-cutting infrastructure
  migrations/            Alembic environment and linear revisions
  tests/                 Unit and integration tests
```

## Business modules

| Module | Responsibility | Main tables |
|---|---|---|
| `catalogos` | Read-only master data: procurement states, procurement types (modalities), currencies, departments, business areas; cached in Redis | `estados_licitacion`, `tipos_licitacion`, `monedas`, `departamentos`, `areas_negocio` |
| `identidad` | Authentication, sessions, roles, user administration, profile and avatar, TOTP second factor, password policy, authentication audit | `usuarios`, `refresh_tokens`, `password_reset_tokens`, `auth_eventos` |
| `auditoria` | Activity log of user actions and last-activity tracking through an HTTP middleware | `actividad` (plus columns in `usuarios`, `refresh_tokens`) |
| `licitaciones` | Opportunity read model: search, filters, statistics, follow/unfollow, CSV export | `licitaciones`, `licitaciones_seguidas` |
| `ingesta` | SECOP II synchronization (daily, queued, backfill), mapping, area classification, participation, retention, source evidence | `sincronizaciones`, `licitaciones` |
| `documentos` | Document index from the yearly archive datasets, secure download to MinIO, manual upload | `licitaciones_documentos` |
| `ofertas` | Bidders per process from dataset `hgi6-6wh3` and bidder counters | `licitaciones_ofertas` |
| `notificaciones` | Close-date alert preferences, daily generation with deduplication, in-app notifications | `preferencias_alerta_cierre`, `alertas_cierre_enviadas`, `notificaciones` |
| `configuracion_ia` | Provider policy, active provider and model, hybrid API keys, connection test | `system_ai_provider`, `ia_claves` |
| `ia` | OpenAI-compatible client, prompts, JSON parsing and repair, response validation | — |
| `analisis` | Analysis orchestration, text extraction (PDF, OCR, DOCX, XLSX, ZIP), service-catalogue matching, human review, questions for the entity | `analisis_presente`, `analisis_revisiones`, `analisis_respuestas`, `analisis_respuestas_historial`, `catalogo_servicios` |
| `vigilancia` | Business-hours vigilance: deterministic scoring, AI screening of the grey band, Telegram outbox, editable criteria | `vigilancia_criterios`, `vigilancia_screenings`, `vigilancia_envios` |

## Layering rules

Each module follows the same four layers. The dependency direction always points
inwards, towards the domain:

```mermaid
flowchart LR
    api[api<br/>routers, schemas] --> application
    application[application<br/>services, ports] --> domain[domain<br/>models, rules]
    infrastructure[infrastructure<br/>repositories, adapters] -.implements ports.-> application
    infrastructure --> domain
```

| Layer | Contains | May depend on | Must not |
|---|---|---|---|
| `domain` | Dataclasses, enumerations (`Rol`), pure rules (`vigilancia/domain/scoring.py`, `licitaciones/domain/filtros.py`) | Standard library | Perform I/O, import frameworks |
| `application` | Use-case services (`IngestaService`, `AnalisisService`, `VigilanciaService`, ...) and `Protocol` ports | `domain`, ports of other modules | Execute SQL or HTTP directly |
| `infrastructure` | `Postgres*Repository` classes with explicit SQL, `SodaClient`, `SecopArchivosClient`, `LLMAPIClient`, `TelegramClient`, `MinioStorage` | `domain`, `application` ports, `shared` | Contain business decisions |
| `api` | `APIRouter` objects, Pydantic request/response models with camelCase aliases | `application`, `identidad.api.dependencies`, `shared` | Contain SQL |

Ports are expressed as `typing.Protocol` classes (for example
`modules/analisis/application/ports.py`), which lets the unit tests replace every
adapter with an in-memory fake (`backend/tests/fakes`).

### Composition

Services are composed explicitly, without a dependency-injection framework:

- HTTP requests obtain services through FastAPI dependencies (`Depends(get_service)`).
- The analysis service is assembled once per connection pool by
  `modules/analisis/infrastructure/composicion.py::crear_servicio`, which is shared by
  the API and the analysis worker. It wires one SODA client (shared by documents and
  bidders), the MinIO storage, the documents and bidders services, the text extractor and
  the AI analyzer.
- The vigilance service is assembled by `modules/vigilancia/infrastructure/composicion.py`.
- Workers and the CLI build their services directly from `get_settings()` and
  `get_pool()`.

### Cross-module collaboration

Modules collaborate through application services, not through each other's tables. For
example, `AnalisisService` uses `DocumentosService` and `OfertasService` to collect
evidence, and the AI analyzer obtains credentials through `ConfiguracionIAService`.
Read-only joins across tables are allowed in repositories when a use case needs them
(for example, the analysis repository reads the bidders of a process to build the
context), but writes stay inside the owning module.

## Application entry point

`backend/src/licitdata/main.py::create_app` builds the FastAPI application:

1. Loads settings and configures structured logging.
2. Refuses to start if `JWT_SECRET` is shorter than 32 characters or if
   `validar_configuracion` reports unsafe settings for the environment.
3. Publishes `/docs`, `/redoc` and `/openapi.json` only in local environments.
4. Starts the internal metrics server on `METRICS_PORT` when metrics are enabled.
5. Installs middleware: GZip (≥ 1000 bytes), `TrustedHostMiddleware` (when
   `ALLOWED_HOSTS` is not `*`), CORS for `CORS_ALLOWED_ORIGINS` with credentials, a
   timing middleware that records Prometheus metrics by route template and logs requests
   slower than `SLOW_REQUEST_MS` (500 ms by default), and the activity-audit middleware.
6. Installs the uniform error handlers.
7. Includes the routers of every module and the health router.

## Shared kernel

`backend/src/licitdata/shared` contains only cross-cutting infrastructure:

| File | Responsibility |
|---|---|
| `config.py` | `Settings` (pydantic-settings, reads `.env`), environment classification, production validation |
| `db.py` | Lazily opened `psycopg_pool.ConnectionPool` (`DB_POOL_MIN`, `DB_POOL_MAX`, default 1–25) |
| `errors.py` | `AppError` hierarchy and the uniform error envelope handlers |
| `schemas.py` | `ErrorOut` model published in the OpenAPI contract |
| `security.py` | JWT creation and validation (HS256, issuer `licitdata`, audience `licitdata-api`), opaque tokens, SHA-256 token hashing |
| `secrets.py` | Fernet encryption of secrets at rest with an HKDF-derived key |
| `totp.py` | TOTP generation and verification for the second factor |
| `ratelimit.py` | Login, refresh, reset and MFA limiters; per-user analysis quota (sliding window, Redis with Lua script) |
| `redis.py`, `cache.py` | Optional Redis client and JSON cache that degrades to no cache |
| `storage.py` | `MinioStorage` adapter behind the `Almacenamiento` protocol |
| `metrics.py` | Prometheus registry, event metrics, database-backed state collector, metrics server |
| `logging.py` | JSON or text logging with credential redaction |
| `health.py` | `/health` and `/health/ready` |
| `csv_seguro.py` | Neutralizes spreadsheet formula prefixes in CSV exports |

## Data access

- SQL is written explicitly in repositories and executed with psycopg 3. There is no
  ORM at runtime; SQLAlchemy is used only by Alembic to run migrations.
- PostgreSQL stores and queries data; it does not hold business logic. There are no
  stored procedures or business triggers. The only SQL function is `f_unaccent`, an
  `IMMUTABLE` wrapper that allows `unaccent` inside indexes.
- Dynamic queries (the opportunity list) are built in Python with parameters; sort
  columns are resolved against a whitelist (`licitaciones/domain/filtros.py`).
- Concurrency-sensitive operations use database primitives: partial unique indexes,
  `ON CONFLICT` upserts and `FOR UPDATE SKIP LOCKED`.

## Error handling

All errors share one envelope, implemented in `shared/errors.py`:

```json
{"error": {"code": "not_found", "message": "Licitación no encontrada", "details": null}}
```

- Domain and application errors subclass `AppError`, which carries an HTTP status, a
  stable `code` and optional response headers (for example `Retry-After`).
- Request validation errors return `422` with `code = "validation_error"` and a list of
  `{loc, msg, type}` entries; the raw input is never echoed, because it may contain
  passwords.
- Unhandled exceptions return `500` with `code = "internal_error"` and a
  `correlationId` that also appears in the server log.

The list of codes is in the [API section](../07-api/index.md).

## Background work

| Work | Where it runs | Trigger |
|---|---|---|
| AI analysis of a process | `analisis-worker` | Row in `analisis_presente` with `estado = 'pendiente'` |
| Queued synchronization | `worker` | Row in `sincronizaciones` with `estado = 'pendiente'` (polled every 60 s) |
| Daily synchronization, bidders refresh, close-date alerts, document indexing | `worker` | Every `SYNC_INTERVAL_HOURS` (24 by default) |
| Identity and activity retention | `worker` | Once every 24 hours |
| Vigilance pass and Telegram dispatch | `worker` | Every `VIGILANCIA_INTERVALO_MINUTOS` when `VIGILANCIA_ENABLED=true` |
| Document download for one process | `api` background task | `POST /api/v1/licitaciones/{codigo}/documentos/sincronizar` |
| Text extraction after a manual upload | `api` background task | `POST /api/v1/licitaciones/{codigo}/documentos` |

## Operational CLI

`python -m licitdata.cli` (`backend/src/licitdata/cli.py`) offers the commands an
operator needs outside the web interface:

| Command | Purpose |
|---|---|
| `crear-admin --email --nombre [--password]` | Creates the first superadministrator (password from the flag, `LICITDATA_ADMIN_PASSWORD` or an interactive prompt) |
| `sincronizar [--desde] [--hasta] [--limit]` | Runs one synchronization for an update window |
| `backfill --desde --hasta [--limit]` | Loads processes by publication date, month by month, without retention |
| `retener [--meses 24] [--hard]` | Applies retention to closed processes (soft delete by default) |
| `marcar-participacion` | Marks processes where a company NIT appears as bidder |
| `sincronizar-oferentes` | Refreshes bidders of open, participated and followed processes |
| `documentos-indexar [--limite]` | Indexes documents of open processes from the archive datasets |
| `generar-alertas` | Generates today's close-date alerts |
| `mfa-habilitar`, `mfa-confirmar`, `mfa-deshabilitar` | Manages a user's TOTP second factor |

## Trade-offs

| Benefit | Cost |
|---|---|
| One codebase, one image and one deployment pipeline | Modules share a process space and a database; boundaries are enforced by convention and review, not by the network |
| Explicit SQL is transparent and tunable (`pg_stat_statements`, measured indexes) | More code to write than with an ORM; schema changes touch repositories by hand |
| Ports make every use case testable with fakes | Some indirection (protocols, composition functions) for small modules |
| PostgreSQL primitives replace a broker | Queue throughput is bounded by polling intervals; acceptable for tens of jobs, not for high-volume streaming |
