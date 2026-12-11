# ADR-0005: Idempotent SECOP Ingestion

- **Status:** Accepted
- **Scope:** Synchronization with `datos.gov.co`

## Context

The SECOP II processes dataset (`p6dx-8zbt`) is large and changes continuously: new
processes are published and existing ones change state, close date and counters. The
SODA API is rate-limited and occasionally slow or failing. Synchronizations can be
started by a schedule, by an administrator or by an operator, and a process can crash in
the middle of a run. Re-running a window must never duplicate data.

## Decision

1. **SODA client with keyset pagination** on the Socrata row id (`$order=:id`,
   `:id > last`) instead of `$offset`, so concurrent changes in the dataset do not cause
   duplicates or gaps.
2. **Two phases per run:** processes updated in the window (by
   `fecha_de_ultima_publicaci`) and a sweep of processes with a future close date that
   are not cancelled. A per-run fingerprint avoids writing the same content twice.
3. **Mapping in Python** (`ingesta/application/mapper.py`), with SECOP state and
   modality catalogues in the domain (`ingesta/domain/catalogos_secop.py`),
   departments resolved by normalised name, dates interpreted in `America/Bogota`,
   placeholders converted to `NULL`, and the raw row kept in `datos_origen`.
4. **Idempotent conditional upsert** by `codigo_externo`: a row is rewritten only when
   at least one column differs (`IS DISTINCT FROM`), and soft-deleted rows are restored.
5. **Mutual exclusion in the database:** a partial unique index allows only one run in
   `en_curso` and another only one in `pendiente`; a second start returns
   `409 sync_in_progress`. Runs stuck for more than two hours, or left running by a
   crashed worker, are closed as `error`.
6. **Traceability:** every run is a row in `sincronizaciones` with window, timestamps,
   counters (read, inserted, updated, errors), state and message.
7. **Three triggers over the same use case:** the worker's daily cycle, the
   administrator's queued request and the CLI.
8. **Bounded retries** for `429` and `5xx` with exponential backoff, honouring
   `Retry-After` with a 60-second ceiling.

## Alternatives considered

| Alternative | Why it is not used |
|---|---|
| `$offset` pagination | Rows shifting during a long read produce duplicates and gaps |
| Full reload of the dataset every day | Millions of rows, rate limits and needless writes |
| Unconditional upsert | Rewrites every row, moves `updated_at` (destroying its value as a watermark) and inflates WAL and index maintenance |
| Application-level locks | Lost on crash; the partial unique index is enforced by PostgreSQL itself |

## Consequences

**Positive**

- Re-running a window is safe and updates only what changed.
- `updated_at` reflects real changes, which analysis staleness and vigilance
  fingerprints rely on.
- Progress and errors are queryable without reading container logs.

**Negative**

- Processes that disappear from the source are not deleted by ingestion; retention is a
  separate step (see [ADR-0006](adr-0006-open-opportunities-and-on-demand-documents.md)).
- Freshness depends on the source's update column and publication cadence.

## Implementation references

- `backend/src/licitdata/modules/ingesta/`
- `backend/src/licitdata/workers/sync_diario.py`
- [Data sources](../06-data/index.md)
