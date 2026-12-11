# Performance

This page describes how the performance of LicitData is bounded and measured: frontend
payload budgets, performance-oriented automated tests, the load-baseline tool for the
search endpoint, the cost structure of that endpoint, and the questions that remain open.

The project has no agreed target for concurrent users or response time. The verification
therefore does two things: it prevents regressions (budgets and tests with fixed
ceilings), and it produces reproducible measurements (the load baseline) that a target can
later be compared against.

## Frontend payload budgets

The application is used daily by analysts, often over corporate networks, so the amount of
JavaScript and CSS downloaded matters more than raw backend latency for the perceived speed
of the first screen.

| Budget | Ceiling | What is measured | Check |
| --- | --- | --- | --- |
| Initial payload | 256,000 bytes gzip | Entry script, modules preloaded by `index.html`, stylesheet | `make bundle-budget` (`scripts/check_bundle_budget.py`) |
| Lazy chunks, total | 614,400 bytes (600 KB) gzip | Every JavaScript chunk in `frontend/dist/assets` | `make lazy-route-budget` (`scripts/check_lazy_route_budget.py`) |
| Largest single chunk | 153,600 bytes (150 KB) gzip | The heaviest chunk (React and Ant Design core) | `make lazy-route-budget` |

Techniques that keep the build inside these budgets:

- **Route-level code splitting.** Pages are loaded lazily, so the first paint downloads only
  the application shell; the authenticated shell and the command palette load with the
  session or on first use.
- **Explicit vendor groups** in `frontend/vite.config.ts`: `vendor-react` (React, React DOM,
  React Router), `vendor-query` (TanStack Query) and `vendor-antd`. The Ant Design group
  captures only the modules needed by the initial screen (`$initial`); components used only
  by lazy routes stay in those routes' chunks. Groups include their dependencies
  recursively to avoid circular chunk references that break start-up.
- **A fixed build target** (`es2022`), which also makes size measurements comparable between
  builds.
- **A per-chunk warning** at 450 KB uncompressed (`chunkSizeWarningLimit`).

The ceilings leave headroom above the measured build: a normal feature passes, a
regression fails. When a chunk must grow, the ceiling is raised in the script with a written
reason. Both scripts print the sizes they measure.

## Performance-oriented automated tests

| Test | What it pins |
| --- | --- |
| `backend/tests/test_rendimiento.py` | The SQL shape of the listing and search queries, the number of statements that reach the database in batched operations, that clients such as the SODA client, the settings object and the storage client are singletons, and payload sizes. Uses spy cursors that record every statement |
| `backend/tests/test_indices_integration.py` | The performance indexes exist in the migrated database: `ix_lic_codigo_trgm` (a trigram GIN index on the process code), `ix_lic_nit_entidad`, `ix_lic_fecha_ultima_publicacion`, `ix_documentos_lic_estado`, `ix_notificaciones_usuario_created` |
| `backend/tests/test_ratelimit_redis.py` | The regeneration quota is atomic under concurrency and expires correctly against a real Redis |
| `frontend/e2e/datos-masivos.spec.ts` | The opportunity list stays usable with large result sets |
| `backend/tests/test_lazy_route_budget.py` | The lazy-route budget fails without a build and passes within budget |

## Load baseline of the search endpoint

`scripts/load_baseline.py` (`make load-baseline`) measures `GET /api/v1/licitaciones` with
a search term against a running stack.

```bash
LICITDATA_LOAD_EMAIL=qa-admin@licitdata.test LICITDATA_LOAD_PASSWORD='<QA password>' \
  make load-baseline ARGS="--requests 200 --concurrency 10"
```

| Option | Default | Environment variable |
| --- | --- | --- |
| `--url` | `http://127.0.0.1:5099` | `LICITDATA_LOAD_URL` |
| `--email` | none | `LICITDATA_LOAD_EMAIL` |
| Password | none (environment only) | `LICITDATA_LOAD_PASSWORD` |
| `--search` | `con` | `LICITDATA_LOAD_SEARCH` |
| `--requests` | 200 | |
| `--concurrency` | 10 | |
| `--page-size` | 20 | |

The tool logs in once, sends the requests from a thread pool, and prints duration,
throughput, error count by status code, and latency at p50, p95, p99 and maximum. It only
reads data. It has no default credential and accepts the password only from the
environment, because a command-line argument is visible to every user of the host in the
process list; both behaviours are pinned by `backend/tests/test_scripts_operacion.py`.

The output ends with the reminder that the result is a baseline, not a verdict: without an
agreed target, a number cannot pass or fail, but the same command before and after a
change shows whether the change helped.

## How the search query is built

The search path in `backend/src/licitdata/modules/licitaciones/infrastructure/repository.py`
is the most expensive read in the system, and its design illustrates the trade-off between
relevance and cost.

```mermaid
sequenceDiagram
    participant API as API (listar)
    participant PG as PostgreSQL
    API->>PG: SET LOCAL pg_trgm.similarity_threshold = 0.5
    API->>PG: SELECT count(*) ... WHERE filters (no follow join unless filtered by follow)
    API->>PG: SELECT l.id ... WHERE filters ORDER BY relevance, column LIMIT n OFFSET m
    API->>PG: SELECT summary columns ... WHERE l.id = ANY(ids) ORDER BY relevance, column
    PG-->>API: one page of rows
```

Design decisions visible in the code:

- **Two relevance signals.** The rank combines PostgreSQL full-text ranking
  (`ts_rank_cd` over a Spanish `search_vector` with `websearch_to_tsquery`) and trigram
  `similarity` between the unaccented name and the unaccented term. Full text handles
  words and stems; trigrams tolerate typos and partial words; unaccenting makes the search
  insensitive to accents.
- **Indexable similarity threshold.** The predicate `similarity(...) > 0.5` cannot use the
  trigram index, but the `%` operator can, and it applies the session threshold. The query
  therefore sets `pg_trgm.similarity_threshold = 0.5` with `SET LOCAL` and keeps the explicit
  predicate as a guarantee. The threshold of 0.5 rather than the default 0.3 narrows the
  candidate set considerably.
- **Order identifiers first, fetch rows second.** The page is ordered on a narrow list of
  identifiers, and only the rows of the page are fetched with the full projection. Ordering
  every matching row with about thirty columns would cost more than the rest of the query.
- **Joins only when needed.** The count and the identifier list omit the join with
  followed opportunities unless the "only followed" filter uses it, and the count does not
  join the state catalogue.
- **Streaming export without holding connections.** The CSV export reads the ordered
  identifiers once with a server-side cursor (a stable snapshot), then fetches pages of 500
  rows, each with its own pooled connection, so a slow client never holds a database
  connection while it consumes the stream.

### Where the remaining cost is

The dominant cost of a search is scoring the candidate set: `ts_rank_cd` and `similarity`
are evaluated for every row that matches the term. The cost is therefore proportional to how
many rows a term matches: a rare term answers quickly, a common short term (the default
baseline term `con`) is the worst case. The last reference measurement recorded in the
project, on the QA stack with a local data set of about 17,000 opportunities and 163,000
documents, showed a single search request of about 270 ms (about 250 ms inside PostgreSQL),
with the two relevance functions accounting for most of that time, and a p95 of several
seconds at concurrency 10, where the host saturates on that shared scoring cost. A listing
without a search term answered in a few milliseconds. These figures depend on the hardware
and the data volume and must be re-measured with the command above.

Making search substantially cheaper means changing what "most relevant" means: scoring
fewer candidates, dropping one of the two signals, or precomputing a materialised search
column. Each option changes the order users see, so it is a product decision rather than a
defect, and it needs its own migration, measurement and review.

## Other performance mechanisms

- **Connection pooling.** The backend uses one psycopg `ConnectionPool`, opened lazily on
  first use, with configurable minimum and maximum sizes (`db_pool_min`, `db_pool_max` in
  `shared/config.py`).
- **Asynchronous heavy work.** Analyses are queued by the API and executed by
  `analisis-worker`; synchronisation and vigilance run in `worker`. Requests never wait for
  document extraction or an AI call.
- **Bounded AI calls.** The AI client has a 60-second timeout, two HTTP retries and one JSON
  repair attempt (`modules/ia/infrastructure/cliente.py`).
- **Caching.** Catalogues are cached (`shared/cache.py`, optionally backed by Redis).
- **Observability.** Grafana dashboards record API latency, queue depth, AI usage and host
  metrics; they are the source of real-world measurements once the system is in use (see
  [Operations](../10-operations/index.md)).

## Open questions

1. The expected number of concurrent users and the response-time target for search.
2. The expected number of analyses per day, which depends on AI provider rate limits.
3. A load test of the search and analysis endpoints against a production-sized data set,
   using the baseline above as the reference point.

Until these are agreed, the project does not run load, stress or soak tests; see
[Limitations](limitations.md).
