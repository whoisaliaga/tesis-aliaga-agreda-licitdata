# Operations

This section is the operator's manual: how to install LicitData, how every setting behaves, how a
deployment is promoted, what the telemetry says, and what to do when something fails.

The platform runs as a Docker Compose stack of small services around one PostgreSQL database.
The same images run in development, rehearsal and production; only the environment file and the
overlay change.

## Contents

| Page | What it covers |
| --- | --- |
| [Installation](installation.md) | Requirements, first boot, first administrator, verification |
| [Configuration reference](configuration-reference.md) | Every environment variable, its default and its effect |
| [Deployment](deployment.md) | Compose overlays, promotion, TLS, migrations and rollback |
| [Observability](observability.md) | Metrics, dashboards, alerts, logs and health checks |
| [Backup and restore](backup-and-restore.md) | What is backed up, how, and how a restore is rehearsed |
| [Runbooks](runbooks.md) | Step-by-step procedures for the failures that happen |
| [Support](support.md) | Contacts, escalation and what to attach to a report |

## Services

| Service | Role | Notes |
| --- | --- | --- |
| `db` | PostgreSQL | The single source of truth |
| `redis` | Cache, counters and rate limits | Not a store of business data |
| `minio` | S3-compatible object storage | Document bytes and avatars |
| `api` | FastAPI application | Stateless; can be restarted at any time |
| `worker` | Ingestion and analysis workers | Claim jobs from the database |
| `web` | Static frontend behind nginx | Serves the SPA and proxies the API |
| `migrate` | One-shot Alembic run | Runs before `api` starts |
| `minio-init` | One-shot bucket setup | Creates the bucket, versioning and lifecycle |

Optional profiles add observability (Prometheus, Grafana, Alloy) and the AI tooling.

## Operational principles

- **Migrations run before the application.** The `migrate` service completes successfully before
  `api` starts; a failed migration stops the stack instead of serving against an old schema.
- **The API is stateless.** Sessions live in the database, cache in Redis, files in object storage.
  Restarting `api` or `web` is always safe.
- **Workers are idempotent.** Every job is claimed with a conditional update, so a crashed worker
  leaves work queued rather than half-done.
- **Secrets come from the environment, never the image.** The stack refuses to start with the
  example secrets when `EXIGIR_SECRETOS` is on.
- **Everything is reversible.** A deploy keeps the previous images and the database is backed up
  before a migration is applied.

## Related sections

- [Development: environment setup](../12-development/environment-setup.md) for a laptop setup.
- [Security and governance](../09-security-and-governance/index.md) for the controls these
  procedures implement.
