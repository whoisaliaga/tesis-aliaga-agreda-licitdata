# Security testing

This page summarises how the security properties of LicitData are verified. The threat
model, the controls themselves and the governance framework are documented in
[Security and governance](../09-security-and-governance/index.md); this page answers a
narrower question: which evidence shows that each control works, and how is that evidence
reproduced.

Verification happens on four layers:

1. **Automated regression tests** that pin each control in the backend and frontend suites.
2. **Static and supply-chain analysis** of the source and the dependency sets.
3. **Secret scanning** of the working tree and of the Git history.
4. **Stack-level scripts** that check a running deployment: the smoke test and the
   rehearsals of the production configuration.

## Controls pinned by automated tests

| Control | What the test asserts | Test |
| --- | --- | --- |
| Authorisation on every route | Each endpoint in the OpenAPI document is classified as public, session, `analista`, `admin` or `superadmin`; anonymous calls to private routes get 401; lower roles get 403; public routes answer without a session; an unclassified endpoint fails the suite | `test_matriz_autorizacion.py`, `test_autorizacion_matriz.py` |
| Login and token abuse | Rate limits on login (per IP and per IP plus email), refresh, forgot-password and reset; limits shared through Redis | `test_identidad_api.py`, `test_ratelimit.py`, `test_redis.py`, `test_ratelimit_redis.py` |
| Session integrity | Refresh tokens rotate and a reused token is rejected | `test_identidad_service.py`, `test_identidad_regresion.py` |
| Second factor | TOTP generation, verification and enforcement for privileged accounts | `test_totp.py`, `test_identidad_mfa.py` |
| Password policy | Minimum length and composition rules | `test_identidad_dominio.py` |
| SQL injection | Injection payloads on identity and search inputs are harmless | `test_identidad_sqli_regresion.py`, `test_licitaciones_integration.py` |
| Server-side request forgery and resource exhaustion in downloads | HTTPS only, allow-listed hosts, at most three revalidated redirects, streaming cut at the size limit | `test_documentos_descarga_segura.py` |
| Upload bounds | Manual upload reads at most the configured size plus one byte and rejects larger files before they reach the service | `test_documentos_api.py` |
| Archive bombs | Nested ZIP extraction with depth and size guards | `test_extractor.py` |
| CSV formula injection | Cells starting with `=`, `+`, `-`, `@`, tab or carriage return are neutralised | `test_licitaciones_api.py` |
| Information disclosure | `/docs`, `/redoc`, `/openapi.json` and the timing header are disabled outside local environments | `test_endurecimiento_http.py` |
| Transport security | HTTP is redirected to HTTPS and security headers are present | `test_redireccion_https.py` |
| Secure configuration | The application refuses to start with missing, default or short secrets, or with recovery links exposed; the production `.env` checker lists every problem and requires restrictive file permissions | `test_configuracion_segura.py`, `test_check_env_produccion.py` |
| Deployment coherence | Every service in the production Compose file receives the variables the backend configuration requires | `test_check_compose_configuracion.py` |
| Secrets at rest | The AI provider key is stored encrypted and never returned by the API | `test_configuracion_ia.py`, `test_configuracion_segura.py` |
| Secret leakage to third parties | The Telegram client never includes its token in errors or logs | `test_vigilancia_telegram.py` |
| Operational credential hygiene | The load-baseline tool refuses to run without credentials and refuses a password passed as a process argument | `test_scripts_operacion.py` |
| Abuse of AI spending | Actions that spend AI tokens require at least `analista`; regeneration is subject to an atomic quota | `test_matriz_autorizacion.py`, `test_ratelimit_redis.py` |
| Front-end access control | Route guards hide administration pages from analysts | `shared/auth/guards.test.tsx`, `e2e/permisos.spec.ts`, `e2e/permisos-roles.spec.ts` |

Each test is a regression barrier: removing or weakening the control makes the suite fail.

## Static analysis

- **`ruff` with the `S` rule set** (Bandit-derived security rules) over the backend sources
  and tests, plus `B` (likely bugs) and `C90` (complexity, maximum 15). A finding is fixed
  or justified in a `# noqa` comment. The global exception `S608` is justified in
  `backend/pyproject.toml` and covered by the SQL-injection regression tests listed above.
- **`mypy`** over `backend/src`, which catches contract errors between layers.
- **`tsc` in strict mode** and **`eslint`** over `frontend/src`.

## Supply-chain analysis

- Dependencies are installed from committed lock files (`backend/uv.lock`,
  `frontend/package-lock.json`).
- `make audit` runs `pip-audit` over the frozen production export of the backend lock file
  and `npm audit --omit=dev` over the frontend. Development tooling does not reach the
  browser bundle or the backend image and is not part of the gate.
- The backend image installs its build tool from `backend/requirements-tools.txt` and its
  runtime dependencies from a hash-verified export, both with `pip install --require-hashes`.
- Base images are pinned by tag and digest in the Dockerfiles and Compose files.

## Secret scanning

`scripts/verificar_secretos.py` searches for high-confidence credential formats: Git hosting
access tokens, AWS access keys, OpenAI-compatible keys, Slack tokens, JSON Web Tokens and
private-key headers. It reports pattern, file and line without printing the value, and exits
with 1 when it finds something.

- `--arbol` scans only the working tree; the `pre-commit` hook runs it this way on every
  commit.
- Without arguments it also scans the Git history.

The `pre-commit` hook additionally rejects any staged `.env`, `.pem` or `.key` file.

## Stack-level verification

### Smoke test of a running stack

`scripts/smoke_stack.sh [API_URL] [WEB_URL]` checks the invariants that the deployment
configuration must guarantee. It only reads, except for a login with a disposable
credential and the upload of a temporary 2 MB file.

| Group | What it checks |
| --- | --- |
| Published ports | Data and observability ports listen only on loopback |
| Health | The API answers behind nginx without leaking headers |
| Authentication | Login works with the expected responses |
| Document upload | The upload limit of nginx matches the backend limit (no premature 413) |
| Search and analysis | Search answers and an analysis is processed |
| Prometheus | The lifecycle API is not exposed and the services are scraped |
| Observability | Alloy does not mount the Docker socket and Loki receives logs |
| Database role | The application connects to PostgreSQL with a role that is not a superuser |
| Password recovery | Recovery tokens do not appear in the logs |
| Rate limit per real IP | The per-IP limit cannot be bypassed with a forged `X-Forwarded-For` |

The rate-limit check leaves the host's IP limited for five minutes, so the script runs
last in any sequence.

### Rehearsals of the production configuration

Two scripts exercise production-only paths on a workstation without touching the
development stack:

- `scripts/rehearsal_tls.sh` starts the production overlay in its own Compose project with
  a short-lived self-signed certificate (or a supplied certificate) and checks HTTPS, the
  80-to-443 redirect, the security headers, the accepted TLS versions and that the API
  surface is closed.
- `scripts/rehearsal_backup_externo.sh` starts a second MinIO as an external backup
  destination, runs the backup with `BACKUP_REMOTE`, checks that the copy arrives, that the
  checksum matches and that the remote dump restores.

The procedures are described in [Operations](../10-operations/index.md).

## Not performed

| Activity | Status |
| --- | --- |
| Independent penetration test | Not performed. The verification above is internal, with the project's own tooling |
| Dynamic application security testing (DAST) of the running stack | Not performed |
| Review of a live TLS deployment with a real certificate and domain | Not performed; the configuration is verified by the TLS rehearsal |

These gaps are also listed in [Limitations](limitations.md).
