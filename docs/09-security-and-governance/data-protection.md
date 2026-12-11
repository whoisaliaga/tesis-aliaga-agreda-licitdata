# 9.7 Data Protection and Privacy

This page describes which data LicitData holds, how it is classified, how long it is
kept, and how personal data is handled. The governing policy is
[P-07 Data classification and handling](policies.md). The physical schema is documented
in the [Data](../06-data/index.md) section.

## Data sources

| Source | Content | Access method |
|---|---|---|
| SECOP II processes dataset (`p6dx-8zbt`) on `datos.gov.co` | Public procurement processes: entity, object, amounts, dates, status, links | Socrata (SODA) API, `modules/ingesta/infrastructure/soda.py` |
| SECOP II bidders dataset (`hgi6-6wh3`) | Bidders that submitted offers to a process | SODA API, `modules/ofertas/infrastructure/soda.py` |
| Official document portals | Procurement documents (terms, annexes, addenda) | HTTPS download from allowlisted hosts ([9.5](hardening.md)) |
| Manual uploads | Documents an analyst adds when the official archive is incomplete | Authenticated upload |
| Users | Account and profile data | Application forms |

All procurement data comes from official open-data APIs and portals; the platform does
not scrape web pages behind authentication. An optional `SECOP_APP_TOKEN` identifies the
application to the open-data portal for quota purposes.

## Data classification

| Class | Definition | Examples in LicitData | Handling |
|---|---|---|---|
| Public | Published by the State as open data | Processes, public documents, bidder lists | May be stored and processed; integrity matters more than confidentiality |
| Internal | Produced by the platform for its users | Follow lists, alerts, vigilance criteria, catalog matches | Authenticated users only |
| Confidential | Reveals the organization's commercial reasoning or grants access | AI analyses, human reviews, answers to questions, AI keys, `.env`, backups | Authenticated users; secrets encrypted or kept out of the database; backups encrypted |
| Personal | Relates to an identified natural person | User profiles; names of legal representatives or natural-person bidders when present in official datasets; IPs and user agents in audit logs | Minimization, access control, retention limits |

## Personal data inventory

| Data | Subject | Purpose | Location | Retention |
|---|---|---|---|---|
| Name, email, role, status | Platform user | Account and authorization | `usuarios` | While the account exists |
| Position, phone, biography, avatar (optional) | Platform user | Profile shown to colleagues | `usuarios`, avatar in MinIO | Until edited or deleted by the user |
| Password hash, TOTP secret (encrypted) | Platform user | Authentication | `usuarios` | While the account exists |
| IP address, user agent, timestamps | Platform user | Security events, session list, activity log | `auth_eventos`, `refresh_tokens`, `actividad` | 365 / 30 / 180 days (see below) |
| Names of bidders and legal representatives | Third parties in public records | Competition analysis | Bidder tables | Follows the process retention |

What the platform deliberately does **not** do:

- It does not send user personal data, credentials or session tokens to the AI provider
  (see [9.8](ai-security.md)).
- It does not profile individuals; the AI governance policy forbids using the model to
  build profiles of people ([9.14](ai-governance.md)).
- It does not copy production data into test environments; tests use synthetic data
  (`backend/tests/fakes/`, `backend/scripts/qa_seed.py`).

## Retention

| Data | Retention | Mechanism |
|---|---|---|
| Open procurement processes | Indefinite while active | — |
| Closed processes not followed and not marked as participated | 24 months after closing (or after the last update for processes closed without a closing date) | `retener_cerradas` in `modules/ingesta/infrastructure/repository.py`, `RETENCION_MESES`; soft delete by default |
| Followed or participated processes | Kept | Excluded by the retention query |
| Documents | While the process exists | Object storage |
| AI analyses, reviews and answers | Indefinite | — |
| Identity events (`auth_eventos`) | 365 days | `AUTH_EVENTOS_RETENCION_DIAS` |
| Activity log (`actividad`) | 180 days | `ACTIVIDAD_RETENCION_DIAS` |
| Expired, revoked or used refresh and reset tokens | 30 days | `TOKENS_RETENCION_DIAS` |
| Local backups | 14 days by default | `BACKUP_RETENCION_DIAS` in `scripts/backup.sh` |

Retention jobs run daily in the `worker` container (`backend/src/licitdata/workers/sync_diario.py`).
The CLI command `python -m licitdata.cli retener` applies process retention on demand.

## Deletion

- Processes are soft-deleted by setting `deleted_at`; a hard delete is available to the
  retention command for operators.
- Replacing an avatar deletes the previous object from storage.
- Users are deactivated rather than deleted, so that audit records remain attributable.
  A formal procedure for erasure or anonymization of a former user's personal data is
  not implemented; it is an open item in the [risk register](risk-register.md) (R-13).

## Access to data

- All business data is available only to authenticated users ([9.3](authorization-and-audit.md)).
- Administrative data (users, logs, activity, AI configuration) requires `admin` or
  `superadmin`.
- AI keys are readable only by the backend process; the API exposes a mask.
- The data plane runs on an internal network with least-privilege credentials
  ([9.5](hardening.md)).

## Data leaving the platform

| Recipient | Data | Control |
|---|---|---|
| AI provider | Process metadata, document metadata, extracted text (capped), bidders, catalog matches | Minimization, provider allowlist, supplier management |
| Telegram | Summaries of opportunities detected by vigilance (title, entity, amount, closing date, score, reasons, links) | Disabled by default (`TELEGRAM_ENABLED`), bot token only in `.env`, errors never include the token-bearing URL |
| CSV exports | Process lists and question/answer exports | Formula neutralization; audited as `licitaciones_exportadas` / `preguntas_exportadas` |
| Backup destination | Full database dump and object-storage mirror | `age` encryption when `BACKUP_CIFRADO=true`; external copy via `BACKUP_REMOTE` |

## Backups

`scripts/backup.sh` produces a PostgreSQL dump, a mirror of the MinIO bucket, a manifest
and checksums. With `BACKUP_CIFRADO=true` and `BACKUP_AGE_RECIPIENT`, the backup is
encrypted with `age`; with `BACKUP_REMOTE=<alias>/<bucket>` a copy is sent off the host.
`scripts/restore_test.sh` restores into an isolated database and verifies the manifest.
Procedures are described in [Operations](../10-operations/index.md); continuity
requirements are in [9.15](suppliers-and-continuity.md).

## Logging rules

- Application logs contain request method, path template, status, latency, user and
  error context.
- Secrets, tokens, passwords, full prompts and full document text are never logged. The
  JSON formatter redacts credential-like values as a last line of defense
  (`shared/logging.py`).
- AI calls log identifiers, state, model, token counts, latency and error summaries.

## Privacy alignment

ISO/IEC 27701 is listed among the reference standards of the governance framework
([9.9](governance-framework.md)). The current implementation covers minimization,
access control, retention of security logs and exclusion of personal data from AI
prompts. Gaps that remain open are: a documented legal basis per processing activity, a
record of processing activities, and a user erasure or anonymization procedure.
