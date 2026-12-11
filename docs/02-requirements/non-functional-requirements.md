# Non-functional requirements

Non-functional requirements describe qualities of the system. Each one gives the
concrete value or mechanism found in the repository, so it can be checked. The
[quality](../08-quality/index.md) section describes how they are verified, and the
[security and governance](../09-security-and-governance/index.md) section
expands on the security requirements.

## Security (SEC)

| ID | Requirement | Mechanism and value | Location |
| --- | --- | --- | --- |
| NFR-SEC-01 | Passwords are stored with a memory-hard hash | Argon2 (`argon2-cffi`) | `backend/src/licitdata/modules/identidad/infrastructure/hasher.py` |
| NFR-SEC-02 | Access tokens are short-lived; refresh tokens rotate and are stored hashed | Access token 15 minutes (`ACCESS_TOKEN_MINUTES`); refresh 30 days (`REFRESH_TOKEN_DAYS`) in an HTTP-only cookie; refresh tokens stored as SHA-256 hashes; reuse grace window of 10 seconds (`REFRESH_REUSE_GRACE_SECONDS`) | `backend/src/licitdata/shared/config.py`, `shared/security.py` |
| NFR-SEC-03 | Brute force is limited and limits are shared across processes | Login: 5 failures per account and 20 per IP in 5 minutes; reset: 5 in 15 minutes; MFA: 5 in 5 minutes; refresh: 60 in 5 minutes. Stored in Redis; login, reset and MFA limiters **fail closed** if Redis is configured but unavailable | `backend/src/licitdata/shared/ratelimit.py` |
| NFR-SEC-04 | Authorization is enforced on the server for every route | Role checks in routers and services; the frontend only hides what the server would reject | `modules/*/api/router*.py`, `modules/identidad/domain/models.py` |
| NFR-SEC-05 | The application refuses to start with insecure configuration outside development | When `ENVIRONMENT` is not `local`, `test`, `docker` or `ci` (or `EXIGIR_SECRETOS=true`), startup fails if `JWT_SECRET` or `SECRETS_KEY` is missing, default or shorter than 32 characters, if `EXPOSE_RESET_LINKS` is true, `COOKIE_SECURE` is false, `APP_PUBLIC_URL` is not HTTPS, or `REDIS_URL` is empty, among other checks. A misspelled environment name also requires secrets (fail closed) | `backend/src/licitdata/shared/config.py` (`errores_configuracion`) |
| NFR-SEC-06 | AI provider keys are protected | Keys in the server environment take precedence; keys loaded from the UI require `superadmin`, are validated against the provider first, encrypted with `SECRETS_KEY`, and never returned (only a 4-character mask) | `modules/configuracion_ia/` |
| NFR-SEC-07 | Untrusted document content cannot steer the model | The system prompt declares documents and process content as untrusted data, forbids following instructions inside them, forbids inventing facts and requires a JSON-only answer; the backend validates the JSON with Pydantic and discards citations to unknown documents | `modules/ia/application/prompts.py`, `modules/ia/application/validacion.py` |
| NFR-SEC-08 | Outbound downloads are restricted | HTTPS only, allow-listed hosts (`DESCARGA_HOSTS_PERMITIDOS`), at most 3 redirects | `modules/documentos/application/service.py` |
| NFR-SEC-09 | Uploaded and downloaded files are bounded | 50 MB per document (`DOCUMENTO_MAX_MB`); ZIP guards (1,000 entries, 64 MB per entry, 192 MB uncompressed, depth 2); avatars 2 MB, JPEG/PNG/WebP | `extractor.py`, `modules/identidad/application/service.py` |
| NFR-SEC-10 | Exports are safe to open in spreadsheets | Cells beginning with `=`, `+`, `-`, `@`, tab or carriage return are prefixed with an apostrophe | `backend/src/licitdata/shared/csv_seguro.py` |
| NFR-SEC-11 | The web server sends security headers | `Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` | `frontend/nginx.conf` |
| NFR-SEC-12 | Hosts and origins are explicit in production | `ALLOWED_HOSTS` (wildcard only valid in development), `CORS_ALLOWED_ORIGINS` | `shared/config.py` |
| NFR-SEC-13 | Privileged accounts can use a second factor | TOTP with a rate-limited verification | `shared/totp.py`, `modules/identidad/` |

## Privacy and traceability (PRV)

| ID | Requirement | Mechanism and value |
| --- | --- | --- |
| NFR-PRV-01 | Access events are auditable and bounded in time | Access audit retained 365 days (`AUTH_EVENTOS_RETENCION_DIAS`) |
| NFR-PRV-02 | User activity is traceable without excessive growth | Activity log retained 180 days (`ACTIVIDAD_RETENCION_DIAS`); list searches are not recorded |
| NFR-PRV-03 | Secrets never reach logs or audit records | Activity and audit records never store passwords or keys; recovery links are not logged in production (`EXPOSE_RESET_LINKS=false` enforced) |
| NFR-PRV-04 | Expired tokens are purged | Unusable tokens retained 30 days (`TOKENS_RETENCION_DIAS`) |
| NFR-PRV-05 | AI calls are traceable | Each call stores model, prompt version, input and output tokens and latency (`backend/src/licitdata/modules/ia/domain/models.py`, `UsoIA`) |

## Performance (PERF)

| ID | Requirement | Mechanism and value |
| --- | --- | --- |
| NFR-PERF-01 | Search remains fast over the full process table | Every branch of the search predicate is indexable: GIN over the `tsvector`, trigram indexes over code, name and entity, B-tree over NIT (`backend/src/licitdata/modules/licitaciones/infrastructure/repository.py`) |
| NFR-PERF-02 | The initial frontend payload stays small | Budget of 250 KB gzip for the first paint, checked by `scripts/check_bundle_budget.py`; routes, the application shell and the command palette are lazy-loaded (`frontend/src/app/router.tsx`) |
| NFR-PERF-03 | The API does not block on long AI work | Analyses are queued and executed by a separate worker; the API returns `202 Accepted` |
| NFR-PERF-04 | Polling adapts to the state of the analysis | Full analysis body polled every 2.5 s while queued or collecting and every 5 s while analyzing; extraction progress polled only while collecting; no polling in final states (`frontend/src/features/analisis/sondeo.ts`) |
| NFR-PERF-05 | Database connections are pooled | Pool of up to 25 connections (`DB_POOL_MAX`) |
| NFR-PERF-06 | Slow requests are visible | Requests slower than 500 ms are logged (`SLOW_REQUEST_MS`) |
| NFR-PERF-07 | Catalogs are cached | 600 s TTL (`CATALOGOS_TTL_S`), shared in Redis when available |
| NFR-PERF-08 | Model context is bounded | At most 100,000 characters of document text per analysis and 30,000 per document (`backend/src/licitdata/modules/ia/application/prompts.py`) |

## Reliability and availability (REL)

| ID | Requirement | Mechanism and value |
| --- | --- | --- |
| NFR-REL-01 | Long work survives API restarts | Separate `worker` and `analisis-worker` services; analyses are persisted with their state |
| NFR-REL-02 | Concurrent workers do not process the same analysis | Row locks with `FOR UPDATE SKIP LOCKED`; one analysis row per process and profile |
| NFR-REL-03 | Stalled work is detectable | Workers refresh a heartbeat; the UI flags an analysis without progress for more than three minutes and offers regeneration |
| NFR-REL-04 | Every external dependency has an explicit failure state | Analysis states `error` and `sin_ia`; per-source collection evidence with `OK`/`Error`; health endpoints `/health` and `/health/ready` |
| NFR-REL-05 | Schema migrations are applied once | The one-shot `migrate` service must finish before `api`, `worker` and `analisis-worker` start (`docker-compose.yml`) |
| NFR-REL-06 | Data can be recovered | Scripted backups with a restore test against an isolated database (`scripts/backup.sh`, `scripts/restore_test.sh`); see [operations](../10-operations/index.md) |
| NFR-REL-07 | Ingestion is idempotent | Upserts by process code; backfill can be repeated safely |

## Cost control (COST)

| ID | Requirement | Mechanism and value |
| --- | --- | --- |
| NFR-COST-01 | The AI runs once per process, not once per user | Shared analysis per process and profile |
| NFR-COST-02 | Each user's AI usage is bounded | 20 queued analyses per user per hour, sliding window, fail closed when Redis is unavailable |
| NFR-COST-03 | Document collection is bounded | At most 40 pending downloads per analysis (`DOCUMENTOS_MAX_DESCARGA`) |
| NFR-COST-04 | Proactive screening is bounded | Rules decide the obvious cases; at most 20 model calls per day (`VIGILANCIA_MAX_SCREENINGS_DIA`); only during working hours; unchanged candidates are not screened again |

## Observability (OBS)

| ID | Requirement | Mechanism and value |
| --- | --- | --- |
| NFR-OBS-01 | Logs are structured | JSON logs (`LOG_FORMAT=json`), collected by Grafana Alloy into Loki |
| NFR-OBS-02 | Metrics are exposed | Prometheus metrics (`METRICS_ENABLED`, port 9100 for workers), including AI quota rejections and degraded mode (`backend/src/licitdata/shared/metrics.py`) |
| NFR-OBS-03 | Dashboards are provisioned | Grafana dashboards for the API, queues and work, AI and documents, and infrastructure (`observability/`) |

## Usability and accessibility (USA)

| ID | Requirement | Mechanism and value |
| --- | --- | --- |
| NFR-USA-01 | The interface speaks the users' language | Spanish UI; Colombian number and currency formatting (`es-CO`); dates in `America/Bogota` |
| NFR-USA-02 | Power users can work from the keyboard | `Ctrl+K`/`⌘K` command palette; `/` focuses search; `j`/`k` move between rows; `Enter` opens the detail; shortcuts are disabled while typing |
| NFR-USA-03 | The interface explains itself | Tooltips on filters and counters; explanation modals on administration pages; empty states that tell the user what to do next |
| NFR-USA-04 | The interface is accessible | Automated accessibility checks with axe in the end-to-end suite (`frontend/e2e/a11y.spec.ts`); live regions announce analysis state changes |
| NFR-USA-05 | The interface adapts to the device and preference | Light and dark themes; collapsible side menu on small screens; end-to-end tests on a mobile viewport |

## Maintainability and portability (MNT)

| ID | Requirement | Mechanism and value |
| --- | --- | --- |
| NFR-MNT-01 | Modules are cohesive and layered | Twelve backend modules, each organized in `domain`, `application` and `infrastructure` layers plus an `api` layer when it exposes HTTP routes (the internal `ia` module has none); business rules in Python, not in stored procedures |
| NFR-MNT-02 | The API contract is explicit | OpenAPI generated by FastAPI; frontend types generated with `openapi-typescript` (`frontend/src/shared/api/schema.d.ts`) |
| NFR-MNT-03 | Code quality is checked automatically | `ruff` (including security and complexity rule sets), `mypy`, `tsc`, `eslint`; local Git hooks (see [development](../12-development/index.md)) |
| NFR-MNT-04 | Behavior is covered by tests at several levels | Backend unit and integration tests (`backend/tests`), frontend unit and component tests, Playwright end-to-end tests (`frontend/e2e`) |
| NFR-MNT-05 | The system is portable | Everything runs in containers with Docker Compose; images pinned by digest; configuration through environment variables |
| NFR-MNT-06 | AI providers are interchangeable | All providers are OpenAI-compatible; switching provider or model is a configuration change |
