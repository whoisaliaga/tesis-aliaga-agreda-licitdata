# Reference catalogues

LicitData keeps small, slowly changing lookup tables so that the opportunity table stores codes
instead of free text. They are seeded by migrations and refreshed by the ingestion worker from
the SECOP datasets.

## Catalogues

| Table | Rows (seed) | Columns | Used by |
| --- | --- | --- | --- |
| `estados_licitacion` | SECOP state codes | `codigo`, `nombre`, flags | Status filter, "open" logic, statistics |
| `tipos_licitacion` | SECOP process types | `codigo`, `nombre` | Type filter |
| `areas_negocio` | 6 | `codigo`, `nombre` | Area classification and the vigilance area filter |
| `departamentos` | 33 | `codigo`, `nombre` | Geographic filter |
| `monedas` | 2 (COP, USD in the seed) | `codigo`, `nombre`, symbol | Amount formatting and comparison |
| `catalogo_servicios` | 37 services in 5 lines | `linea`, `nombre`, `descripcion`, `palabras_clave`, `fuente_url` | Service matching in the present analysis and its signals panel |

### `catalogo_servicios`

The service catalog is what lets the analysis answer "does this opportunity fit what the
organisation sells?". Each row is one service: its business line, its name, a description and a
list of trigger keywords (a PostgreSQL `text[]`). The unique constraint is `(linea, nombre)`.

The matching service normalises the tender text and the catalog keywords, then reports the
services whose keywords appear in the opportunity and its documents. Those matches are shown to
the analyst as signals and are part of the context sent to the AI. The catalog is data, not
code: an administrator or a migration can change it without touching the matching logic.

### `areas_negocio`

The classifier maps each opportunity to one or more business areas from its text, using the area
keywords. The same codes are used by the vigilance configuration to restrict which opportunities
are considered.

### Open-state semantics

The `estados_licitacion` seed is a SECOP catalogue: the numeric codes and their names come from
the source. LicitData never rewrites them. The definition of "open" is computed, not read from
the catalogue, so that a process in a late but still biddable state is not hidden by a stale
label.

## How the catalogues stay current

1. The ingestion worker refreshes the catalog tables from the SECOP datasets in the same two-phase
   sync as the opportunities (listing first, details second).
2. Upserts are conditional: a row is updated only when its content changed, so the `visto_en`
   timestamp keeps meaning something.
3. The API exposes the catalogues through `GET /api/v1/catalogos` and its per-catalogue
   endpoints, cached in Redis because they change rarely.

## Related sections

- [Relational model](relational-model.md) for the tables that reference these codes.
- [Implementation: data ingestion](../05-implementation/data-ingestion.md) for the sync itself.
