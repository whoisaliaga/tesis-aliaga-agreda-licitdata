# Tender search and catalogs

The tender list is the screen users spend most time on. It is served by the
`licitaciones` module, a read model over the `licitaciones` table that the
ingestion pipeline maintains, and by the `catalogos` module, which provides the
reference data used to build filters and labels.

## Read model (`modules/licitaciones`)

The module is read-oriented: it never writes tender data, only the per-user
"follow" relation. Its domain objects are two projections of a tender:

- `LicitacionResumen` (list rows): identification, entity, state, modality,
  dates, estimated amount, competition counters (bidders, responses, unique
  suppliers, expressions of interest, views), and three computed flags:
  `abierta`, `participamos` and `seguida`.
- `LicitacionDetalle` (detail drawer): the summary fields plus description,
  entity tax identifier, department, city, process URL, portfolio, UNSPSC code,
  award data, contract type and business areas.

### Definition of "open"

"Open" is a computed property, not a stored column. The same SQL expression is
used by the tender list, the bidder synchronization scope and the vigilance
pre-filter, so all features agree on what an opportunity is:

```sql
l.estado_codigo NOT IN (105, 106)                       -- not awarded, not undefined
AND COALESCE(l.estado_procedimiento, '') <> 'Cancelado'
AND l.fecha_cierre IS NOT NULL
AND (l.fecha_cierre AT TIME ZONE 'America/Bogota')::date
    >= (now() AT TIME ZONE 'America/Bogota')::date
```

The comparison is made on the calendar date in Bogotá, so a process that closes
later today is still open regardless of the server's time zone. A second
expression, "in progress" (`_EXPR_EN_CURSO`), selects non-cancelled processes
with a publication in the last 30 days.

### Filters

`GET /api/v1/licitaciones` accepts a rich set of query parameters that map onto
the `FiltrosLicitacion` dataclass:

| Group | Parameters |
| --- | --- |
| Paging and order | `page`, `pageSize` (1-100), `sortBy` (`fecha_publicacion`, `fecha_cierre`, `nombre`, `monto_estimado`, `codigo_externo`), `sortDir` |
| Text | `search` |
| Classification | `estado` (repeatable), `tipo`, `area`, `sinClasificar` |
| Entity and place | `organismo`, `departamento`, `ciudad` |
| Ranges | `fechaDesde`/`fechaHasta` (publication), `montoDesde`/`montoHasta`, `oferentesDesde`/`oferentesHasta`, `respuestasDesde`/`respuestasHasta`, `conFechaCierre` |
| Views | `soloAbiertas`, `soloEnCurso`, `soloSeguidas`, `soloParticipadas` |

`domain/filtros.py` validates the filters before any SQL is built: page and page
size bounds, consistent ranges (`desde <= hasta` for dates, amounts, bidders and
responses), a sort column taken from a whitelist (unknown values fall back to
publication date) and a direction limited to `asc`/`desc`. Choosing
"unclassified" clears the area filter. Violations raise `ReglaNegocio` (HTTP
400).

### Safe query construction

`PostgresLicitacionesRepository._build()` appends one SQL fragment and its
parameters per active filter. User input is always bound as a parameter; the only
values interpolated into SQL text are the whitelisted sort column, the validated
direction and constant expressions. This is the general rule of the code base for
dynamic SQL.

### Search

A single search box covers several user intentions. The `search` filter becomes
a disjunction in which every branch can use an index:

| Branch | Matches | Index type |
| --- | --- | --- |
| `search_vector @@ websearch_to_tsquery('spanish', q)` | Words in name, description, entity, process code and process reference (the generated `search_vector` column), with Spanish stemming and web-style syntax (quotes, `-` exclusion, `OR`) | GIN on `tsvector` |
| `codigo_externo ILIKE '%q%'` | Partial process code | Trigram |
| `nit_entidad = q` without dots or dashes | Exact entity tax identifier | B-tree |
| `f_unaccent(nombre) ILIKE f_unaccent('%q%')` | Substring of the name, accent-insensitive | Trigram on `f_unaccent` |
| `f_unaccent(organismo) ILIKE ...` | Substring of the entity, accent-insensitive | Trigram on `f_unaccent` |
| `f_unaccent(nombre) % f_unaccent(q)` and `similarity(...) > 0.5` | Misspelled or approximate names | Trigram via the `%` operator |

For the fuzzy branch, the transaction issues `SET LOCAL
pg_trgm.similarity_threshold = 0.5`. The `%` operator uses the index with that
threshold, while the explicit `similarity(...) > 0.5` predicate guarantees the
cut-off even if the session setting were lost. The value 0.5 is stricter than
the `pg_trgm` default, so the fuzzy branch does not flood results with weak
matches.

When a search is present and the user has not chosen another order, results are
ranked by relevance:

```text
2 if the code matches
+ ts_rank_cd(search_vector, query)
+ similarity(unaccented name, unaccented query)
```

then by the requested column. The index and function definitions are part of
the schema described in [Data model](../06-data/index.md).

### Two-phase pagination

`listar()` runs three statements in one connection:

1. a `count(*)` over the filtered set, without the join to the state catalog,
   which is only needed for labels;
2. a narrow query that selects only the ordered identifiers of the requested page
   (`SELECT l.id ... ORDER BY ... LIMIT ... OFFSET ...`);
3. the wide projection (about thirty columns plus the state name and the
   per-user `seguida` flag) for those identifiers only.

Sorting thousands of matches while projecting every column is much more
expensive than sorting identifiers. Separating "which rows" from "what to show"
keeps the cost of a page proportional to the page size. The per-user join to
`licitaciones_seguidas` is added to the counting and identifier queries only when
the "followed" filter is active.

### Streaming CSV export

`GET /api/v1/licitaciones/exportar` accepts the same filters and returns up to
10,000 rows as a semicolon-separated, UTF-8 CSV with byte-order mark, so that
spreadsheet software in Spanish locales opens it correctly.

The implementation is designed not to hold resources while a client downloads:

- the repository reads the ordered identifiers once with a server-side cursor
  (a consistent snapshot of the result), then releases the connection;
- rows are fetched in pages of 500 identifiers, each page with its own short
  connection, so no pool connection is held while the client consumes the
  stream;
- the router pulls the first page *before* starting the response, so a database
  failure produces a proper HTTP 500 instead of a `200` with a truncated file;
- rows are flushed to the client every 200 lines;
- the generator's `finally` block closes the repository iterator if the client
  disconnects;
- every text cell goes through `celda_segura()` to neutralise spreadsheet
  formulas.

### Following tenders and statistics

`PUT` and `DELETE /api/v1/licitaciones/{codigo}/seguimiento` add or remove a row
in `licitaciones_seguidas` (idempotent, `204 No Content`). Followed tenders
drive the "followed" view, closing alerts, bidder refresh and retention
protection. `GET /api/v1/licitaciones/seguidas` is a shortcut for the followed
view, and `GET /api/v1/licitaciones/estadisticas-estado` returns counts by state,
optionally restricted to a business area or to unclassified tenders.

## Reference catalogs (`modules/catalogos`)

The catalogs module serves read-only reference data: tender states, tender types
(modalities), currencies, business areas and Colombian departments. The domain
objects in `domain/models.py` carry no identity and no rules.

`GET /api/v1/catalogos` returns all catalogs in one response. Because catalogs
change only with a migration or an ingestion, the serialised JSON is cached in
Redis under the key `catalogos:v1` for `CATALOGOS_TTL_S` seconds (default 600)
through `shared/cache.cached_json`. Without Redis, the response is computed on
each request. Individual endpoints (`/estados-licitacion`, `/tipos-licitacion`,
`/monedas`, `/areas-negocio`, `/departamentos`) are also available. All catalog
routes require authentication, because the business areas reflect the commercial
focus of the organisation.

## Trade-offs and limitations

- Full-text search uses the PostgreSQL `spanish` configuration only; English
  terms in tender descriptions are not stemmed.
- The fuzzy threshold trades recall for precision; very short or heavily
  misspelled queries may still return nothing.
- Offset pagination is used for the interactive list because users jump to
  arbitrary pages; very deep pages cost more than early ones.
- The export is capped at 10,000 rows to bound memory and response time.
