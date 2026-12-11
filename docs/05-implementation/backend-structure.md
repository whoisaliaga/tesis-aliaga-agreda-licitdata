# Backend structure

The backend is a single Python package, `licitdata`, located in
`backend/src/licitdata/`. It is distributed as the `licitdata-backend` project
(`backend/pyproject.toml`), requires Python 3.12 or newer and runs three kinds of
processes from the same code base: the HTTP API, the ingestion worker and the
analysis worker (see [Workers and CLI](workers-and-cli.md)).

## Package layout

```text
backend/src/licitdata/
├── main.py            # FastAPI application factory (create_app) and ASGI app
├── cli.py             # Operational command-line interface
├── modules/           # Business modules (one directory per bounded context)
│   ├── analisis/      ├── auditoria/      ├── catalogos/
│   ├── configuracion_ia/                  ├── documentos/
│   ├── ia/            ├── identidad/      ├── ingesta/
│   ├── licitaciones/  ├── notificaciones/ ├── ofertas/
│   └── vigilancia/
├── shared/            # Cross-cutting infrastructure (no business rules)
└── workers/           # Long-running background processes
    ├── sync_diario.py # Ingestion, document indexing, alerts, vigilance, retention
    └── analisis.py    # AI analysis queue consumer
```

Runtime dependencies are deliberately few and are all declared in
`backend/pyproject.toml`: FastAPI and Uvicorn for HTTP, psycopg 3 with its
connection pool for PostgreSQL, Pydantic and pydantic-settings for validation and
configuration, Alembic for migrations, PyJWT and argon2-cffi for authentication,
httpx for outbound HTTP, pypdf, python-docx, openpyxl, pdf2image and pytesseract
for text extraction, the MinIO client for object storage, `cryptography` for
secrets at rest, `prometheus-client` for metrics and `redis` for shared state.
There is no ORM: repositories issue explicit, parameterised SQL.

## The four-layer module pattern

Every business module follows the same internal structure. The pattern applies
the ports-and-adapters (hexagonal) idea at module scale: business rules depend on
abstractions, and infrastructure implements them.

| Layer | Directory | Contents | May depend on |
| --- | --- | --- | --- |
| Domain | `domain/` | Immutable dataclasses (`@dataclass(frozen=True, slots=True)`), pure functions and domain errors | Nothing outside the module except `shared.errors` |
| Application | `application/` | Use-case services and `Protocol` ports describing what the service needs | Domain |
| Infrastructure | `infrastructure/` | PostgreSQL repositories, HTTP clients, composition helpers | Application ports, `shared` |
| API | `api/` | FastAPI router, Pydantic request and response schemas, dependency providers | Application, infrastructure (for wiring only) |

The vigilance module illustrates the dependency direction:

```mermaid
flowchart TB
    subgraph api
        R[router.py<br/>CriteriosIO]
    end
    subgraph application
        S[service.py<br/>VigilanciaService]
        P[ports.py<br/>VigilanciaRepository<br/>AnalizadorScreening<br/>ClienteTelegram]
        C[criterios.py<br/>CriteriosService]
    end
    subgraph domain
        M[models.py]
        SC[scoring.py]
        H[horario.py]
        MS[mensaje.py]
    end
    subgraph infrastructure
        PR[repository.py]
        AZ[analizador.py]
        TG[telegram.py]
        CO[composicion.py]
    end
    R --> C
    S --> P
    S --> SC & H & MS
    PR -. implements .-> P
    AZ -. implements .-> P
    TG -. implements .-> P
    CO --> S & PR & AZ & TG
```

### Ports as structural types

Ports are `typing.Protocol` classes, for example `IngestaRepository` and
`FuenteProcesos` in `modules/ingesta/application/ports.py`, or
`AnalisisRepository` and `AnalizadorIA` in `modules/analisis/application/ports.py`.
Because protocols are structural, an infrastructure class satisfies a port simply
by having the right methods; it never imports the port. The same property makes
unit tests cheap: a test passes an in-memory fake with the same method names, and
the service cannot tell the difference. This is the main reason the domain and
application layers can be tested without PostgreSQL, Redis or network access.

### Dependency wiring

Routers build services through FastAPI dependencies. A typical provider receives
the connection pool and returns a fully assembled service:

```python
# modules/ofertas/api/router.py
def get_service(pool: ConnectionPool = Depends(get_pool)) -> OfertasService:
    settings = get_settings()
    soda = SodaClient(settings.secop_base_url, app_token=settings.secop_app_token, ...)
    return OfertasService(SodaOfertas(soda), PostgresOfertasRepository(pool))
```

Services that are expensive to build or that hold HTTP clients are composed once
per process. `modules/analisis/infrastructure/composicion.py` exposes
`crear_servicio(pool)` decorated with `functools.lru_cache`, so the API and the
analysis worker share one `AnalisisService`, one SODA client and one storage
client per connection pool. The vigilance worker uses the equivalent
`modules/vigilancia/infrastructure/composicion.py`.

### Module boundaries

Modules collaborate through application services and domain types, not through
each other's repositories. For example, `AnalisisService` receives a
`DocumentosService` and an `OfertasService` and calls their public methods to
collect documents and bidders. For read-only context, a module may run its own
queries over shared tables: `PostgresAnalisisRepository` reads extracted text
from `licitaciones_documentos` without going through the documents service.
Some small domain utilities are reused across
modules on purpose: `modules/ingesta/domain/catalogos_secop.py` (text
normalization and tokenisation) and `modules/ingesta/domain/evidencia.py` (the
evidence trace of source queries) are imported by `ofertas`, `documentos` and
`analisis`, because they describe the shared data source.

## Application assembly

`backend/src/licitdata/main.py` defines `create_app()`, which builds and returns
the FastAPI application. The module-level `app = create_app()` is the ASGI entry
point used by `uvicorn licitdata.main:app`.

`create_app()` performs these steps in order:

1. Loads settings with `get_settings()` and configures logging.
2. Refuses to start if `JWT_SECRET` is shorter than 32 characters.
3. Calls `validar_configuracion(settings)`, which raises if the environment
   requires production-grade secrets and any rule fails (see *Configuration*
   below).
4. Creates the FastAPI instance. The OpenAPI schema, Swagger UI (`/docs`) and
   ReDoc (`/redoc`) are published only when the environment does not require
   production secrets; otherwise their URLs are set to `None`.
5. Starts the Prometheus metrics server on an internal port when
   `METRICS_ENABLED` is true.
6. Installs middleware: GZip (responses above 1,000 bytes), `TrustedHostMiddleware`
   when `ALLOWED_HOSTS` is not `*`, CORS with an explicit origin list and
   credentials enabled, a timing middleware, and the activity-audit middleware.
7. Installs the error handlers and includes fifteen routers.

The timing middleware records three Prometheus series per request
(`http_requests_total`, `http_request_duration_seconds` and an in-flight gauge),
labelled by HTTP method, *route template* and status code. Using the template
(`/api/v1/licitaciones/{codigo}`) instead of the concrete path keeps label
cardinality independent of the data. Requests slower than `SLOW_REQUEST_MS`
(default 500 ms) are logged as warnings, and the `X-Process-Time-Ms` header is
added only in development.

The application lifespan closes the shared SODA HTTP clients and the database
pool on shutdown.

### Routers

| Router module | Prefix |
| --- | --- |
| `shared/health.py` | `/health`, `/health/ready` |
| `catalogos/api/router.py` | `/api/v1/catalogos` |
| `analisis/api/router.py` | `/api/v1/analisis/presente` |
| `identidad/api/router_auth.py`, `router_usuarios.py`, `router_admin.py` | `/api/v1/auth`, user and admin routes |
| `auditoria/api/router.py` | admin activity routes |
| `licitaciones/api/router.py` | `/api/v1/licitaciones` |
| `ingesta/api/router.py` | `/api/v1/admin/sincronizacion`, `/api/v1/sincronizacion` |
| `documentos/api/router.py` | `/api/v1/licitaciones/{codigo}/documentos` |
| `ofertas/api/router.py` | `/api/v1/licitaciones/{codigo}/oferentes` |
| `notificaciones/api/router.py` | `/api/v1/notificaciones` |
| `configuracion_ia/api/router.py` | `/api/v1/admin/configuracion-ia` |
| `vigilancia/api/router.py` | `/api/v1/admin/vigilancia/criterios` |

The full contract is described in [API](../07-api/index.md). `/health` is a
liveness probe that never touches the database; `/health/ready` executes
`SELECT 1` and answers `503` when PostgreSQL is unreachable.

## Shared kernel

`backend/src/licitdata/shared/` holds infrastructure that every module uses. It
contains no business rules.

### Configuration (`shared/config.py`)

`Settings` is a `pydantic_settings.BaseSettings` subclass that reads environment
variables and, if present, `.env` or `../.env`. `get_settings()` is cached with
`lru_cache`, so settings are parsed once per process. Comma-separated variables
are exposed as typed properties, for example `nits_empresa`,
`vigilancia_dias_set`, `cors_origins` and `hosts_descarga`.

The configuration is *fail-closed*. The property `exige_secretos` is true when
`EXIGIR_SECRETOS=true` or when `ENVIRONMENT` is anything other than `local`,
`test`, `docker` or `ci`; a misspelled environment name therefore activates the
production rules instead of disabling them. Under those rules
`errores_configuracion()` reports, among others:

- `JWT_SECRET` or `SECRETS_KEY` missing, shorter than 32 characters or equal to
  the published development default;
- `EXPOSE_RESET_LINKS=true`, `COOKIE_SECURE=false` or an `http://`
  `APP_PUBLIC_URL`;
- an empty `REDIS_URL` (the AI quota would become per process);
- default MinIO credentials;
- `ALLOWED_HOSTS=*`.

The API and both workers call `validar_configuracion()` at start-up and refuse to
run with an insecure configuration. The complete variable list lives in the
configuration reference of [Operations](../10-operations/index.md).

### Database access (`shared/db.py`)

`get_pool()` lazily creates a single `psycopg_pool.ConnectionPool` per process
(`DB_POOL_MIN`, default 1; `DB_POOL_MAX`, default 25; 10-second acquisition
timeout). Importing the application or running unit tests never opens a
connection; only the first real query does. Repositories borrow a connection with
`with pool.connection() as conn:`, which commits on success and rolls back on
exception.

The helper `requerida(fila)` narrows `T | None` to `T` for queries that always
return a row (`RETURNING`, aggregates). A missing row is treated as a server
fault and raises immediately, rather than surfacing later as an opaque
`TypeError`. This also lets `mypy` type-check repositories precisely.

### Error envelope (`shared/errors.py`, `shared/schemas.py`)

Successful responses return the resource directly. Every error response has the
same shape:

```json
{"error": {"code": "not_found", "message": "Licitación no encontrada", "details": null}}
```

Business code raises subclasses of `AppError`, each with a stable `code` and HTTP
status: `NotFoundError` (404, `not_found`), `ServicioNoDisponible` (503,
`service_unavailable`), and in the identity domain `ReglaNegocio` (400,
`business_rule`), `PermisoDenegado` (403, `forbidden`), `NoAutenticado` (401),
`Conflicto` (409) and `DemasiadasSolicitudes` (429, `rate_limited`). Modules add
their own, for example `SincronizacionEnCurso` (409, `sync_in_progress`),
`IANoConfigurada` (503, `ai_not_configured`) and `ErrorIA` (502, `ai_error`).

`install_error_handlers()` maps four exception families to the envelope:

| Exception | Status | Notes |
| --- | --- | --- |
| `AppError` | the subclass status | Optional response headers, for example `Retry-After` |
| Starlette `HTTPException` | as raised | 401/403/404 mapped to stable codes |
| `RequestValidationError` | 422 | Only `loc`, `msg` and `type` are returned; the raw `input` is never echoed because it may contain passwords |
| Any other exception | 500 | A random correlation identifier is logged with the stack trace and returned as `correlationId`; no internal detail reaches the client |

`ErrorOut` in `shared/schemas.py` declares the envelope as a Pydantic model so
that the published OpenAPI contract documents the real error body.

### Object storage (`shared/storage.py`)

`Almacenamiento` is a protocol with `subir`, `abrir` and `eliminar`.
`MinioStorage` implements it on top of the MinIO client, creates the bucket
(`STORAGE_BUCKET`, default `documentos-licitdata`) on first use and streams
downloads in 64 KiB blocks. `get_almacenamiento()` caches a single instance per
process because building a client requires a network round-trip to check the
bucket.

### Redis and caching (`shared/redis.py`, `shared/cache.py`)

`get_redis()` returns a Redis client configured with 0.5-second socket timeouts,
or `None` when `REDIS_URL` is empty. `cached_json(key, ttl, compute)` returns a
cached JSON string or computes and stores it; if Redis is absent or failing it
simply computes the value. Caching therefore degrades to "no cache", never to an
error. Rate limiting, in contrast, has an explicit fail-closed mode for the cost
quota (see [AI-assisted analysis](ai-analysis.md)).

### Rate limiting (`shared/ratelimit.py`)

Two families of limiters exist. `InMemoryRateLimiter` and `RedisRateLimiter`
count failed attempts for authentication flows (login by account and by IP,
refresh, password reset, MFA); the Redis variant shares counts across replicas
and falls back to the local counter if Redis fails. `CuotaLlamadas` implements a
sliding-window quota for costly operations; `analisis_cuota` allows 20 analysis
requests per user per hour. The in-memory registry is bounded (`max_keys`) so
that the process cannot grow without limit. Authentication controls are
described in [Security and governance](../09-security-and-governance/index.md).

### Logging (`shared/logging.py`)

`configure_logging()` writes to standard output, either as one JSON object per
line (`LOG_FORMAT=json`, the default, suitable for Loki) or as plain text.
`JsonFormatter` emits `ts`, `level`, `logger`, `msg` and any `extra=` fields, and
redacts credentials as a last line of defence: `Bearer` tokens and
`token=`/`api_key=`/`password=`/`secret=`/`authorization=`/`cookie=` values are
replaced with `***`, and extra fields whose names look sensitive are masked.

### Metrics (`shared/metrics.py`)

All metrics are registered in a dedicated `CollectorRegistry` and served by
`iniciar_servidor_métricas()` on `METRICS_PORT` (default 9100), outside the API
and outside the OpenAPI contract. There are two families:

- **Event metrics** (counters and histograms) that the code increments, for
  example `sincronizacion_filas_total`, `datos_gov_respuestas_total`,
  `analisis_resultados_total`, `llmapi_tokens_total`,
  `documentos_extraccion_total`, `vigilancia_decisiones_total` and
  `analisis_cuota_degradada_total`.
- **State metrics** (gauges) read from PostgreSQL by a custom collector on every
  scrape: `analisis_en_cola` by state, `analisis_edad_mas_viejo_segundos`,
  `sincronizacion_en_cola` and `sincronizacion_ultima_ok_edad_segundos`. Only the
  API registers this collector, so the series are not duplicated by workers.

A documented cardinality rule applies to every metric: no label depends on data
(no user, e-mail, tax identifier or process code). Dashboards and alert rules are
covered in [Operations](../10-operations/index.md).

### Secrets at rest (`shared/secrets.py`)

`cifrar()` and `descifrar()` encrypt short secrets, such as AI provider API keys
entered through the user interface and TOTP seeds, with Fernet. The Fernet key is
derived from `SECRETS_KEY` with HKDF-SHA256 and a fixed domain-separation label,
so a value shared with `JWT_SECRET` would still produce unrelated keys.

### CSV safety (`shared/csv_seguro.py`)

`celda_segura()` prefixes an apostrophe to any string cell that starts with `=`,
`+`, `-`, `@`, a tab or a carriage return. Spreadsheet applications would
otherwise execute such cells as formulas (CSV injection). Every CSV export in the
API passes user-controlled cells through this function.

## Activity auditing

The `auditoria` module records what authenticated users do. It is installed as
HTTP middleware in `main.py` (except when `ENVIRONMENT=test` or
`AUDIT_ACTIVITY_ENABLED=false`).

`modules/auditoria/application/service.py` defines `ACCIONES_AUDITADAS`, a
curated dictionary keyed by `(HTTP method, route template)`. Examples include
`("GET", "/api/v1/licitaciones/{codigo}") -> "licitacion_consultada"`,
`("POST", "/api/v1/analisis/presente/{codigo}") -> "analisis_solicitado"` and
`("PUT", "/api/v1/admin/configuracion-ia/claves/{proveedor}") -> "ia_clave_guardada"`.
List searches are intentionally excluded because they are the most frequent and
least informative events, and the audit routes themselves are excluded to avoid
feedback.

For each response, the middleware in `application/middleware.py`:

1. resolves the route template and looks up the action; unlisted routes are
   ignored;
2. decodes the access token from the `Authorization` header, without a database
   query, to obtain the user, session and e-mail;
3. updates the session's last-activity timestamp at most once per minute per
   session (`RegistroActividad`, bounded to 5,000 sessions in memory);
4. writes the action with IP, user agent, path parameters and success flag.

Database writes run in a thread pool (`run_in_threadpool`) so the event loop does
not wait for PostgreSQL, and any failure is logged and swallowed: auditing never
breaks the request it observes. Because the mapping is declarative, a new
endpoint is audited by adding one dictionary entry rather than by remembering to
call the auditor in each handler. Retention of the activity log is applied daily
by the ingestion worker (`ACTIVIDAD_RETENCION_DIAS`, default 180 days).

## Design trade-offs

| Decision | Benefit | Cost or limitation |
| --- | --- | --- |
| Modular monolith instead of services | One deployable, one transaction scope, simple local development | Module boundaries are enforced by convention and review, not by the runtime |
| Explicit SQL instead of an ORM | Full control of PostgreSQL features (`ON CONFLICT ... WHERE`, `FOR UPDATE SKIP LOCKED`, `tsvector`, trigram indexes) and predictable query plans | More code per repository; column lists are repeated |
| Protocol-based ports | Fast unit tests with fakes; infrastructure is replaceable | Structural typing hides missing implementations until `mypy` or a test runs |
| Synchronous handlers on a thread pool | Straightforward blocking code with psycopg and httpx | Concurrency is bounded by the thread pool and `DB_POOL_MAX` |
| Fail-closed configuration | An insecure deployment does not start | Local environments must use one of the four recognised names |
