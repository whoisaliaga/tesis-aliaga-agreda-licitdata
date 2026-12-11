# 9.5 Application and Infrastructure Hardening

This page covers the controls that are neither authentication nor cryptography: how the
platform handles hostile input and output, how HTTP responses are hardened, and how
containers, networks and the software supply chain are locked down.

## Input handling

LicitData ingests three kinds of untrusted input: HTTP requests from users, documents
from public procurement portals, and files uploaded by analysts. Each has its own
defenses.

### HTTP requests

| Control | Implementation |
|---|---|
| Schema validation of every body and query parameter | Pydantic models in `modules/*/api/schemas.py` |
| Validation errors never echo the submitted value | `_validation_error` in `backend/src/licitdata/shared/errors.py` returns only `loc` and `msg`; the raw `input` is dropped because it may contain a password |
| Unhandled errors reveal nothing internal | `_unhandled` returns a generic message with a correlation id; the stack trace goes only to the log |
| SQL injection | Every query uses `psycopg` parameter binding (`%s`); `backend/tests/test_identidad_sqli_regresion.py` pins regression cases |
| Host header | `TrustedHostMiddleware` with `ALLOWED_HOSTS` (mandatory and not `*` in production) |
| Cross-origin requests | `CORSMiddleware` limited to `CORS_ALLOWED_ORIGINS`, explicit methods and headers |
| Pagination bounds | Page size limited to 1–100 in services and routers |
| Request body size | nginx `client_max_body_size 50m` |

### Downloaded documents

Procurement documents are fetched from public portals referenced in the SECOP data. A
naïve downloader would be a server-side request forgery (SSRF) vector: an attacker who
controls a document URL in the dataset could make the server request internal addresses.
`modules/documentos/application/service.py` prevents this:

```mermaid
flowchart TD
    URL[Document URL] --> S{scheme == https?}
    S -- no --> R1[Reject]
    S -- yes --> H{host in DESCARGA_HOSTS_PERMITIDOS<br/>or a subdomain?}
    H -- no --> R2[Reject]
    H -- yes --> G[GET without following redirects]
    G --> RD{redirect?}
    RD -- yes, count <= 3 --> URL
    RD -- more than 3 --> R3[Reject]
    RD -- no --> B[Stream body]
    B --> M{bytes > DOCUMENTO_MAX_MB?}
    M -- yes --> R4[Cut stream, reject]
    M -- no --> OK[Store in object storage]
```

- Only `https` is accepted.
- The host must equal or be a subdomain of an entry in `DESCARGA_HOSTS_PERMITIDOS`
  (default: `secop.gov.co`, `datos.gov.co`, `colombia.gov.co`, `contratacion.gov.co`,
  `colombiacompra.gov.co`).
- Redirects are followed manually and each hop is revalidated; at most three hops.
- The body is streamed and cut as soon as it exceeds `DOCUMENTO_MAX_MB` (50 MB by
  default), so an oversized file is never loaded whole.
- `DOCUMENTOS_MAX_DESCARGA` (40) bounds how many documents a single synchronization
  fetches.

These rules are covered by `backend/tests/test_documentos_descarga_segura.py`.

### Uploaded files

- Manual document uploads read at most `DOCUMENTO_MAX_MB + 1` bytes
  (`modules/documentos/api/router.py`); a larger file is rejected without being buffered
  in full.
- Avatars accept only JPEG, PNG and WebP up to 2 MB and are stored under a key derived
  from the user id and a content hash (`IdentidadService.actualizar_avatar`).

### Document parsing

Text extraction (`backend/src/licitdata/modules/analisis/application/extractor.py`)
handles PDF, OCR, ZIP and spreadsheet content, which are classic resource-exhaustion
vectors (for example, ZIP bombs). The extractor enforces hard limits:

| Limit | Value |
|---|---|
| ZIP entries per archive | 1,000 |
| Uncompressed bytes per ZIP entry | 64 MiB |
| Total uncompressed bytes per archive | 192 MiB |
| Accumulated text per archive | 4,000,000 characters |
| Nested archive depth | 2 |
| OCR pages per document | 60 (150 DPI, 3 threads, 60 s per page) |
| Spreadsheet rows / characters | 5,000 rows / 200,000 characters |

Parsing runs in the `analisis-worker` container, which has the highest memory limit in
the stack (1,536 MiB, 2 CPUs, 512 PIDs) precisely because it processes untrusted files.

## Output handling

| Risk | Control |
|---|---|
| CSV/formula injection in exports | `celda_segura` in `shared/csv_seguro.py` prefixes with an apostrophe any cell starting with `=`, `+`, `-`, `@`, tab or carriage return |
| Cross-site scripting | React escapes rendered content; the Content Security Policy forbids inline and third-party scripts |
| AI output | Parsed as JSON, validated against a schema, citations checked against the context ([9.8](ai-security.md)) |
| Information leakage in errors | Generic error bodies; per-request timing header disabled in production |
| Secrets in logs | JSON formatter with redaction (`shared/logging.py`) |

## HTTP response hardening

nginx adds the following headers to every response (`frontend/nginx.conf` and the TLS
server block in `docker-compose.prod.yml`). They are repeated inside `location` blocks
that set their own headers, because nginx's `add_header` in a location replaces the
server-level list.

| Header | Value | Purpose |
|---|---|---|
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` (TLS server only) | Forces HTTPS for a year |
| `Content-Security-Policy` | `default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; img-src 'self' data: blob:; font-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'` | Only first-party scripts and connections; no framing |
| `X-Frame-Options` | `DENY` | Clickjacking protection for older browsers |
| `X-Content-Type-Options` | `nosniff` | Prevents MIME sniffing |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Limits URL leakage |
| `Permissions-Policy` | `geolocation=(), microphone=(), camera=()` | Disables unused browser features |

`server_tokens off` hides the nginx version. The CSP allows `'unsafe-inline'` only for
styles; scripts remain strictly first-party, which is the part of the policy that
matters most against script injection.

## Container hardening

| Control | Services | Source |
|---|---|---|
| Non-root user (uid/gid 10001, no shell, no home) | Backend image (api, workers, migrate) | `backend/Dockerfile` |
| `read_only: true` root filesystem with a `tmpfs` at `/tmp` | api, worker, analisis-worker | `docker-compose.yml` |
| `cap_drop: [ALL]` | api, worker, analisis-worker | `docker-compose.yml` |
| `no-new-privileges:true` | api, worker, analisis-worker, web | `docker-compose.yml` |
| Memory, CPU and PID limits | api (768 MiB, 1.5 CPU, 256 PIDs), worker (768 MiB, 1 CPU, 256), analisis-worker (1,536 MiB, 2 CPU, 512), web (128 MiB, 0.5 CPU, 128) | `docker-compose.yml` |
| Docker socket behind an allowlist proxy | `socket-proxy` mounts the socket read-only and exposes only container listing, log reading and network topology; events, images, volumes, exec, `POST` and system info are denied | `docker-compose.yml`, `docker-compose.prod.yml` |

## Network segmentation

```mermaid
flowchart TB
    subgraph front["front 10.89.10.0/24"]
        web
        api
    end
    subgraph back["back 10.89.20.0/24 (internal in production)"]
        db[(db)]
        minio[(minio)]
        redis[(redis)]
        worker
        aw[analisis-worker]
        migrate
    end
    subgraph obs["obs 10.89.30.0/24"]
        prometheus
        grafana
        loki
        alloy
        exporters[postgres / node / blackbox exporters]
    end
    api --- back
    api --- obs
    worker --- obs
    aw --- obs
```

- `web` is attached only to `front` and cannot reach the database, object storage or
  Redis directly.
- In production the `back` network is `internal: true`: data services have no route to
  the internet. Workers reach external sources through `obs`.
- The production overlay removes every published port (`ports: !reset []`) except
  80 and 443 on `web`. Prometheus, Grafana, PostgreSQL, MinIO and the API are reachable
  only from inside the stack.
- Metrics are served on internal ports (9100–9102) outside the public API.

## Least privilege for data services

- **PostgreSQL.** `scripts/init_db_role.sql` (run by the `db-init` service) creates the
  application role `licitdata_app` with `NOSUPERUSER NOCREATEDB NOCREATEROLE` and only
  CRUD privileges on the `public` schema, and a read-only `licitdata_exporter` role with
  `pg_monitor` for metrics. The script is idempotent and realigns privileges if a role
  was altered. The API and workers connect as the application role; the superuser is
  used only by initialization and migrations.
- **MinIO.** `scripts/minio_service_account.sh` creates a service account restricted to
  the application bucket. The root account stays reserved for administration (bucket
  creation, versioning, lifecycle and backups).
- **Grafana.** Administrator credentials are mandatory in production and have no default.

## Supply chain

| Control | Evidence |
|---|---|
| Dependencies installed from lock files | `backend/uv.lock`, `frontend/package-lock.json` |
| Base and service images pinned by version tag and SHA-256 digest | `backend/Dockerfile`, `docker-compose.yml` |
| Dependency vulnerability audit on demand | `make audit` runs `pip-audit` on the exported backend requirements and `npm audit --omit=dev` |
| Static analysis | `make lint` runs `ruff`, `mypy`, TypeScript type checking and ESLint |
| Pre-commit and pre-push hooks | `.githooks/pre-commit` blocks `.env`, `.pem`, `.key` files, runs `ruff` and the secret scanner; `.githooks/pre-push` runs the backend test suite |
| Production compose validation | `make check-prod-compose` (`scripts/check_compose_configuracion.sh`) |

The project has no continuous-integration server; these gates run on developer machines
and are made mandatory by the change procedure ([9.16](procedures-and-registers.md)).

## Limitations

- The `web` container does not drop capabilities beyond `no-new-privileges`.
- Database and object-storage traffic inside the host is not encrypted.
- Malware scanning of uploaded and downloaded files is not performed; the controls are
  type, size and parser limits.
- Dependency audits are not scheduled automatically.
