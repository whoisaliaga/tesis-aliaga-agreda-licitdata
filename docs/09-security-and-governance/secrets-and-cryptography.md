# 9.4 Secrets and Cryptography

This page lists every secret the platform uses, how each one is protected, and the
cryptographic choices behind them. The governing policy is [P-08 Cryptography](policies.md).

## Cryptographic inventory

| Purpose | Algorithm / mechanism | Implementation |
|---|---|---|
| Password hashing | Argon2id | `modules/identidad/infrastructure/hasher.py` (`argon2-cffi`) |
| Access and MFA challenge tokens | HMAC-SHA256 JWT (HS256) | `shared/security.py` (`PyJWT`) |
| Refresh and reset tokens | 48 random bytes (`secrets.token_urlsafe`), stored as SHA-256 | `shared/security.py` (`nuevo_token_opaco`, `hash_token`) |
| Secrets at rest (AI keys, TOTP secrets) | Fernet (AES-128-CBC + HMAC-SHA256) with an HKDF-SHA256-derived key | `shared/secrets.py` (`cryptography`) |
| Second factor | TOTP, HMAC-SHA1, RFC 6238 | `shared/totp.py` |
| Transport | TLS 1.2 and 1.3 at nginx, HSTS one year with subdomains | `configs.nginx_tls` in `docker-compose.prod.yml` |
| Backups | `age` public-key encryption (optional, recommended) | `scripts/backup.sh` (`BACKUP_CIFRADO`, `BACKUP_AGE_RECIPIENT`) |

All primitives come from maintained libraries; the only hand-written algorithm is TOTP,
which is a short, fully specified construction covered by `backend/tests/test_totp.py`.

## Secret inventory

| Secret | Used for | Where it lives | Rotation impact |
|---|---|---|---|
| `JWT_SECRET` | Signing access and MFA tokens | Server `.env` | All access tokens become invalid; users refresh or log in again |
| `SECRETS_KEY` | Deriving the encryption key for secrets at rest | Server `.env` | Stored AI keys and TOTP secrets become unreadable; keys must be loaded again and MFA re-enrolled |
| `POSTGRES_PASSWORD` | Database superuser (initialization only) | Server `.env` | Database initialization containers only |
| `DB_APP_PASSWORD` | Least-privilege application role `licitdata_app` | Server `.env` | Re-run `scripts/init_db_role.sql` (idempotent) |
| `DB_EXPORTER_PASSWORD` | Read-only metrics role `licitdata_exporter` | Server `.env` | Same as above |
| `S3_APP_ACCESS_KEY` / `S3_APP_SECRET_KEY` | Bucket-scoped MinIO service account used by the application | Server `.env` | `scripts/minio_service_account.sh` |
| `S3_ACCESS_KEY` / `S3_SECRET_KEY` (MinIO root account) | Object-storage administration: bucket, versioning, lifecycle, backups | Server `.env` | Not given to the application in production |
| `MINIMAX_API_KEY`, `LLMAPI_API_KEY`, `OPENROUTER_API_KEY`, `SUBQ_API_KEY` | AI providers | Server `.env` (preferred) or encrypted in `ia_claves` | See [9.8](ai-security.md) |
| `TELEGRAM_BOT_TOKEN` | Vigilance notifications | Server `.env` | Revoke and reissue in Telegram |
| `GF_SECURITY_ADMIN_PASSWORD` | Grafana administrator | Server `.env` | Grafana login only |
| `SECOP_APP_TOKEN` | Optional application token for the public SECOP datasets | Server `.env` | Data-source quota only |
| TLS private key | HTTPS | Host file mounted read-only (`TLS_KEY_PATH`) | Reissue certificate |

Rules that apply to all of them:

- `.env` is ignored by Git. The pre-commit hook (`.githooks/pre-commit`) blocks any
  staged `.env`, `.pem` or `.key` file and runs `scripts/verificar_secretos.py --arbol`,
  which scans the working tree for high-confidence credential patterns. Without
  `--arbol` the script also scans the Git history. It prints the pattern, file and line,
  never the secret value.
- In the production overlay no secret has a default value. Missing variables make
  `docker compose` fail at interpolation with a message explaining how to generate the
  value (for example `openssl rand -hex 32`).
- Each service receives only the variables it needs; the full `.env` is not injected
  into every container (`docker-compose.prod.yml`).
- `scripts/check_env_produccion.py` validates a production `.env` before the stack starts:
  it lists every missing or unsafe value (not just the first), rejects development
  defaults, checks that `MINIO_IMAGE` is pinned, and fails if the file is readable by
  group or others (it must be `chmod 600`).

## Encryption of secrets at rest

AI keys loaded through the interface and TOTP secrets are encrypted before they are
written to PostgreSQL. `shared/secrets.py` implements the scheme:

```mermaid
flowchart LR
    BASE["Base secret<br/>SECRETS_KEY (or JWT_SECRET fallback)"] --> HKDF["HKDF-SHA256<br/>info = secop:secretos:v1<br/>length = 32 bytes"]
    HKDF --> KEY[Fernet key]
    KEY --> ENC["cifrar(plaintext)"]
    ENC --> DB[(ia_claves / usuarios)]
    DB --> DEC["descifrar(token)"]
    KEY --> DEC
```

Design rationale:

- **Key separation.** The encryption key is never the raw secret. HKDF with a fixed
  domain separator (`info = b"secop:secretos:v1"`) guarantees that the key used for
  encryption differs from any other key derived from the same material. Even if
  `SECRETS_KEY` and `JWT_SECRET` held the same text, the JWT key could not decrypt
  stored secrets. The separator is a frozen cryptographic constant: changing it would
  make every stored secret unreadable.
- **Independent rotation.** Because `SECRETS_KEY` is distinct from `JWT_SECRET`, rotating
  the JWT signing secret does not invalidate encrypted API keys. That is why
  `SECRETS_KEY` is mandatory outside development.
- **Authenticated encryption.** Fernet authenticates the ciphertext; a tampered value
  fails to decrypt and `descifrar` returns `None` instead of garbage.
- **Read fallback.** On decryption, `descifrar` first tries the HKDF-derived key and then
  a plain SHA-256 derivation of the same base secrets. New values are always written with
  the HKDF key.
- **Fallback base.** If `SECRETS_KEY` is empty (development only), `JWT_SECRET` is used
  as the base secret so that the platform still works locally.

## Configuration validation

LicitData refuses to start with an unsafe configuration. `validar_configuracion` in
`shared/config.py` runs inside `create_app` and raises an error listing every problem.

**When it applies.** The check is active when `ENVIRONMENT` is not one of `local`,
`test`, `docker` or `ci`, or when `EXIGIR_SECRETOS=true` (the production overlay sets
it). An unknown or misspelled environment such as `produccionn` enables the check: the
validator fails closed.

**What it rejects.**

| Condition | Reason |
|---|---|
| `JWT_SECRET` or `SECRETS_KEY` empty, shorter than 32 characters, or equal to the development default in `env.example` | Weak or published secrets |
| `EXPOSE_RESET_LINKS=true` | Reset links must never be written to logs in production |
| `COOKIE_SECURE=false` | The refresh cookie requires HTTPS |
| `APP_PUBLIC_URL` starting with `http://` | Generated links must use HTTPS |
| `REDIS_URL` empty | Rate limits and the AI cost quota would be per process and multiply with replicas |
| `S3_ACCESS_KEY` or `S3_SECRET_KEY` equal to the development default | Published object-storage credentials |
| `ALLOWED_HOSTS` equal to `*` | Any `Host` header would be accepted |

Independently, `create_app` refuses to start if `JWT_SECRET` is shorter than 32
characters in any environment.

Exposure of the API surface is tied to the same switch: when production checks are
active, `/docs`, `/redoc` and `/openapi.json` are disabled and the `X-Process-Time-Ms`
header is not emitted (`main.py`).

## Transport security

- nginx terminates TLS with `ssl_protocols TLSv1.2 TLSv1.3` and sends
  `Strict-Transport-Security: max-age=31536000; includeSubDomains`.
- Port 80 redirects to HTTPS. The redirect exception list uses the normalized `$uri`, not
  the raw `$request_uri`, so a path such as `/health/../api/v1/...` cannot slip past the
  redirect and reach the API over plain HTTP. Only the container health check
  (`/health`, which carries no credentials) and the ACME challenge are exempt.
- Inside the stack, traffic between containers travels on private Docker networks.
  Database and object-storage connections are not encrypted, which is acceptable only
  because the `back` network is internal and confined to one host.

## Secret handling in code and logs

- The AI key is never returned by the API; responses carry only a mask showing the last
  four characters (`••••abcd`).
- `JsonFormatter` in `shared/logging.py` redacts `Bearer` tokens and
  `token=`, `api_key=`, `password=`, `secret=`, `authorization=` and `cookie=` values in
  messages and exception traces, and replaces any extra log field whose name matches
  those words with `***`. This is the last barrier against a library error message that
  contains a credential.
- Reset tokens, refresh tokens and TOTP secrets are never logged.

## Rotation guidance

| Event | Action |
|---|---|
| `JWT_SECRET` exposed | Replace it and restart the API; all users must refresh or log in |
| `SECRETS_KEY` exposed | Replace it, restart, load AI keys again (or keep them in `.env`), re-enroll MFA |
| Database or object-storage credentials exposed | Generate new values, re-run `init_db_role.sql` / `minio_service_account.sh`, restart services |
| AI key exposed | Revoke it at the provider, then replace it in `.env` or through the interface |
| Any credential committed or pasted in a chat | Treat as exposed and rotate; run `scripts/verificar_secretos.py` |

Detailed operating steps are part of the [Operations](../10-operations/index.md) section.

## Limitations

- Secrets are stored in a protected `.env` file, not in a secret manager such as Vault or
  SOPS. This is an accepted risk (R-07 in the [risk register](risk-register.md)).
- There is no automated key rotation; rotation is a manual, documented operation.
- Rotating `SECRETS_KEY` has no re-encryption tool: secrets must be re-entered.
