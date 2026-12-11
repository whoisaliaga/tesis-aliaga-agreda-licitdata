# Suppliers and continuity

## Supplier register

| Supplier | Service | Criticality | Due diligence |
| --- | --- | --- | --- |
| SECOP II (data source) | Public procurement datasets and documents | High: without it the platform has no content | Public service, documented terms, read-only access with an application token |
| AI provider (configured) | Analysis and screening inference | Medium: the platform degrades to no AI | Provider allowlist, contract terms reviewed before enabling, key rotation |
| Telegram | Notification delivery | Low: notifications are also visible in the app | Bot channel under the project's control |
| Hosting and object storage | Runtime, database volume, document bytes | High | Self-hosted by default; credentials scoped per service |
| Container base images | Runtime images | Medium | Pinned digests, dependency scanning in the quality gates |

The register is reviewed when a supplier is added, when a contract changes and at each management
review.

## Due diligence before enabling a supplier

1. Confirm what data leaves the platform, and that it is the minimum needed.
2. Read the terms on data retention and on use of the data for model training.
3. Confirm the authentication model: token, key or certificate, and how it is rotated.
4. Confirm the failure mode: what happens to the platform when the supplier is down.
5. Record the decision, the date and the reviewer.

## Business impact analysis

| Process | Impact if unavailable | Maximum tolerable downtime | Recovery |
| --- | --- | --- | --- |
| Authentication | Nobody can enter | 2 hours | Restore the database, restart the API |
| Opportunity search | The analyst works blind | 4 hours | The read model is in the database; restore applies |
| Ingestion | The data ages | 1 day | Re-run the window; ingestion is idempotent |
| Present analysis | Analyses queue | 1 day | The queue drains; no data loss |
| Document indexing | Documents stay pending | 2 days | Indexing is requested again per process |
| Vigilance notifications | Alerts are delayed | 1 day | The pass runs at the next interval |

## Recovery objectives

| Objective | Target | Mechanism |
| --- | --- | --- |
| RPO (data) | 24 hours, less before a migration | Daily logical dump plus a pre-migration dump |
| RTO (service) | 1 hour | Rebuild the stack from images and restore the dump |
| RTO (documents) | 4 hours | Bucket mirror restore; documents can also be re-indexed from the source |

## Continuity scenarios

| Scenario | Response |
| --- | --- |
| The AI provider is down or removed | Analyses stay queued or run in degraded mode; the rest of the platform keeps working |
| The data source is unavailable | The last synced data stays readable; the staleness alert fires |
| The database host is lost | Restore into a new host, point `DATABASE_URL` at it, restart |
| The object storage is lost | Restore the mirror; re-index the documents that are missing |
| A key is compromised | Rotate the key, revoke the sessions, review the activity log for the exposure window |

The continuity plan is rehearsed with the restore procedure, because an untested recovery is a
hypothesis.

## Related sections

- [Backup and restore](../10-operations/backup-and-restore.md) for the procedures.
- [Risk register](risk-register.md) for the supplier risks themselves.
- [Incident response](incident-response.md) for the activation of the plan.
