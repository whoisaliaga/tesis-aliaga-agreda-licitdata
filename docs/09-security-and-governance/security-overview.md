# 9.1 Security Overview

This page gives the big picture: what LicitData protects, where the trust boundaries
are, and which layer of the system is responsible for each family of controls. The
following pages go into each family in detail.

## What is being protected

| Asset | Why it matters | Main controls |
|---|---|---|
| User accounts and sessions | They grant access to all commercial analysis and to administration | Argon2id hashes, short-lived JWT, rotating refresh tokens, TOTP, rate limits ([9.2](authentication-and-sessions.md)) |
| Role assignments | A role change is a privilege change | Server-side role checks, superadmin-only management of privileged accounts, audit events ([9.3](authorization-and-audit.md)) |
| AI provider API keys | A leaked key costs money and exposes the provider account | Environment-first key model, Fernet encryption with an HKDF-derived key, masking ([9.4](secrets-and-cryptography.md), [9.8](ai-security.md)) |
| Procurement documents and extracted text | Large, third-party, potentially hostile files | HTTPS-only downloads from an allowlist, size limits, ZIP limits, object storage on an internal network ([9.5](hardening.md)) |
| AI analyses and human reviews | They capture the commercial reasoning of the organization | Stored with model, prompt version, tokens and reviewer; access limited to authenticated users |
| Audit records | They support accountability and incident investigation | Append-only writes from the service layer, configurable retention ([9.3](authorization-and-audit.md)) |
| Profile data | Personal data of platform users | Minimal fields, authenticated access only ([9.7](data-protection.md)) |

## Security architecture

The deployment is a Docker Compose stack (`docker-compose.yml` plus the production
overlay `docker-compose.prod.yml`). Only the nginx `web` container publishes ports in
production (80 and 443). Everything else lives on internal networks.

```mermaid
flowchart LR
    subgraph Internet
        U[Browser]
        SECOP[SECOP II datasets<br/>and document portals]
        LLM[External LLM provider]
        TG[Telegram API]
    end

    subgraph front["front network"]
        WEB[web - nginx<br/>TLS, headers, CSP]
        API[api - FastAPI]
    end

    subgraph back["back network (internal in production)"]
        DB[(PostgreSQL)]
        S3[(MinIO object storage)]
        R[(Redis)]
    end

    subgraph workers["workers"]
        W[worker<br/>sync and retention]
        AW[analisis-worker<br/>parsing, OCR, AI]
    end

    U -- HTTPS --> WEB --> API
    API --> DB
    API --> S3
    API --> R
    W --> DB
    AW --> DB
    AW --> S3
    W -- HTTPS --> SECOP
    AW -- HTTPS allowlist --> SECOP
    AW -- HTTPS --> LLM
    W -- HTTPS --> TG
    API -- HTTPS allowlist --> SECOP
    API -- key test --> LLM
```

The API also reaches the outside world in two narrow cases: on-demand document and
bidder synchronization for a single process (subject to the same download allowlist),
and the validation call that tests an AI key before it is stored.

The `back` network is declared `internal: true` in `docker-compose.prod.yml`, so the
database, the object storage and Redis have no route to the internet. Services that
must reach external systems (the API and the workers) are also attached to the `front`
and `obs` networks.

## Control layers

| Layer | Responsibility | Where |
|---|---|---|
| Edge (nginx) | TLS 1.2/1.3 termination, HTTP to HTTPS redirect, HSTS, Content Security Policy and other security headers, request body cap (50 MB), `server_tokens off` | `frontend/nginx.conf`, `configs` block in `docker-compose.prod.yml` |
| Application entry | Startup configuration validation, trusted hosts, CORS allowlist, interactive API docs disabled outside development | `backend/src/licitdata/main.py`, `shared/config.py` |
| Identity | Authentication, sessions, MFA, password policy, rate limiting | `modules/identidad/`, `shared/security.py`, `shared/totp.py`, `shared/ratelimit.py` |
| Authorization | Role checks in every router and service | `modules/identidad/domain/models.py` (`Rol`), routers under `modules/*/api/` |
| Domain services | Input validation, safe downloads, ZIP limits, CSV neutralization, AI output validation | `modules/documentos/`, `modules/analisis/application/extractor.py`, `shared/csv_seguro.py`, `modules/ia/application/validacion.py` |
| Persistence | Parameterized SQL, least-privilege database role, encrypted secrets at rest | `modules/*/infrastructure/repository.py`, `scripts/init_db_role.sql`, `shared/secrets.py` |
| Runtime | Unprivileged user, read-only root filesystem, dropped capabilities, `no-new-privileges`, memory/CPU/PID limits | `backend/Dockerfile`, `docker-compose.yml` |
| Observability | Structured JSON logs with secret redaction, Prometheus metrics, Docker socket behind an allowlist proxy | `shared/logging.py`, `shared/metrics.py`, `socket-proxy` service |
| Process | Pre-commit secret scan, lint, tests, dependency audit, production `.env` validation | `.githooks/`, `scripts/verificar_secretos.py`, `Makefile` (`audit`, `lint`, `test`), `scripts/check_env_produccion.py` |

## Request lifecycle from a security point of view

```mermaid
sequenceDiagram
    participant B as Browser
    participant N as nginx (web)
    participant A as FastAPI (api)
    participant S as Service layer
    participant D as PostgreSQL

    B->>N: HTTPS request with Bearer access token
    N->>N: TLS, security headers, body size cap
    N->>A: Proxy (X-Forwarded-For set by nginx)
    A->>A: TrustedHost + CORS middleware
    A->>A: get_current_user: verify JWT signature, issuer, audience, type
    A->>D: Load user, reject if inactive
    A->>S: Call use case with the actor
    S->>S: Role and target checks (Rol.puede_gestionar, es_privilegiado)
    S->>D: Parameterized SQL
    S-->>A: Result or domain error
    A->>D: Activity log entry for audited routes (middleware)
    A-->>B: JSON response (no raw input echoed in validation errors)
```

The API trusts `X-Forwarded-For` only from the fixed nginx address: the API command in
`docker-compose.yml` uses `--proxy-headers --forwarded-allow-ips=10.89.10.200`. This
matters because the client IP is the key for several rate limits.

## Security verification in the test suite

Security behavior is pinned by automated tests in `backend/tests/`. The most relevant
ones are:

| Test module | What it proves |
|---|---|
| `test_matriz_autorizacion.py`, `test_autorizacion_matriz.py` | Every endpoint in the OpenAPI catalog returns 401 without a session and 403 to roles below its minimum role |
| `test_endurecimiento_http.py`, `test_redireccion_https.py` | HTTP hardening and HTTPS redirect behavior |
| `test_configuracion_segura.py`, `test_check_env_produccion.py` | Unsafe production configurations are rejected |
| `test_identidad_sqli_regresion.py` | SQL injection regression cases on identity queries |
| `test_identidad_mfa.py`, `test_totp.py` | TOTP generation, verification and the MFA login flow |
| `test_ratelimit.py`, `test_ratelimit_redis.py` | Rate limiter windows, bounds and fail-closed behavior |
| `test_documentos_descarga_segura.py` | Download scheme, host allowlist, redirects and size limits |
| `test_logging_json.py` | JSON log format and redaction of sensitive values |
| `test_configuracion_ia.py`, `test_ia.py` | AI key handling, provider policy and output validation |

See [Quality](../08-quality/index.md) for how the suite is organized and executed.

## Known limitations

These limitations are part of the current design and are tracked as risks in the
[risk register](risk-register.md):

- **TLS depends on the deployer.** The production overlay mounts a certificate from
  `TLS_CERT_PATH` and `TLS_KEY_PATH`; it does not issue one. Local development uses HTTP.
- **No outbound email.** Password recovery is administrator-mediated. The
  `LogNotificador` (`modules/identidad/infrastructure/notificador.py`) refuses to send a
  reset link unless `EXPOSE_RESET_LINKS=true`, which the production validation forbids.
- **MFA is opt-in.** TOTP is available to every account but not enforced by the code for
  privileged roles; the access-control policy requires it organizationally.
- **No continuous integration.** Quality and security gates run locally through Git
  hooks and `make` targets; dependency audits are on demand (`make audit`).
- **Single host.** There is no high availability; continuity relies on backups and a
  documented rebuild.
- **Secrets in a file.** Deployment secrets live in the server `.env` (permissions
  checked by `scripts/check_env_produccion.py`), not in a dedicated secret manager.
- **No alerting rules.** `observability/prometheus/rules.yml` contains recording rules
  only; it does not fire alerts.
- **Object-storage image from a third-party mirror.** The MinIO image is configurable
  (`MINIO_IMAGE`); the development default in `docker-compose.yml` is a tag on a
  third-party registry, and `env.production.example` pins a digest on the same mirror.
  `scripts/check_env_produccion.py` requires the variable and warns unless it is pinned
  by digest. All other images are pinned by tag and digest in `docker-compose.yml`.
