# Installation

## Requirements

| Item | Minimum | Notes |
| --- | --- | --- |
| Docker Engine with Compose v2 | 24 | The stack is compose-based |
| RAM | 4 GB | 8 GB recommended when observability and AI tooling run |
| Disk | 20 GB | The dataset, documents and backups grow with use |
| Outbound network | SECOP API, the AI provider, Telegram (if enabled) | Optional: an object storage reachable from the containers |

No Python or Node toolchain is needed to run the stack; only to work on the code
([see development](../12-development/environment-setup.md)).

## Install

```bash
git clone <repository-url> licitdata
cd licitdata
cp env.example .env          # then edit the secrets and the public URL
make up                      # build and start the stack
```

`make up` uses the base compose file plus the development overlay. It brings up `db`, `redis`,
`minio`, runs the migrations and the bucket setup, then starts `api`, `worker` and `web`.

## Verify

1. `docker compose ps` shows `db`, `redis`, `minio` and `api` healthy, `web` up, and the one-shot
   services exited with code 0.
2. `curl -sf http://localhost:5099/health` answers; `/health/ready` confirms the database and the
   dependencies.
3. The web interface answers on `http://localhost:8183`.
4. The API documentation is served by the backend at `/docs`.

## First administrator

```bash
make crear-admin EMAIL=admin@example.com
```

The command creates the account with the top role and prints the generated password once. Change
it on first login. Further accounts are created from Administration -> Users.

## Load data

| Goal | Command |
| --- | --- |
| First ingestion of the last window | `make up` (the worker starts it) or Administration -> Synchronization |
| A specific window | `SYNC_DIAS_ATRAS=30 make up` |
| Demonstration data | `make qa-seed` |

`make qa-seed` creates the QA accounts and a handful of tenders in known states; it is for
demonstration and end-to-end testing, never for a real deployment.

## Optional profiles

| Profile | Adds |
| --- | --- |
| `observability` | Prometheus, Grafana, Alloy log shipping |
| `ia` | The local AI tooling profile |

```bash
make up-all        # core + observability + ia
make up-obs        # core + observability
```

## Endpoints after installation

| Service | Default address |
| --- | --- |
| Web | `http://localhost:8183` |
| API | `http://localhost:5099` |
| API docs | `http://localhost:5099/docs` |
| Grafana | `http://localhost:3000` (observability profile) |
| Prometheus | `http://localhost:9090` (observability profile) |
| MinIO console | `http://localhost:9201` |

## Common installation problems

| Symptom | Cause | Fix |
| --- | --- | --- |
| The stack exits at `migrate` | The database is not ready or the schema conflicts | Read the `migrate` logs; the API never starts on a failed migration |
| `permission denied` on a volume | The host user cannot write the bind mount | Adjust ownership or use the named volumes |
| The API answers 503 | The database or the storage is unreachable | Check `/health/ready` and the service logs |
| Login redirects immediately | The refresh cookie is not being set | The browser is not using the configured `APP_PUBLIC_URL` over the expected scheme |
| Documents never download | The host allowlist rejected the URL | See `DESCARGA_HOSTS_PERMITIDOS` |

## Related sections

- [Configuration reference](configuration-reference.md) for every setting.
- [Deployment](deployment.md) for a server installation.
