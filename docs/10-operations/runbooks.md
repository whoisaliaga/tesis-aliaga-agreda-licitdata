# Runbooks

One page per failure that has actually happened or is likely to. Each entry states how to confirm
the situation, what to do first, and how to know it is over.

## The API is not answering

**Confirm:** `/health` fails and `docker compose ps` shows the container restarting.

1. Read the last 50 lines of the `api` log.
2. If the failure is a database connection, check `/health/ready`, the `db` container and the pool
   saturation metric.
3. If the failure is a start-up validation error, the log names the setting; the stack refuses to
   start with an invalid configuration on purpose.
4. Restart the service once. Repeated restarts mean a configuration or schema problem, not a blip.

**Done when:** `/health/ready` answers and the error rate returns to its baseline.

## The last sync failed

**Confirm:** the sync history shows a failure, or the "no successful sync" alert fired.

1. Open Administration -> Synchronization to see the recorded error and the window.
2. Distinguish the two phases: listing failures are usually source availability or token problems;
   detail failures are usually a single malformed record.
3. Re-run the window manually. Ingestion is idempotent, so a re-run corrects instead of duplicating.
4. If the source rejects the token, rotate it in the environment and restart the worker.

**Done when:** a sync completes with zero errors and the KPI counts increase.

## Analyses stay queued

**Confirm:** the queue depth metric grows and analyses stay in `pendiente`.

1. Check the `worker` container is running and has not been restarted in a loop.
2. Check the AI provider: the administration screen has a connection test, and a failing key shows
   as a provider error on the analysis row.
3. Check the daily analysis quota: when it is exhausted, new analyses wait by design and the UI says
   so.
4. If the queue is stuck and the provider is healthy, restart the worker; abandoned jobs are
   recovered by the stale-job rule.

**Done when:** queued analyses are claimed and complete.

## Documents do not download

**Confirm:** the document stays in a non-ready state and the row shows an error.

1. Read the error on the document row: an unreachable host, a host outside the allowlist, an
   oversized file, or an unsupported type.
2. Verify the source answers from inside the container, not only from the host.
3. Check object storage: the bucket must exist, the application credentials must be valid, and the
   bucket must have space.
4. Retry the synchronization for that process alone.

**Done when:** the document reaches its ready state and the file opens.

## Vigilance stops notifying

**Confirm:** candidates exist but no Telegram delivery happened.

1. Check the master switch and the working-hours window: outside it, nothing is screened or sent.
2. Check the daily screening cap.
3. Look at the outbox: a delivery with attempts and a last error names the cause, usually an invalid
   token or a chat the bot was removed from.
4. Verify the bot token from the administration screen; the token is never printed in errors.

**Done when:** the outbox shows successful deliveries and the alert count rises.

## The database is filling the disk

1. Identify the growth: metrics, an activity-log query or a table-size query.
2. Confirm retention is running; a stopped worker is the usual cause, since retention runs on each
   cycle.
3. Prune the largest prunable table in batches, never with one unbounded delete.
4. Enlarge the volume or move the bucket to separate storage if documents are the cause.

**Done when:** free space is above the alert threshold and the growth trend is understood.

## A restore is needed

1. Announce the maintenance window and stop `api` and `worker`.
2. Follow [backup and restore](backup-and-restore.md) step by step, recording each step's outcome.
3. Run the smoke test before reopening access.
4. Write the incident record: what was lost, how far back, and what prevents a repeat.

## Related sections

- [Observability](observability.md) for the signals each runbook starts from.
- [Deployment](deployment.md) for the release-side procedures.
