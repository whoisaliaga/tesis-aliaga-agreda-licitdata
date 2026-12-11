# ADR-0007: Database-Backed Work Queues and Dedicated Workers

- **Status:** Accepted
- **Scope:** Execution of long-running work

## Context

Two kinds of work take minutes rather than milliseconds: a SECOP synchronization and an
AI analysis (document download, OCR and a provider call of up to a minute). Running
them inside the API process ties them to request lifetimes and to API restarts, and an
OCR-heavy analysis can exhaust the API's memory. The platform runs on one host and the
team wants to avoid operating an additional message broker.

## Decision

1. **Jobs are rows in PostgreSQL.** An analysis is a row in `analisis_presente`; a
   synchronization is a row in `sincronizaciones`. Their `estado` column is the queue.
2. **The API only enqueues** (inserting or resetting the row) and answers `202`.
3. **Dedicated workers claim jobs** with
   `UPDATE ... FROM (SELECT ... FOR UPDATE SKIP LOCKED LIMIT 1)`, so concurrent workers
   never take the same job:
   - `analisis-worker` (`licitdata.workers.analisis`) polls every 3 seconds;
   - `worker` (`licitdata.workers.sync_diario`) polls every 60 seconds and also runs the
     scheduled daily cycle, retention and vigilance.
4. **Crash recovery is explicit.** On start, the analysis worker returns in-progress
   analyses to `pendiente`; the ingestion worker closes in-progress runs as `error`.
   A stalled analysis (no update for five minutes) can be reclaimed; a heartbeat every
   30 seconds during the AI call prevents false reclaims.
5. **Uniqueness is enforced by the schema:** one analysis per `(licitacion_id, perfil)`;
   one synchronization `en_curso` and one `pendiente` through partial unique indexes.
6. **Queue state is observable** from the database: the API exposes
   `analisis_en_cola`, `analisis_edad_mas_viejo_segundos`, `sincronizacion_en_cola`
   and `sincronizacion_ultima_ok_edad_segundos` at scrape time.
7. Separate containers give each role its own memory limit (API 768 MiB, ingestion
   worker 768 MiB, analysis worker 1536 MiB in the base Compose file).

## Alternatives considered

| Alternative | Why it is not used |
|---|---|
| FastAPI background tasks for analyses | Lost on API restart; competes with request handling for memory and CPU |
| Celery/RQ with Redis or RabbitMQ | An extra stateful component and failure mode; job state would live outside the database that holds the rest of the domain |
| Cron jobs calling the API | Couples scheduling to HTTP and still runs work in the API process |

## Consequences

**Positive**

- API restarts never interrupt analyses or synchronizations.
- Job state, results and history are in the same transactional store as the domain.
- Additional analysis workers can be added without code changes.

**Negative**

- Polling adds latency of up to the polling interval before a job starts.
- Throughput is suitable for tens of concurrent jobs, not for high-volume streaming.
- Short background tasks (single-process document download and post-upload extraction)
  still run in the API process.

## Implementation references

- `backend/src/licitdata/workers/analisis.py`, `workers/sync_diario.py`
- `backend/src/licitdata/modules/analisis/infrastructure/repository.py` (`preparar`, `reclamar_siguiente`)
- `backend/src/licitdata/modules/ingesta/infrastructure/repository.py` (`encolar`, `reclamar_pendiente`)
- `backend/src/licitdata/shared/metrics.py` (state collector)
