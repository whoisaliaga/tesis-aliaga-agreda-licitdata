# Data model

The schema uses a small number of relationships that repeat across modules: a user does things to an
opportunity, an opportunity has documents and bidders, an analysis belongs to an opportunity and a
profile, and the vigilance pipeline reads opportunities and writes screenings and deliveries.

## Entity relationships

```mermaid
erDiagram
    usuarios ||--o{ refresh_tokens : "authenticates"
    usuarios ||--o{ actividad : "performs"
    usuarios ||--o{ auth_eventos : "triggers"
    usuarios ||--o{ licitaciones_seguidas : "follows"
    usuarios ||--o{ notificaciones : "receives"
    usuarios ||--o{ analisis_presente : "requests"

    estados_licitacion ||--o{ licitaciones : "classifies"
    tipos_licitacion ||--o{ licitaciones : "classifies"
    areas_negocio ||--o{ licitaciones : "classifies"
    departamentos ||--o{ licitaciones : "locates"
    monedas ||--o{ licitaciones : "prices"

    licitaciones ||--o{ licitaciones_documentos : "publishes"
    licitaciones ||--o{ licitaciones_ofertas : "receives"
    licitaciones ||--o{ licitaciones_seguidas : "is followed"
    licitaciones ||--o{ notificaciones : "notifies"
    licitaciones ||--o{ analisis_presente : "is analysed"
    licitaciones ||--o{ vigilancia_screenings : "is screened"
    licitaciones ||--o{ vigilancia_envios : "is sent"

    analisis_presente ||--o{ analisis_respuestas : "answers"
    analisis_presente ||--o{ analisis_revisiones : "is reviewed"
    analisis_respuestas ||--o{ analisis_respuestas_historial : "keeps history"

    ia_claves }o--|| system_ai_provider : "authenticates"
```

## Cardinalities worth remembering

| Relationship | Cardinality | Rule |
| --- | --- | --- |
| Opportunity -> documents | 1..n | Cascades on delete |
| Opportunity -> bidders | 0..n | Unique per `(licitacion_id, nit_proveedor)` |
| Opportunity -> analysis | 0..n per profile | Unique per `(licitacion_id, perfil)`, enforced by a constraint |
| Opportunity -> screenings | 0..n | One per input fingerprint of the tender at screening time |
| Opportunity -> Telegram deliveries | 0..n | Unique per `(licitacion_id, canal, tipo)`, which is what makes delivery idempotent |
| User -> sessions | 0..n | Grouped by `sesion_id`; tokens revoked, never deleted on logout |
| Analysis -> answers | 0..n | Keyed by a hash of the question text |
| Analysis -> reviews | 0..n | The trail; the current decision is also on the analysis row |

## Naming and types

| Convention | Rule |
| --- | --- |
| Tables | Plural, snake_case, Spanish domain nouns (`licitaciones`, `usuarios`, `analisis_presente`) |
| Identifiers | `bigint` surrogate keys for high-volume tables; `uuid` for users, tokens and sessions |
| Money | `numeric`, never floating point, with the ISO currency on the same row |
| Timestamps | `timestamptz`, always UTC in storage, formatted per the reader's locale |
| JSON | `jsonb` for the analysis context and result, and for the vigilance criteria and signals |
| Arrays | `text[]` for keyword lists, where a join table would add nothing |

## Physical layout

| Concern | Approach |
| --- | --- |
| Migrations | One Alembic revision per change, applied by the `migrate` service before the API starts |
| Read model | The opportunity table is denormalised on purpose, so the list query needs no joins |
| Indexes | Composite and trigram indexes matched to the query shapes documented in [search and indexing](search-indexing.md) |
| Constraints | Unique and check constraints encode the invariants, so no code path can write an invalid state |
| Retention | Enforced by the worker per configured window |

## Related sections

- [Relational model](relational-model.md) for every table and column.
- [Data lifecycle](data-lifecycle.md) for what is pruned.
