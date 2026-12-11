# Configuration reference

All configuration comes from the environment, read once at start-up. `env.example` documents the
development values and `env.production.example` the production ones.

## Core

| Variable | Default | Effect |
| --- | --- | --- |
| `ENVIRONMENT` | `local` | Enables the safety checks of `staging` and `production` |
| `EXIGIR_SECRETOS` | `true` in production | Refuses to start with example secrets |
| `DATABASE_URL` | — | Connection string of the application user |
| `DB_APP_USER` / `DB_APP_PASSWORD` | `licitdata_app` | Application role, no DDL rights |
| `DB_EXPORTER_USER` / `DB_EXPORTER_PASSWORD` | `licitdata_exporter` | Read-only role for metrics |
| `JWT_SECRET` | — | Signs access tokens; rotating it logs everyone out |
| `SECRETS_KEY` | — | Envelope key for encrypted secrets |
| `REDIS_URL` | — | Cache, counters and rate limits |
| `APP_PUBLIC_URL` | — | The public origin; used for links and CORS |
| `CORS_ALLOWED_ORIGINS` | the public URL | Allowed browser origins |
| `ALLOWED_HOSTS` | — | Host header allowlist |
| `COOKIE_SECURE` | `false` | Marks the refresh cookie `Secure`; must be `true` behind TLS |
| `DB_POOL_MAX` | — | Connection pool size per process |
| `LOG_LEVEL` / `LOG_FORMAT` | `info` / `json` | Logging |

## Storage

| Variable | Default | Effect |
| --- | --- | --- |
| `S3_ACCESS_KEY` / `S3_SECRET_KEY` | — | Root credentials used by the setup job |
| `S3_APP_ACCESS_KEY` / `S3_APP_SECRET_KEY` | `licitdataapp` | Credentials the application uses |
| `STORAGE_BUCKET` | `documentos-licitdata` | Bucket for documents and avatars |
| `DOCUMENTO_MAX_MB` | — | Largest single document accepted |
| `DOCUMENTOS_MAX_DESCARGA` | — | Documents indexed per process |
| `DESCARGA_HOSTS_PERMITIDOS` | `-secop.gov.co` | Host allowlist for outbound downloads |

## Ingestion

| Variable | Default | Effect |
| --- | --- | --- |
| `SECOP_BASE_URL` | the SECOP API | Data source endpoint |
| `SECOP_APP_TOKEN` | — | Application token of the data source |
| `SYNC_DIAS_ATRAS` | — | Window of the first sync |
| `SYNC_INTERVAL_HOURS` | — | How often the worker syncs |
| `SYNC_ENABLED` | `true` | Turns the scheduler off without stopping the worker |

## Sessions, audit and retention

| Variable | Default | Effect |
| --- | --- | --- |
| `AUTH_EVENTOS_RETENCION_DIAS` | `365` | Authentication event retention |
| `ACTIVIDAD_RETENCION_DIAS` | `180` | Activity log retention |
| `TOKENS_RETENCION_DIAS` | `30` | Refresh and reset token retention |
| `REFRESH_REUSE_GRACE_SECONDS` | — | Window in which a rotated refresh token is tolerated |
| `PASSWORD_MIN_LENGTH` / `PASSWORD_REQUIERE_MIXTA` | — | Published password policy |
| `EXPOSE_RESET_LINKS` | `false` | Returns recovery links to the administrator |

## Vigilance

| Variable | Default | Effect |
| --- | --- | --- |
| `VIGILANCIA_ENABLED` | `false` | Master switch |
| `VIGILANCIA_ZONA` | `America/Bogota` | Time zone of the working-hours window |
| `VIGILANCIA_HORA_INICIO` / `VIGILANCIA_HORA_FIN` | `08:00` / `18:00` | Window boundaries |
| `VIGILANCIA_DIAS` | Monday to Friday | Days the pipeline runs |
| `VIGILANCIA_INTERVALO_MINUTOS` | — | Pass frequency |
| `VIGILANCIA_MAX_SCREENINGS_DIA` | — | Daily AI screening cap |
| `VIGILANCIA_LOTE` | — | Candidates per pass |
| `VIGILANCIA_AREA_CODIGOS` | — | Restrict by business area |
| `VIGILANCIA_KEYWORDS` | — | Candidate keywords |
| `VIGILANCIA_MONTO_MINIMO` | — | Minimum amount |
| `VIGILANCIA_UMBRAL` | — | Score to notify |
| `TELEGRAM_ENABLED` | `false` | Delivery channel |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | — | Channel credentials |
| `TELEGRAM_MAX_INTENTOS` | — | Outbox retries |

## AI providers

| Variable | Effect |
| --- | --- |
| `MINIMAX_API_KEY`, `LLMAPI_API_KEY`, `OPENROUTER_API_KEY`, `SUBQ_API_KEY` | A key set here wins over the key stored from the UI and locks that provider in the interface |

## Observability

| Variable | Effect |
| --- | --- |
| `PROMETHEUS_RETENTION`, `PROMETHEUS_RETENTION_SIZE` | Metrics retention |
| `PROMETHEUS_PUERTO` | Metrics port |
| `GF_SECURITY_ADMIN_USER`, `GF_SECURITY_ADMIN_PASSWORD`, `GF_SERVER_ROOT_URL` | Grafana |

## Validation

Two scripts check a configuration before it is used:

```bash
bash scripts/check_compose_configuracion.sh      # compose structure and consistency
uv run python scripts/check_env_produccion.py    # production environment checks
```

They fail on example secrets, missing required values and the mix-ups that are easy to make when
copying an environment file.

## Related sections

- [Deployment](deployment.md) for how these values differ per environment.
- [Security: secrets and cryptography](../09-security-and-governance/secrets-and-cryptography.md)
  for what each secret protects.
