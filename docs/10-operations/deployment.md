# Deployment

## Overlays

| File | Purpose |
| --- | --- |
| `docker-compose.yml` | The base stack, safe defaults, what every environment shares |
| `docker-compose.dev.yml` | Local development: published ports, hot reload |
| `docker-compose.prod.yml` | Server: no published database or storage ports, restart policies, resource limits |
| `docker-compose.rehearsal.yml` | Rehearsal: the production shape with a throwaway data directory |
| `docker-compose.test.yml` | Ephemeral services for the integration suite |

`make up` combines the base with the development overlay; `make up-prod` combines the base with the
production overlay after checking it.

## Promotion

1. **Build and tag** the images from the commit to deploy.
2. **Back up** the database and the bucket listing; record the tag in the release record.
3. **Check the configuration:** `bash scripts/check_compose_configuracion.sh` and the production
   environment check must pass.
4. **Apply migrations:** the `migrate` service runs `alembic upgrade head` and must exit 0. The
   `api` service is ordered after it, so a failed migration keeps the previous version serving.
5. **Start the new images:** `make up-prod`.
6. **Smoke test:** `/health/ready`, a login, one opportunity list and one document download.
7. **Watch** the error rate, the latency and the queue depth for the agreed window.

## TLS

TLS terminates in front of the stack. When the platform serves its own terminator, the nginx in the
`web` image is configured with the certificate pair mounted by the rehearsal overlay, and
`COOKIE_SECURE=true` plus the `https` public URL are mandatory. Behind an external proxy the
`X-Forwarded-*` headers must be preserved, and the same two settings still apply.

## Rollback

| Situation | Action |
| --- | --- |
| The new images fail to start | Re-tag the previous images and `make up-prod` again |
| The migration succeeded but the application fails | Roll back the images; migrations are additive, so the previous version still runs |
| A migration must be undone | Alembic downgrade is available only for reversible migrations; the irreversible ones refuse and the recovery is a restore |

The rule that makes rollback safe is that a migration is applied only when the previous application
version can still run against the new schema. Additive changes are preferred for that reason.

## Resource notes

- The API and the workers are small; the database and object storage dominate memory.
- `POSTGRES_SHARED_BUFFERS`, `POSTGRES_WORK_MEM` and `POSTGRES_EFFECTIVE_CACHE_SIZE` are exposed as
  settings rather than left to the image default, because the search performance depends on them.
- `DB_POOL_MAX` limits the connections per process; the sum across API and worker processes must
  stay below `POSTGRES_MAX_CONNECTIONS`.

## Release record

Every promotion appends to the release record: the version, the commit, the operator, the applied
migrations, the smoke-test result and the rollback tag. The record is what makes an incident review
possible months later.

## Related sections

- [Installation](installation.md) for a first deployment.
- [Runbooks](runbooks.md) for what to do when a step fails.
- [Quality: acceptance testing](../08-quality/acceptance-testing.md) for the verification walkthrough.
