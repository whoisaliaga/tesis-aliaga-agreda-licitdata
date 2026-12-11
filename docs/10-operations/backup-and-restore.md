# Backup and restore

Two things need a backup: the database and the object storage. The database holds every business
decision; the bucket holds the documents those decisions were based on.

## What is backed up

| Target | Contents | Method |
| --- | --- | --- |
| PostgreSQL | The whole database | Logical dump with compression, taken with a consistent snapshot |
| Object storage | Documents, extracted files, avatars | Mirror or versioned replication of the bucket |
| Configuration | Environment files and compose overlays, secrets excluded | Encrypted archive outside the repository |

The bucket is versioned by the setup job, so an overwritten document can be recovered even between
backups.

## Schedule

| Backup | Frequency | Retention |
| --- | --- | --- |
| Database dump | Daily, in the low-traffic window | Rotating, with a monthly kept longer |
| Bucket mirror | Daily | Matches the database retention |
| Pre-migration dump | Before every migration | Kept with the release record |

`scripts/instalar_cron_backup.sh` installs the schedule and the rotation; the rehearsal scripts use
the same code path, so the tested mechanism is the one that runs.

## Backup procedure

1. Take the dump with the provided script; it records the start time, the size, the checksum and the
   file name.
2. Copy it off the host. A backup on the same disk as the database is not a backup.
3. Verify the dump is readable: list its contents or restore it into a scratch database.
4. Record the outcome, including the checksum, in the operations log.

A backup that has never been restored is a hypothesis. That is why the restore is rehearsed.

## Restore procedure

1. Stop `api` and `worker` so nothing writes during the restore.
2. Create the target database (or drop and recreate it) and restore the dump into it.
3. Apply the migrations up to the version the dump was taken at, if the dump is older.
4. Restore the bucket to a matching point in time.
5. Start `api` and `worker` and run the smoke test.
6. Confirm with a login, an opportunity list and a document download before declaring success.

`scripts/restore_test.sh` performs this against a scratch database, and the rehearsal overlay runs
it end to end, including the TLS terminator.

## Objectives

| Objective | Target |
| --- | --- |
| Recovery point | At most one day of data, less when the pre-migration dump applies |
| Recovery time | Under an hour for the database, excluding the bucket mirror |
| Rehearsal | At least once per release cycle, recorded with its outcome |

## What is not backed up

- Redis: it holds caches and counters only, and is rebuilt on start.
- In-flight analyses: they are re-queued, because the worker recovers abandoned jobs.
- Secrets: they live in the environment, outside the backup, and are rotated rather than restored.

## Related sections

- [Data lifecycle](../06-data/data-lifecycle.md) for what is retained and what is pruned.
- [Runbooks](runbooks.md) for the restore-under-pressure procedure.
