# Flow: SECOP Ingestion

Ingestion keeps the local opportunity read model (`licitaciones`) synchronized with the
SECOP II processes dataset published on `datos.gov.co`. It runs in the `worker`
container, never inside the API process. The rationale is in
[ADR-0005](../04-design-decisions/adr-0005-idempotent-ingestion.md) and
[ADR-0006](../04-design-decisions/adr-0006-open-opportunities-and-on-demand-documents.md);
the source datasets are described in [Data sources](../06-data/data-sources.md).

Code: `backend/src/licitdata/workers/sync_diario.py`,
`backend/src/licitdata/modules/ingesta/` (`application/service.py`,
`application/mapper.py`, `application/clasificador.py`, `infrastructure/soda.py`,
`infrastructure/repository.py`).

## Triggers

| Trigger | Entry point | Window |
|---|---|---|
| Daily cycle | `worker` loop, every `SYNC_INTERVAL_HOURS` (24 h) | Updated in the last `SYNC_DIAS_ATRAS` days (2) plus a sweep of processes with a future close date |
| Queued by an administrator | `POST /api/v1/admin/sincronizacion` -> row `pendiente`; the worker polls every 60 s | `desde`/`hasta` from the request (defaults as above) |
| Operator CLI | `python -m licitdata.cli sincronizar --desde --hasta [--limit]` | Explicit update window |
| Historical load | `python -m licitdata.cli backfill --desde --hasta` | By publication date, month by month, without retention |

`SYNC_ENABLED=false` disables the synchronization part of the worker while leaving the
vigilance loop available.

## Worker loop

```mermaid
flowchart TD
    start([worker start]) --> rel[Close runs left en_curso as error]
    rel --> loop{every 60 s}
    loop --> ret{24 h since last retention?}
    ret -- yes --> idr[Identity and activity retention]
    ret -- no --> q
    idr --> q{pending run in queue?}
    q -- yes --> claim[Claim with FOR UPDATE SKIP LOCKED<br/>and execute it]
    q -- no --> daily{daily interval elapsed?}
    daily -- yes --> cycle[Daily cycle]
    daily -- no --> vig
    claim --> vig{vigilance enabled<br/>and interval elapsed?}
    cycle --> vig
    vig -- yes --> pass[Vigilance pass + Telegram dispatch]
    vig -- no --> loop
    pass --> loop
```

The daily cycle performs, in order:

1. Process synchronization (described below).
2. Bidder refresh for open, participated and followed processes
   (`OfertasService.sincronizar_alcance`).
3. Close-date alert generation (`NotificacionesService.generar_alertas`).
4. Document indexing of open processes from the archive datasets
   (`DocumentosService.sincronizar_abiertas`); see
   [Documents and text extraction](flow-documents.md).

Each step logs its counters; a failing step is logged and retried in the next cycle.

## Synchronization run

```mermaid
sequenceDiagram
    participant W as worker
    participant S as datos.gov.co (SODA)
    participant D as PostgreSQL

    W->>D: INSERT sincronizaciones (en_curso) — unique partial index guarantees one
    loop phase 1: updated in window (fecha_de_ultima_publicaci)
        W->>S: GET /p6dx-8zbt.json $where ... $order=:id $limit=1000
        S-->>W: page
        W->>W: map rows, classify business areas, fingerprint
        W->>D: upsert changed rows by codigo_externo
    end
    loop phase 2: open processes (fecha_de_recepcion_de >= today, not cancelled)
        W->>S: GET page (keyset on :id)
        W->>D: upsert changed rows
    end
    W->>S: GET /hgi6-6wh3.json nit_proveedor IN (company NITs)
    W->>D: mark participamos = true
    W->>D: apply retention (soft delete)
    W->>D: UPDATE sincronizaciones SET estado = ok/error, counters
```

### Reading the source

- `SodaClient` paginates with a **keyset cursor** on the Socrata row identifier
  (`$order=:id` and `:id > last`), not with `$offset`, so rows inserted or updated while
  the run is reading do not cause duplicates or gaps.
- Page size is `SODA_PAGE_SIZE` (1000); the HTTP timeout is `SODA_TIMEOUT` (90 s).
- `SECOP_APP_TOKEN`, when set, is sent as `X-App-Token` to obtain higher rate limits.
- Responses `429` and `5xx` are retried up to four times with exponential backoff
  (2 s doubling to 60 s), honouring `Retry-After` but never sleeping more than 60 s.
- HTTP connections are shared per process and closed when the process ends.

### Transforming rows

`application/mapper.py::mapear_proceso` converts one SODA row into a `Proceso`:

- Placeholders such as `""`, `"No Definido"` and `"No aplica"` become `NULL`.
- Dates without a time zone are interpreted in `America/Bogota`.
- `estado_resumen` and `modalidad_de_contratacion` are mapped to the master catalogues
  (`ingesta/domain/catalogos_secop.py`); unknown values map to `106 No Definido` and
  `ND`.
- Departments are resolved by normalised name; currencies other than `COP` and `USD`
  fall back to `COP`; zero amounts become `NULL`.
- The raw row is kept in `datos_origen` (JSONB) for traceability.
- Business areas are assigned by `ClasificadorAreas`: an area matches when all tokens
  of one of its keywords appear in the name, description or entity of the process.

A row that cannot be mapped (for example without `id_del_proceso`) is discarded,
counted in `errores` and logged; it does not abort the run.

### Writing idempotently

- Processes appearing in both phases are written once unless their content differs; a
  BLAKE2b fingerprint of the mapped process detects this within a run.
- The upsert (`ON CONFLICT (codigo_externo) DO UPDATE ... WHERE ... IS DISTINCT FROM
  ...`) rewrites a row only when a column actually changed. Unchanged rows keep their
  `updated_at`, which makes `updated_at` a meaningful watermark for analysis staleness
  and vigilance fingerprints, and avoids rewriting the full-text index needlessly.
- A soft-deleted process that appears again is restored (`deleted_at = NULL`).
- Re-running the same window produces the same database state.

### Participation and retention

- After the upserts the run queries the bidders dataset for the configured company NITs
  (`EMPRESA_NITS`) and sets `participamos = true` on the matching processes.
- Retention (`RETENCION_MESES`, 24) soft-deletes processes that are not participated,
  not followed by any user, and either closed more than 24 months ago or without a
  close date in a final state (`105`, `106`) and not updated for 24 months. The CLI
  `retener --hard` deletes them physically.
- Both steps are wrapped so that their failure is logged without failing the run.

## Concurrency and queue rules

| Rule | Mechanism |
|---|---|
| At most one run executing | Partial unique index `ux_sincronizacion_en_curso` on `estado WHERE estado = 'en_curso'`; a second start raises `SincronizacionEnCurso` (`409 sync_in_progress`) |
| At most one run waiting | Partial unique index `ux_sincronizacion_pendiente`; enqueuing a new run first closes the previous pending one as `error` with the message "Reemplazada por una sincronización más reciente" |
| Two workers never take the same run | `UPDATE ... FROM (SELECT ... FOR UPDATE SKIP LOCKED)` in `reclamar_pendiente` |
| Crashed runs do not block forever | On worker start every `en_curso` run is closed as `error`; when a new run starts, any `en_curso` run older than two hours is closed as `error` |
| API restarts do not interrupt ingestion | The API only inserts the `pendiente` row and answers `202` |

The states of `sincronizaciones.estado` are `pendiente`, `en_curso`, `ok` and `error`.
Each run records its window, start and end, rows read, inserted, updated, errors and a
message. `GET /api/v1/admin/sincronizacion` lists the history and
`GET /api/v1/sincronizacion/ultima` returns the end time of the last successful run to
every user.

## Observability

The worker publishes `sincronizacion_resultados_total{resultado}`,
`sincronizacion_filas_total{tipo}`, the histogram `sincronizacion_duracion_segundos`
and `datos_gov_respuestas_total{estado}`. The API's state collector exposes
`sincronizacion_en_cola` and `sincronizacion_ultima_ok_edad_segundos`, read from
PostgreSQL at scrape time.

## Limitations

- The source is a periodically refreshed open dataset; the platform can only be as
  fresh as `datos.gov.co`.
- The update window relies on the source's `fecha_de_ultima_publicaci`; a change that
  the source does not reflect in that column is picked up only by the open-process
  sweep or by a wider manual window.
- Business-area classification is a keyword heuristic, not a semantic classifier.
