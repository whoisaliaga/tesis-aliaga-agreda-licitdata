# ADR-0004: Opportunity Read Model in PostgreSQL

- **Status:** Accepted
- **Scope:** Search and listing of procurement processes

## Context

The opportunity list is the most used screen. Users combine free-text search (often
with missing accents or typos), many filters (state, modality, entity, dates, amount,
department, city, business area, bidder and response counts, followed, open, recently
updated, participated), sorting and pagination, and they export the result to CSV.
SECOP data is published in Spanish with inconsistent capitalisation and accents.

## Decision

1. Processes are stored in a denormalised **read model**, `licitaciones`, keyed by
   the natural key `codigo_externo` (the SECOP process identifier), with foreign keys to
   the master catalogues.
2. Queries are **dynamic SQL built in Python** with parameters
   (`licitaciones/infrastructure/repository.py`). Sort columns are resolved against a
   whitelist (`licitaciones/domain/filtros.py`: publication date, close date, name,
   estimated amount, code) and the direction against `asc`/`desc`; user values are
   never interpolated. Page size is limited to 100.
3. **Search** combines several strategies in one condition:
   - a generated, stored `search_vector` with the Spanish text-search configuration over
     name, description, entity, code and reference, queried with
     `websearch_to_tsquery('spanish', ...)`;
   - case-insensitive matching of the code;
   - accent-insensitive `ILIKE` on name and entity through the immutable wrapper
     `f_unaccent`;
   - trigram similarity on the accent-folded name (threshold 0.5) to tolerate typos.
   Results are ranked by exact code match, full-text rank and similarity.
4. **"Open" is a computed condition**, not a stored flag: state not in `105`
   (awarded) or `106` (undefined), procedure not cancelled, and close date on or after
   today in the `America/Bogota` calendar. "In progress" means updated in the last 30
   days and not final.
5. **Counters** (`oferentes_count`, `respuestas_count`, `manifestaciones_count`,
   `proveedores_unicos_count`, `visualizaciones`) are denormalised and maintained by
   ingestion and by the bidders module.
6. **Indexes** are partial (`WHERE deleted_at IS NULL`) where the list filters, plus GIN
   indexes for `search_vector`, `area_codigos` and trigram expressions, and indexes
   added for the measured plans of code search, entity NIT, recent updates, documents by
   state and notifications by date.
7. Follow relations live in `licitaciones_seguidas` with a composite primary key.
8. Totals use the same `WHERE` clause as the page. Only the small master catalogues are
   cached (Redis, `CATALOGOS_TTL_S`).
9. CSV export streams pages of at most 10,000 rows without holding a database cursor
   open for the duration of the download.

## Alternatives considered

| Alternative | Why it is not used |
|---|---|
| External search engine (Elasticsearch, OpenSearch) | Another stateful service to operate and keep in sync; PostgreSQL full-text and trigram search cover the need at the current data volume |
| Querying `datos.gov.co` live for every search | Latency, rate limits and no control over ranking or filters |
| A stored `abierta` flag | Would become wrong at midnight without a job to recompute it |
| Caching list pages | Invalidation complexity; counts and filters are served by indexes |

## Consequences

**Positive**

- Search tolerates accents and typos and remains index-backed.
- Filters and sorting are defined in one place and validated before reaching SQL.
- "Open" is always correct with respect to the current date in Colombia.

**Negative**

- Ingestion must keep counters and area codes consistent.
- Each new filter requires a deliberate change to the repository and, if needed, an index.
- Totals are recomputed on every page request.

## Implementation references

- `backend/src/licitdata/modules/licitaciones/`
- Migrations creating the table and indexes in `backend/migrations/versions/`
- [Data model](../06-data/index.md)
