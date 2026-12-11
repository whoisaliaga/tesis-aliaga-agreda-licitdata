# Search and indexing

Tender search is the most used read path in the product, and the schema is shaped around it.
Opportunities are stored once and read in several ways: paged lists, "open only" lists, followed
lists, statistics and CSV export.

## Indexes

| Index | Kind | Serves |
| --- | --- | --- |
| `ix_lic_search` | composite B-tree | The default listing order (close date, publication date) with the open-state predicate |
| `ix_lic_area` | B-tree | Filtering by business area or geographic code |
| `ix_lic_nombre_trgm` | GIN trigram | Fuzzy search on the process name |
| `ix_lic_organismo_trgm` | GIN trigram | Fuzzy search on the contracting entity |
| `ix_lic_codigo_trgm` | GIN trigram | Search by process code with typos or partial input |

Trigram indexes are paired with `lower(unaccent(...))` expressions so that accent-insensitive and
case-insensitive matching still uses an index instead of a sequential scan.

## The "open" predicate

"Open" is a computed expression: the process has a close date in the future and is not in a
terminal state. It is stored as a derived column in the query (`abierta`) so the list, the
statistics and the CSV export agree, and so the API can filter on it without duplicating the rule
in each endpoint.

## Query construction

1. The repository builds the `WHERE` clause from the validated filters: free text, state, type,
   area, department, entity, amount range, close-date range and follow flag.
2. Free text is applied to the three trigram columns with a similarity threshold, so a typo in a
   process name or an entity still finds the row.
3. Ordering is by relevance when there is free text and by close date otherwise.
4. Pagination is two-phase: a cheap query resolves the page of ids and the total count, then the
   full rows are fetched by primary key. This keeps the expensive part of the predicate off the
   wide `SELECT`.
5. The CSV export reuses the same predicate and streams rows instead of materialising them, with a
   bounded number of concurrent exports enforced through Redis.

## Why not a separate search engine

The data volume of a national procurement dataset fits comfortably in PostgreSQL, and keeping the
read model in the same database buys transactional consistency, one backup, and no second system
to operate. The trigram indexes make the fuzzy behaviour a separate search engine would provide,
and the query is bounded by the same limits the UI enforces. The trade-off is documented in
[the read-model decision](../04-design-decisions/adr-0004-opportunity-read-model.md): if the
dataset grows by an order of magnitude, the predicate and the indexes are the first thing to
revisit.

## Caching

The reference catalogues and the most read aggregates are cached in Redis with a short TTL. Cache
keys are per endpoint and per filter set, and are invalidated by the ingestion worker after a
successful sync, so a stale list never survives a data refresh for long.

## Related sections

- [Relational model](relational-model.md) for the columns being indexed.
- [Implementation: tender search](../05-implementation/tender-search.md) for the repository code.
- [Quality: performance](../08-quality/performance.md) for how the cost is measured.
