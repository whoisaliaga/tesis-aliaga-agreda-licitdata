# Quality Attributes and Cross-Cutting Concerns

This page explains how the architecture addresses the main quality attributes, which
mechanisms implement each one, and which limitations remain. It is the architectural
counterpart of the non-functional requirements in
[Requirements](../02-requirements/index.md) and of the evidence collected in
[Quality](../08-quality/index.md).

## Summary

| Attribute | Main mechanisms | Where |
|---|---|---|
| Security | Short-lived JWT, rotating `HttpOnly` refresh cookie, Argon2id, TOTP, rate limits, least-privilege DB role, encrypted secrets, host allowlist, fail-closed production config | `modules/identidad`, `shared/security.py`, `shared/ratelimit.py`, `shared/config.py`, `scripts/init_db_role.sql` |
| Reliability and recoverability | Job state in PostgreSQL, resume on restart, stalled-job reclaim, health checks, restart policies, backups | `workers/`, `docker-compose*.yml`, `scripts/backup.sh` |
| Correctness under concurrency | Partial unique indexes, `ON CONFLICT` upserts, `FOR UPDATE SKIP LOCKED`, atomic token revocation | Repositories in `modules/*/infrastructure` |
| Cost control | Per-user analysis quota, rule-first vigilance, daily AI cap, bounded retries, context budget | `shared/ratelimit.py`, `modules/vigilancia`, `modules/ia` |
| Explainability and auditability | Collection evidence, citation checks, stored telemetry, rule reasons, review history, activity log | `modules/analisis`, `modules/vigilancia`, `modules/auditoria` |
| Observability | Prometheus metrics per process, state gauges from the database, structured JSON logs, Grafana dashboards | `shared/metrics.py`, `shared/logging.py`, `observability/` |
| Performance | Measured indexes, conditional upserts, shared HTTP clients, connection pool sizing, lazy-loaded frontend routes, bundle budgets | `backend/migrations/versions/`, `shared/db.py`, `scripts/check_*budget.py` |
| Maintainability | Modular monolith with layered verticals, ports and fakes, generated contract, linters and type checkers | `backend/src/licitdata`, `backend/tests`, `Makefile` |

## Security

Security is treated in depth in
[Security and governance](../09-security-and-governance/index.md). Architecturally, the
following decisions matter:

- **Fail-closed configuration.** `shared/config.py::errores_configuracion` classifies
  every environment other than `local`, `test`, `docker` and `ci` as requiring secrets
  (a misspelled environment name is therefore treated as production). In those
  environments the API and workers refuse to start when `JWT_SECRET` or `SECRETS_KEY`
  are missing, shorter than 32 characters or equal to the published development
  defaults; when `COOKIE_SECURE` is false; when `APP_PUBLIC_URL` uses `http://`; when
  `REDIS_URL` is empty; when the S3 credentials are the development defaults; when
  `ALLOWED_HOSTS` is `*`; or when `EXPOSE_RESET_LINKS` is true.
- **Reduced surface in production.** `/docs`, `/redoc` and `/openapi.json` and the
  `X-Process-Time-Ms` header are published only in local environments; the production
  Compose overlay publishes only the HTTP/HTTPS ports of `web`.
- **Secrets at rest.** AI API keys loaded from the interface and TOTP secrets are
  encrypted with Fernet using a key derived by HKDF-SHA256 from `SECRETS_KEY` (falling
  back to `JWT_SECRET`) with a dedicated domain separator, so the JWT signing key and the
  encryption key never coincide (`shared/secrets.py`).
- **Untrusted input.** Documents are downloaded only over HTTPS from allowlisted hosts,
  with re-validated redirects and size caps; ZIP files are bounded in entries, size,
  text and depth; the AI system prompt declares documents untrusted; CSV exports
  neutralise formula prefixes; validation errors never echo the raw input.
- **Log hygiene.** `shared/logging.py` redacts bearer tokens and `token=`, `api_key=`,
  `password=`, `secret=`, `authorization=` and `cookie=` values before logs leave the
  process.
- **Least privilege.** The application connects as `licitdata_app` (CRUD only); the
  schema owner is used only by the migration job.

## Reliability and recoverability

| Failure | Architectural response |
|---|---|
| API process restarts | No job runs in the API process except short background tasks; analyses and synchronizations stay queued in PostgreSQL |
| Analysis worker crashes | On start it resets `recopilando`/`analizando` rows to `pendiente`; another worker reclaims a job after five minutes without heartbeat |
| Ingestion worker crashes | On start it closes `en_curso` synchronizations as `error`; runs older than two hours are closed when a new run starts |
| External source slow or rate-limited | Bounded retries with backoff and a 60-second ceiling; failures recorded as evidence or as run errors |
| AI provider unavailable | Two bounded retries, then `error`; collected inputs are preserved; vigilance postpones the grey band |
| Missing AI credentials | Analyses end in `sin_ia` with the context stored |
| Redis unavailable | Catalogue cache disabled; security limiters fail closed; the analysis quota answers `503` |
| Data loss | Daily backups of PostgreSQL and MinIO with restore verification (see [Operations](../10-operations/index.md)) |

Long-running services use `restart: unless-stopped` (one-shot jobs such as `db-init`
and `migrate` use `restart: "no"`), and the database, storage and cache expose health
checks used by Compose dependencies.

## Correctness under concurrency

The platform runs several processes that may act on the same rows. Instead of
application-level locks it relies on PostgreSQL guarantees:

| Invariant | Mechanism |
|---|---|
| One synchronization running, one waiting | Partial unique indexes on `sincronizaciones(estado)` for `en_curso` and `pendiente` |
| One analysis per process | Unique constraint `(licitacion_id, perfil)` and conditional upsert |
| A queued job is executed by one worker | `FOR UPDATE SKIP LOCKED` in the claim queries |
| A refresh token is rotated once | Atomic "revoke if active" update |
| A reset token is consumed once | Atomic consumption in `restablecer_password` |
| An alert is sent once per process and channel | Unique `(licitacion_id, canal, tipo)` in `vigilancia_envios` |
| A close-date alert is created once per user, process, offset and date | Unique `ux_alerta_enviada` |
| A screening is paid once per process state | Unique `(licitacion_id, input_hash)` in `vigilancia_screenings` |

## Cost control

AI calls are the only variable operating cost driven by user behaviour. The architecture
limits them at several levels:

1. **Per user:** 20 analysis requests per hour (sliding window, refunded when no work
   is created).
2. **Per process:** one shared analysis; requests for an analysis already in progress or
   finished are reused.
3. **Per call:** 60-second timeout, at most two HTTP retries and one JSON repair.
4. **Per prompt:** 100,000 characters of document text (30,000 per document).
5. **Vigilance:** rules decide the low and high bands; the grey band is capped per day.

## Explainability and auditability

LicitData is designed so that a reviewer can reconstruct why something happened:

- Each analysis stores the evidence of every source query, the context sent to the
  model, the model name, prompt version, token counts, latency and validation warnings.
- Citations to unknown documents are removed and reported.
- Human reviews and answers to the entity's questions are versioned.
- Vigilance decisions store their origin (`reglas` or the model) and their reasons.
- `auth_eventos` records authentication events; `actividad` records a curated list of
  user actions (opening a process, exporting, requesting or reviewing an analysis,
  administering users, changing AI configuration or criteria).

## Observability

- **Metrics.** Each process exposes `/metrics` on an internal port (API 9100, ingestion
  worker 9101, analysis worker 9102). Event metrics (counters and histograms) are
  incremented by the code; state gauges (queue size, age of the oldest queued analysis,
  queued synchronizations, age of the last successful synchronization) are read from
  PostgreSQL at scrape time by a collector that degrades without breaking the scrape.
  No label depends on data values (no user, email, NIT or process code); HTTP routes
  are aggregated by template.
- **Recording rules** in `observability/prometheus/rules.yml` precompute rates and
  percentiles for the four provisioned dashboards (API, queues, AI and documents,
  infrastructure). There are no alerting rules: the observability layer is for
  reporting.
- **Logs.** JSON logs by default (`LOG_FORMAT`), collected by Alloy and stored in Loki.
- **Database.** `pg_stat_statements` and a 500 ms slow-query log.

The rationale is in
[ADR-0011](../04-design-decisions/adr-0011-self-hosted-metrics.md); operating the
stack is described in [Operations](../10-operations/index.md).

## Performance

- The opportunity list is served by partial B-tree indexes, a GIN full-text index, GIN
  trigram indexes over accent-folded names and entities, and indexes added for the
  observed query plans (see [Data model](../06-data/data-model.md)).
- Ingestion rewrites only rows whose content changed, which keeps write-ahead log volume
  and index maintenance proportional to real changes.
- HTTP clients for SODA and the MinIO client are created once per process.
- The connection pool defaults to 25 connections (`DB_POOL_MAX`) to match the request
  thread pool.
- The frontend lazy-loads every page and enforces bundle-size budgets.

## Scalability

The current deployment targets a single host. The architecture allows limited
horizontal scaling:

- Additional `analisis-worker` replicas can run in parallel thanks to `SKIP LOCKED`.
- Several API replicas are possible when `REDIS_URL` is set (shared limits and quota);
  Prometheus metrics would then need multiprocess mode.
- The ingestion worker is designed as a singleton; a second instance is safe (the
  partial unique index rejects a second run) but brings no benefit.

## Known limitations

- Access tokens cannot be revoked before their 15-minute expiry.
- Freshness is bounded by the publication cadence of `datos.gov.co` and of the yearly
  document archives.
- Business-area classification and vigilance scoring are lexical heuristics.
- The AI output is non-deterministic: two runs on the same evidence may differ, which is
  why human review is mandatory and inputs, prompt version and model are stored.
- There is no alerting on metrics; operators must look at the dashboards.
- The platform serves a single company; multi-tenancy would require schema changes.
