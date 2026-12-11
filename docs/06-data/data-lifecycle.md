# Data lifecycle

The platform ingests a national dataset, so growth control is a design requirement, not an
afterthought. Each table with a growth risk has a configured retention window and a worker that
enforces it.

## Retention windows

| Data | Setting | Default | Enforced by |
| --- | --- | --- | --- |
| Activity log (`actividad`) | `ACTIVIDAD_RETENCION_DIAS` | 180 days | Ingestion worker, on each cycle |
| Authentication events (`auth_eventos`) | `AUTH_EVENTOS_RETENCION_DIAS` | 365 days | Ingestion worker |
| Refresh and reset tokens | `TOKENS_RETENCION_DIAS` | 30 days | Ingestion worker |
| Metrics | `PROMETHEUS_RETENTION`, `PROMETHEUS_RETENTION_SIZE` | set in the environment | Prometheus |

Retention is a configuration change, never a manual SQL job. The worker runs the deletions in
bounded batches so a large purge does not lock the table.

## What is deleted, and what survives

- Tokens past their window are deleted; the session history in the audit trail remains.
- Activity and authentication events past their window are deleted.
- Opportunities are never deleted by retention: they are the product's core dataset. An
  opportunity that disappears from the source keeps its row and is updated on the next sync.
- An analysis is deleted only with the tender it belongs to (cascade), because a result without
  its inputs cannot be audited.

## What is never stored

- **Documents' bytes in the database.** Files go to S3-compatible object storage; the database
  keeps the metadata, the storage key and the extracted text.
- **Provider API keys in clear text.** Keys are encrypted with envelope encryption; the database
  stores ciphertext and provenance.
- **Session tokens in clear text.** Only the hash is stored, so a database dump does not grant a
  session.
- **MFA secrets in clear text.** They are encrypted like other secrets.
- **Telegram bot tokens in errors.** Failures are sanitised before they are stored or logged, so a
  token never reaches the outbox table, the activity log or the log stream.

## Deletion and correction

- Deleting a user deactivates the account and keeps the references in audit rows, where the actor
  is nulled rather than removed.
- The opportunity tables cascade to their children (documents, offers, analyses, notifications)
  so no orphan rows accumulate.
- Manual document uploads store who uploaded them and when, so a wrongly uploaded file can be
  traced and removed with its storage object.

## Growth expectations

| Table | Growth driver | Bound |
| --- | --- | --- |
| `licitaciones` | New processes per year | Source-driven, not pruned |
| `licitaciones_documentos` | Documents per process | Bounded by `DOCUMENTOS_MAX_DESCARGA` per process |
| `actividad` | User actions | 180 days |
| `analisis_presente` | One row per analysed tender | Bounded by analysis quota |
| `vigilancia_screenings` | One row per screened tender per change | Bounded by the daily screening cap |

## Related sections

- [Operations: backup and restore](../10-operations/backup-and-restore.md) for how this data is
  protected and recovered.
- [Security: data protection](../09-security-and-governance/data-protection.md) for the rules on
  personal data.
