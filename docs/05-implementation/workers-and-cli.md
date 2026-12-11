# Workers and command-line interface

LicitData separates request handling from long-running work. The HTTP API only
validates requests, reads data and *enqueues* expensive jobs; two worker
processes execute those jobs. A command-line interface exposes the same use
cases for bootstrap and maintenance. All three entry points live in the same
package and share the composition code described in
[Backend structure](backend-structure.md).

## Process model

| Process | Entry point | Compose service (`docker-compose.yml`) | Responsibilities |
| --- | --- | --- | --- |
| API | `uvicorn licitdata.main:app` | `api` | HTTP contract, authentication, reads, enqueuing |
| Ingestion worker | `python -m licitdata.workers.sync_diario` | `worker` | Daily synchronization, queued synchronizations, bidder sync, closing alerts, document indexing, identity and audit retention, opportunity vigilance |
| Analysis worker | `python -m licitdata.workers.analisis` | `analisis-worker` | Consumes the AI analysis queue |
| CLI | `python -m licitdata.cli <command>` | run ad hoc (for example `docker compose exec api ...`) | Bootstrap and manual operations |

```mermaid
flowchart LR
    U[Browser] -->|HTTP| API
    API -->|INSERT estado='pendiente'| Q1[(sincronizaciones)]
    API -->|INSERT/UPDATE estado='pendiente'| Q2[(analisis_presente)]
    W1[worker<br/>sync_diario] -->|FOR UPDATE SKIP LOCKED| Q1
    W2[analisis-worker] -->|FOR UPDATE SKIP LOCKED| Q2
    W1 --> SODA[(datos.gov.co)]
    W2 --> SODA
    W2 --> LLM[[AI provider]]
    W1 --> LLM
    W1 --> TG[[Telegram]]
```

### Why PostgreSQL is the queue

Both queues are ordinary tables (`sincronizaciones` and `analisis_presente`) and
workers claim rows with `UPDATE ... FROM (SELECT ... FOR UPDATE SKIP LOCKED)`.
This choice avoids introducing a message broker for a workload of a few jobs per
hour, keeps the job state queryable by the API (the user interface polls the same
row that the worker updates), and makes job creation transactional with the data
it refers to. `SKIP LOCKED` lets several worker replicas compete safely: a row
locked by one worker is invisible to the others. The cost is polling: workers
check the queue on a fixed interval instead of being notified.

## Ingestion worker (`workers/sync_diario.py`)

The worker runs an infinite loop that wakes up every 60 seconds
(`_INTERVALO_SONDA`). At start-up it configures logging, validates the
configuration, starts its own metrics server and, if synchronization is enabled,
marks any synchronization left `en_curso` by a crashed process as `error`
(`liberar_interrumpidas`). If `VIGILANCIA_ENABLED=true` it also builds the
vigilance service.

Each iteration evaluates three independent schedules, each guarded by its own
`try/except` so that a failure in one never stops the others:

```mermaid
flowchart TD
    A[Wake up every 60 s] --> B{24 h since last retention?}
    B -- yes --> R[depurar_identidad:<br/>auth events, used tokens,<br/>activity log]
    B -- no --> C
    R --> C{SYNC_ENABLED?}
    C -- yes --> D{Queued sync claimed?}
    D -- yes --> E[ejecutar_pendiente]
    D -- no --> F{SYNC_INTERVAL_HOURS elapsed?}
    F -- yes --> G[ejecutar_una_vez]
    F -- no --> H
    E --> H
    G --> H
    C -- no --> H{Vigilance enabled and<br/>VIGILANCIA_INTERVALO_MINUTOS elapsed?}
    H -- yes --> V[screening pass + Telegram dispatch]
    H -- no --> S[sleep]
    V --> S
```

### Daily cycle (`ejecutar_una_vez`)

The daily cycle is the backbone of data freshness. It runs, in order:

1. **Process synchronization** for the window `[today - SYNC_DIAS_ATRAS, today]`
   (default two days) through `IngestaService.sincronizar`, followed by
   participation marking and retention (see [Data ingestion](data-ingestion.md)).
2. **Bidder synchronization** for every open, participated or followed tender
   (`OfertasService.sincronizar_alcance`).
3. **Closing-date alerts** for all active users
   (`NotificacionesService.generar_alertas`, see [Notifications](notifications.md)).
4. **Document indexing** for open tenders
   (`DocumentosService.sincronizar_abiertas`, see
   [Documents and text extraction](documents-and-text-extraction.md)).

A `SincronizacionEnCurso` error (another run holds the unique "in progress"
slot) skips the cycle with a warning. Synchronization counters are exported as
Prometheus metrics (`sincronizacion_resultados_total`,
`sincronizacion_filas_total` by `leidas`/`insertadas`/`actualizadas`/`errores`,
and a duration histogram).

### Queued synchronizations (`ejecutar_pendiente`)

An administrator can request a synchronization from the user interface. The API
endpoint `POST /api/v1/admin/sincronizacion` does not run it: it calls
`IngestaService.encolar`, which inserts a row with state `pendiente` and
answers `202 Accepted`. Only one pending row may exist; enqueuing a new one marks
the previous pending row as `error` with the reason "replaced by a more recent
synchronization". The worker claims the pending row with `reclamar_pendiente()`
(state becomes `en_curso`) and executes it. If the API restarts, the request is
not lost, because it lives in the table.

A queued synchronization takes priority over the daily schedule: the loop only
considers the daily run when there was nothing to claim.

### Retention (`depurar_identidad`)

Once every 24 hours the worker deletes authentication events older than
`AUTH_EVENTOS_RETENCION_DIAS` (365), unusable tokens older than
`TOKENS_RETENCION_DIAS` (30) and activity-log rows older than
`ACTIVIDAD_RETENCION_DIAS` (180).

### Vigilance pass

When enabled, every `VIGILANCIA_INTERVALO_MINUTOS` (default 60) the worker calls
`VigilanciaService.ejecutar()` to screen candidates and then
`VigilanciaService.despachar()` to deliver queued Telegram messages. The pass is
independent of `SYNC_ENABLED`, so vigilance can run on top of data loaded by
another means. Details are in [Opportunity vigilance](opportunity-vigilance.md).

The `--once` flag runs a single iteration and exits, which is useful for manual
runs and tests.

## Analysis worker (`workers/analisis.py`)

The analysis worker consumes the `analisis_presente` queue. At start-up it
validates configuration, starts its metrics server, installs `SIGTERM` and
`SIGINT` handlers that request a graceful stop, builds the shared
`AnalisisService` and calls `reanudar_interrumpidos()`, which returns every
analysis left in `recopilando` or `analizando` to `pendiente` (counted in
`analisis_reanudados_total`).

The loop then calls `procesar_siguiente()` repeatedly. When a job was processed
it immediately tries the next one; when the queue is empty it sleeps three
seconds. Exceptions are logged and never terminate the loop. On exit it closes
the service, the shared SODA clients and the database pool.

The claim query also picks up *stale* jobs, those still in progress whose
`updated_at` is older than five minutes. Combined with the heartbeat that the
service writes every 30 seconds while waiting for the AI provider, this gives
at-least-once execution with protection against double billing. The mechanism is
explained in [AI-assisted analysis](ai-analysis.md).

## Command-line interface (`cli.py`)

`python -m licitdata.cli` is an `argparse` program whose sub-commands reuse the
application services directly. Each command closes the shared HTTP clients and
the connection pool on exit.

| Command | Arguments | Purpose |
| --- | --- | --- |
| `crear-admin` | `--email`, `--nombre`, `--password` (or `LICITDATA_ADMIN_PASSWORD`, or interactive prompt) | Creates the first `superadmin` user after validating the password policy |
| `sincronizar` | `--desde`, `--hasta`, `--limit` | Runs one synchronization window immediately; exit code 1 if the run ends in error |
| `backfill` | `--desde`, `--hasta` (required), `--limit` per month | Historical load by publication date, processed month by month, without retention |
| `retener` | `--meses` (default 24), `--hard` | Applies retention to closed tenders, soft (sets `deleted_at`) or hard (deletes) |
| `marcar-participacion` | none | Marks processes where any configured organisation tax identifier (`EMPRESA_NITS`) appears as bidder |
| `sincronizar-oferentes` | none | Synchronizes bidders for open, participated and followed tenders |
| `documentos-indexar` | `--limite` | Indexes document metadata for open tenders |
| `generar-alertas` | none | Generates today's closing-date notifications |
| `mfa-habilitar` | `--email` | Generates a TOTP secret, stores it encrypted as pending and prints the provisioning URI |
| `mfa-confirmar` | `--email`, `--codigo` | Verifies a TOTP code and enables MFA |
| `mfa-deshabilitar` | `--email` | Disables MFA for a user |

The `backfill` command splits the requested range into calendar months and calls
`IngestaService.rellenar()` for each month. Because upserts are idempotent, an
interrupted backfill can be re-run over the same range safely.

## Failure semantics summary

| Failure | Behaviour |
| --- | --- |
| Worker crashes during a synchronization | Next start marks the run as `error`; a run stuck `en_curso` for more than two hours is also closed when a new run starts |
| Worker crashes during an analysis | Next start returns it to `pendiente`; another replica may also reclaim it after five minutes without heartbeat |
| SODA returns 429 or 5xx | Exponential back-off up to four retries, honouring `Retry-After` capped at 60 seconds |
| One sub-step of the daily cycle fails | Logged; the loop continues with the next schedule |
| Configuration is insecure for the environment | Process refuses to start |
