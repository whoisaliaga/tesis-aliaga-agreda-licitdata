# Data ingestion

LicitData builds its own copy of the Colombian public-procurement data so that
search, analysis and vigilance do not depend on the availability or latency of
the public portal. This page describes how the `ingesta` and `ofertas` modules
obtain, clean and store that data.

## Data source

All data comes from the Socrata Open Data API (SODA) of `datos.gov.co`, the
Colombian open-data portal. The base URL is configured with `SECOP_BASE_URL`
(default `https://www.datos.gov.co/resource`). The platform does not scrape web
pages.

| Dataset identifier | Content | Used by |
| --- | --- | --- |
| `p6dx-8zbt` | SECOP II procurement processes | `ingesta` (processes), `documentos` (portfolio lookup) |
| `hgi6-6wh3` | SECOP II bidders per process | `ingesta` (participation), `ofertas` (bidders) |
| `dmgg-8hin`, `nbae-kzan`, `3skv-9na7`, `kgcd-kt7i`, `f8va-cf4m` | SECOP II file index, split by year | `documentos` (see [Documents and text extraction](documents-and-text-extraction.md)) |

An application token (`SECOP_APP_TOKEN`) is optional; when present it is sent as
the `X-App-Token` header, which raises the provider's rate limits.

## SODA client (`modules/ingesta/infrastructure/soda.py`)

`SodaClient` wraps httpx and implements the source ports used by several
modules.

### Shared connections

HTTP connections are pooled per process. `cliente_compartido(base_url, token,
timeout)` returns one `httpx.Client` per distinct key from a registry protected
by a `threading.Lock`, because worker threads query SODA concurrently. Each
`SodaClient` keeps a reference and transparently reopens a client if the shared
one was closed. `close()` on a `SodaClient` only drops its reference; the shared
clients are closed once, by `cerrar_clientes()`, when the process shuts down.

### Resilient requests

`_get()` retries on HTTP 429 and any 5xx response, up to four retries, with
exponential back-off starting at two seconds. When the server sends
`Retry-After`, that value is used but capped at 60 seconds so that a hostile or
erroneous header cannot put the worker to sleep for hours. Every response status
increments `datos_gov_respuestas_total`.

### Keyset pagination

Large result sets are paged by the Socrata system column `:id` rather than by
offset:

```text
$where = (<filter>) AND :id > '<last id>'
$order = :id
$limit = SODA_PAGE_SIZE   (default 1000)
```

`_iterar_where()` yields one page (a list of rows) at a time and stops when a
page is shorter than the page size or an optional row limit is reached. Keyset
pagination keeps every request equally cheap and is stable while the dataset is
being updated, which offset pagination is not. All literal values are escaped by
doubling single quotes (`_escapar`).

### Query shapes

| Method | Filter | Purpose |
| --- | --- | --- |
| `iterar(desde, hasta)` | `fecha_de_publicacion_del` between the dates | Backfill by publication date |
| `iterar_actualizados(desde, hasta)` | `fecha_de_ultima_publicaci` between the dates | Daily window: anything updated recently, whatever its publication date |
| `iterar_abiertos()` | `fecha_de_recepcion_de >= today` and `estado_del_procedimiento != 'Cancelado'` | Sweep of processes whose bid deadline is in the future |
| `codigos_de_empresa(nits)` | `nit_proveedor IN (...)` on `hgi6-6wh3` | Processes where the organisation is a bidder |
| `portafolios_de(codigos)` | `id_del_proceso IN (...)`, batches of 40 | Portfolio identifiers needed to find files |
| `consultar(dataset, where, ...)` | arbitrary | Generic query used by `ofertas` and `documentos` |
| `actualizado_en(dataset)` | metadata endpoint `/api/views/<id>.json` | Dataset last-update time (`rowsUpdatedAt`), best effort |

## Synchronization pipeline (`modules/ingesta/application/service.py`)

`IngestaService` orchestrates a synchronization run. A run is persisted as a row
in `sincronizaciones` with its window, counters, state and message.

```mermaid
sequenceDiagram
    participant W as Worker / CLI
    participant S as IngestaService
    participant F as SodaClient
    participant R as PostgresIngestaRepository
    W->>S: sincronizar(desde, hasta)
    S->>R: iniciar() -> row 'en_curso'
    S->>R: cargar_departamentos(), cargar_areas()
    loop phase 1: updated in window
        F-->>S: page of rows
        S->>S: map, classify, fingerprint, dedupe
        S->>R: upsert(new processes)
    end
    loop phase 2: open processes sweep
        F-->>S: page of rows
        S->>S: map, classify, fingerprint, dedupe
        S->>R: upsert(changed processes)
    end
    S->>F: codigos_de_empresa(EMPRESA_NITS)
    S->>R: marcar_participacion(codes)
    S->>R: retener_cerradas(RETENCION_MESES)
    S->>R: finalizar('ok', counters)
```

### Two phases

A daily run (`ejecutar`) combines two phases:

1. **Updated in window**: every process whose last publication date falls in
   `[desde, hasta]`. This captures new processes and amendments.
2. **Open sweep**: every non-cancelled process with a future bid deadline. This
   refreshes the state and closing date of all opportunities that can still be
   bid on, even if the source did not touch their update date.

The open sweep is skipped when a row limit is given (`--limit`), which keeps test
and diagnostic runs small. A backfill (`rellenar`) uses a single phase by
publication date and never applies retention.

### Fingerprint deduplication

A process frequently appears in both phases. The service computes a 16-byte
BLAKE2b fingerprint of the mapped `Proceso` dataclass (`_huella`) and keeps the
last fingerprint seen per process code during the run. A process whose
fingerprint is unchanged is skipped; a process that comes back with different
content is written again, so the last version wins. Because the open sweep runs
second, the version that reflects the current state of the process is the one
persisted. Skipped duplicates are not counted as rows read.

### Row-level fault isolation

Each source row is mapped inside its own `try/except` (`_procesar_pagina`). A row
that cannot be mapped (for example, missing `id_del_proceso` or
`nombre_del_procedimiento`) is counted in `errores` and logged, and the rest of
the page continues. A failure outside row mapping (network, database) marks the
run as `error`, stores the first 2,000 characters of the message and re-raises.
Participation marking and retention run in "safe" wrappers: their failure is
logged but does not fail the run, because the processes are already stored.

## Mapping and normalization (`modules/ingesta/application/mapper.py`)

`mapear_proceso()` converts one SODA row into the immutable `Proceso` domain
object (`modules/ingesta/domain/models.py`). The source data has well-known
quality problems, and the mapper encodes the cleaning rules explicitly.

| Concern | Rule |
| --- | --- |
| Placeholders | Values such as `""`, `"No definido"` and `"No aplica"` (compared after accent removal and lower-casing) become `NULL` |
| Column widths | Code truncated to 50 characters, name to 500, and several descriptive fields (`referencia_proceso`, `fase`, `tipo_contrato`) to 100, so one long value cannot abort a batch |
| Numbers | Integers parsed through `float` with a default of 0; decimals parsed with `Decimal` after removing thousands separators; a decimal value of 0 becomes `NULL` (unknown, not free) |
| Dates | ISO-8601 parsing that tolerates a trailing `Z` and fractional seconds; naive timestamps are interpreted in the `America/Bogota` time zone |
| Booleans | `"Si"` -> true, `"No"` -> false, otherwise unknown |
| Currency | Only `COP` and `USD` are accepted; anything else becomes `COP` |
| URLs | The process URL may arrive as a string or as an object with a `url` key |
| Department | Normalized department name looked up in the `departamentos` catalog to obtain its code |
| Traceability | The complete source row is kept in `datos_origen` (JSONB) |

State and modality are translated through dictionaries in
`modules/ingesta/domain/catalogos_secop.py`. `ESTADO_RESUMEN_A_CODIGO` maps the
SECOP II summary state to an internal numeric code (for example
`"presentacion de oferta" -> 101`, `"adjudicado" -> 105`), defaulting to `106`
(*not defined*). `MODALIDAD_A_TIPO` maps the contracting modality to a short type
code (for example `"licitacion publica" -> "LIC-PUB"`, `"minima cuantia" ->
"MIN-C"`, `"contratacion directa" -> "C-DIR"`), defaulting to `"ND"`. Both
lookups compare normalized text (`normalizar`: lower case, Unicode NFD, combining
marks removed), so accents and capitalisation in the source do not matter.

## Business-area classification (`modules/ingesta/application/clasificador.py`)

Each process is tagged with zero or more business-area codes (`area_codigos`)
so that users can filter by the lines of business that matter to them. The
`areas_negocio` table stores, for each area, a list of keywords
(`palabras_clave`). `ClasificadorAreas` tokenises each keyword into a set of
alphanumeric tokens and assigns an area when **all** tokens of at least one of
its keywords appear in the process text (name, description and entity). Matching
is a subset test on token sets, which makes it independent of word order and
punctuation and cheap enough to run for every row.

The classifier is a transparent heuristic, not a statistical model. Its
precision depends entirely on the keyword lists; processes with no match are
shown as *unclassified* and remain searchable.

## Idempotent upsert (`modules/ingesta/infrastructure/repository.py`)

Processes are stored in `licitaciones` with `codigo_externo` as natural key. The
upsert statement is generated from a single column list:

```sql
INSERT INTO licitaciones (...) VALUES (...)
ON CONFLICT (codigo_externo) DO UPDATE SET
    <every column> = EXCLUDED.<column>, updated_at = now(), deleted_at = NULL
WHERE licitaciones.deleted_at IS NOT NULL
   OR (licitaciones.<columns>) IS DISTINCT FROM (EXCLUDED.<columns>)
```

The `WHERE` clause makes the update conditional: a row is rewritten only when at
least one column actually changed, or when it had been soft-deleted (which
"resurrects" it). This has three consequences that the rest of the system relies
on:

- `updated_at` moves only on real change, so it can be used as a change marker.
  The vigilance pre-filter, the analysis input hash and the analysis
  "out-of-date" flag all depend on it.
- Unchanged rows do not regenerate the `search_vector` column or its indexes,
  which keeps write amplification low on daily runs.
- Running the same window twice is harmless.

Before writing, `upsert()` deduplicates the batch by code and reads which codes
already exist, so it can report inserted versus updated counts.

Run bookkeeping is also enforced in the database. `iniciar()` first closes any
run stuck `en_curso` for more than two hours, then inserts a new `en_curso` row;
a unique-violation error is translated into `SincronizacionEnCurso` (HTTP 409),
so at most one run is active at a time.

## Participation marking

The setting `EMPRESA_NITS` lists the tax identifiers (NIT) of the organisation
that uses the platform. After each run, `marcar_participacion()` asks the
bidders dataset for all process codes where any of those NITs is a bidder and
sets `participamos = TRUE` on the matching tenders. The flag drives the
"participated" view, closing alerts and bidder synchronization, and protects the
tender from retention.

## Retention

`retener_cerradas(meses)` removes tenders that are no longer useful, applying
these criteria together:

- not already deleted;
- not participated and not followed by any user;
- closing date older than `RETENCION_MESES` months (default 24), **or** no
  closing date, state `105`/`106` and no update for that many months.

The default is a soft delete (`deleted_at = now()`); the CLI offers `--hard` for
physical deletion. Every read query filters `deleted_at IS NULL`. Retention keeps
the operational table focused on actionable data while the upsert can restore a
row if the source publishes it again.

## Bidders (`modules/ofertas`)

The `ofertas` module stores the bidders of each process in
`licitaciones_ofertas`.

- `SodaOfertas.por_codigos()` queries `hgi6-6wh3` in batches of 100 process
  codes and returns `OferenteFuente` objects (NIT, name, supplier code,
  publication date).
- `normalizar_nit()` cleans the tax identifier. Empty, zero or "not defined"
  values are replaced by a stable surrogate: `UT-` followed by the first 12 hex
  characters of the SHA-256 of the bidder name (consortia and temporary unions
  often lack a NIT), or `SIN-NIT` when there is no name either.
- The repository upserts on `(licitacion_id, nit_proveedor)` and then recomputes
  `oferentes_count` for the affected tenders in one statement.
- `sincronizar_alcance()` limits the daily refresh to the tenders that matter:
  open ones (same definition as the search "open" filter), participated ones and
  followed ones.
- An analyst can refresh one tender on demand with
  `POST /api/v1/licitaciones/{codigo}/oferentes/sincronizar`.

When called during an analysis, the service records each query in a
`TrazaRecopilacion` (see below), including failures.

## Evidence of source queries (`modules/ingesta/domain/evidencia.py`)

`ConsultaFuente` records one query against an official dataset: source name,
dataset identifier, filter, number of rows, state (`ok` or `error`), an optional
detail, the query time and the dataset's own last-update time.
`TrazaRecopilacion` accumulates these records during an analysis and serialises
them into the analysis context.

The purpose is epistemic as much as technical. When an analysis shows "no
documents" or "no bidders", the user can see whether the official dataset was
actually queried, how many rows it returned and how recent it was. An empty
result is then distinguishable from a technical failure, and the AI output can be
read in the light of the evidence that was available.

## Synchronization API

| Endpoint | Role | Behaviour |
| --- | --- | --- |
| `POST /api/v1/admin/sincronizacion` | admin, superadmin | Enqueues a run for an optional `desde`/`hasta` window (default: the last `SYNC_DIAS_ATRAS` days); `202 Accepted` |
| `GET /api/v1/admin/sincronizacion` | admin, superadmin | Paginated run history |
| `GET /api/v1/sincronizacion/ultima` | any authenticated user | End time of the last successful run, shown in the tender list as a freshness indicator |

## Limitations

- Freshness is bounded by the daily cycle and by the update cadence of the open
  datasets themselves; the platform is not a real-time mirror.
- Process codes in the processes dataset and in the bidders dataset do not always
  match, so participation and bidder data can be incomplete for some processes.
- Business-area classification is keyword-based and language-specific.
- Placeholder and missing values in the source are normalized to `NULL`, which
  preserves honesty about unknowns but reduces the coverage of amount and date
  filters.
