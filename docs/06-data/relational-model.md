# Relational model

The schema is created by Alembic migrations in `backend/migrations/versions/`. Tables are
grouped by the module that owns them.

## Opportunities (`modules/licitaciones`)

`licitaciones` is the central table, with 44 columns. Key groups:

| Column group | Columns | Notes |
| --- | --- | --- |
| Identity | `id`, `codigo_externo`, `referencia_proceso` | `codigo_externo` is the SECOP process code and is unique |
| Description | `nombre`, `descripcion` | Cleaned during ingestion |
| Entity | `organismo`, `nit_entidad` | The contracting entity |
| Classification | `estado_codigo`, `tipo_codigo`, `departamento_codigo`, `ciudad`, `codigo_unspsc` | Foreign keys to the reference catalogues |
| Money | `moneda_iso`, `monto_estimado` | `monto_estimado` is nullable because SECOP does not always publish it |
| Dates | `fecha_publicacion`, `fecha_cierre`, `fecha_adjudicacion` | `fecha_cierre` drives the "open" definition and close-date alerts |
| Source | `url_proceso`, `datos_origen` | `datos_origen` keeps the raw source payload |
| Award | `nombre_proveedor_adjudicado`, … | Denormalised award information from the source dataset |
| Ingestion | `huella`, `visto_en`, timestamps | `huella` is the dedup fingerprint |

Related tables:

- `licitaciones_seguidas` — the follow flag per user, unique on `(usuario_id, licitacion_id)`.
- `licitaciones_ofertas` — bidders per process, unique on `(licitacion_id, nit_proveedor)`.
- `licitaciones_documentos` — 24 columns: document identity, storage key, download state,
  extracted text, its method (`pdf`, `ocr`, `docx`, `xlsx`, `zip`), page count, text hash and
  manual-upload provenance.

## Analysis (`modules/analisis` and `modules/ia`)

| Table | Purpose |
| --- | --- |
| `analisis_presente` | One row per (tender, profile): state, context, result, review, model and cost counters |
| `analisis_respuestas` | Answers to the analyst's questions about an analysis |
| `analisis_respuestas_historial` | Previous versions of an answer, so regeneration never loses text |
| `analisis_revisiones` | The review trail: who reviewed, when, the note and the decision |
| `system_ai_provider` | The active provider and model selection |
| `ia_claves` | One encrypted API key per provider, plus who set it and when |

`analisis_presente.estado` is a state machine (`pendiente`, `recopilando`, `analizando`,
`listo`, `error`, `sin_ia`) enforced by a check constraint, and `(licitacion_id, perfil)` is
unique so a tender has at most one analysis per profile.

## Identity (`modules/identidad`)

| Table | Purpose |
| --- | --- |
| `usuarios` | 18 columns: email, password hash, role, state, profile fields, MFA secret (encrypted) and MFA flag |
| `refresh_tokens` | Hashed refresh tokens with expiry, revocation, rotation link (`replaced_by`), session id, user agent and IP |
| `password_reset_tokens` | One-time reset links with expiry and use flag |
| `auth_eventos` | Authentication audit: login, logout, failures, MFA events and revocations |

Session history in the profile page is `refresh_tokens` grouped by `sesion_id`, so revoking a
session marks its tokens revoked without deleting the trail.

## Vigilance (`modules/vigilancia`)

| Table | Purpose |
| --- | --- |
| `vigilancia_criterios` | A single row (`id = 1`) with the editable scoring criteria as JSONB |
| `vigilancia_screenings` | One row per screened tender: input hash, score, decision, reasons, signals, model and cost |
| `vigilancia_envios` | The Telegram outbox: payload, attempts, last error and sent timestamp |

`vigilancia_envios` is unique per `(licitacion_id, canal, tipo)`, which is what guarantees "at
most one notification per channel and type".

## Notifications and audit

- `notificaciones` — in-app notifications per user, with `leida` and the tender reference.
- `alertas_cierre_enviadas` — idempotency table for close-date alerts.
- `preferencias_alerta_cierre` — per-user alert preferences.
- `actividad` — the activity log: who did what, on which entity, with the action code and a
  JSONB detail payload.
- `sincronizaciones` — one row per ingestion run: window, counters, errors and message.

## Integrity rules worth knowing

- Foreign keys use `ON DELETE` rules that match the domain: deleting a tender cascades to its
  documents, offers and analyses; user references in `actividad` and `auth_eventos` keep the
  row and null the actor where the audit must survive user deletion.
- Unique constraints encode idempotency: `codigo_externo`, `(licitacion_id, perfil)`,
  `(usuario_id, licitacion_id)`, `(licitacion_id, nit_proveedor)`, tokens by hash,
  `(licitacion_id, canal, tipo)`.
- Check constraints encode small closed sets (states, roles, decisions) so an invalid state
  cannot be written by any code path.

## Related sections

- [Search and indexing](search-indexing.md) for the indexes on `licitaciones`.
- [Analysis persistence](analysis-persistence.md) for the JSONB contract of `analisis_presente`.
- [Implementation](../05-implementation/index.md) for the module that owns each table.
