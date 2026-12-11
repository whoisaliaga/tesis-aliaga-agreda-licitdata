# 9.2 Authentication and Sessions

Authentication lives in the `identidad` module (`backend/src/licitdata/modules/identidad/`)
with cryptographic primitives in `backend/src/licitdata/shared/security.py`,
`shared/totp.py` and `shared/secrets.py`. This page describes how a user proves who they
are, how a session is kept alive, and how the platform resists credential attacks.

## Design summary

| Concern | Mechanism | Default | Configuration |
|---|---|---|---|
| Password storage | Argon2id (`argon2-cffi` defaults) | — | — |
| Password policy | Minimum length, maximum length 128, optional letters+digits | 12 characters, mixed off | `PASSWORD_MIN_LENGTH` (8–64), `PASSWORD_REQUIERE_MIXTA` |
| Access token | JWT HS256 with `iss`, `aud`, `type`, `sub`, `rol`, `sid` | 15 minutes | `ACCESS_TOKEN_MINUTES`, `JWT_SECRET` |
| Refresh token | Opaque random token, stored as SHA-256 hash, rotated on every use | 30 days | `REFRESH_TOKEN_DAYS` |
| Refresh transport | `HttpOnly`, `SameSite=Lax`, path `/api/v1/auth`, `Secure` when enabled | Cookie `licitdata_refresh` | `COOKIE_NAME`, `COOKIE_SECURE` |
| Reuse detection | Replaying a rotated refresh token revokes all sessions of the user | 10-second grace | `REFRESH_REUSE_GRACE_SECONDS` |
| Second factor | TOTP (RFC 6238), SHA-1, 6 digits, 30-second step, ±1 step tolerance | Opt-in | — |
| Recovery | Administrator-issued temporary password or one-use link | Link valid 30 minutes | `RESET_TOKEN_MINUTES` |
| Brute-force protection | Sliding-window rate limits, Redis-backed, fail closed | See table below | `REDIS_URL` |

## Why two tokens

The platform splits a session into a short-lived **access token** and a long-lived
**refresh token**. The split is a deliberate trade-off:

- The access token is a signed JWT verified without a database round trip for the
  signature check. It travels in the `Authorization: Bearer` header and is held in
  memory by the frontend, so it is not sent automatically by the browser and is not
  exposed to cross-site request forgery.
- The refresh token is an opaque value with no meaning outside the database. It travels
  only in an `HttpOnly` cookie scoped to `/api/v1/auth`, so JavaScript cannot read it and
  the browser sends it only to the authentication endpoints.
- Revoking a session revokes its refresh token immediately. An access token that was
  already issued stays valid until it expires (at most 15 minutes by default). This is
  the accepted cost of stateless access tokens; it is bounded by the short lifetime and
  partly offset by the user check described next.

`get_current_user` (`modules/identidad/api/dependencies.py`) decodes the token and then
loads the user from PostgreSQL on every request. A deactivated user is rejected at once,
even with a valid access token, and the role applied to the request is the role stored
in the database, not the role copied into the token.

## Access token

`crear_access_token` in `shared/security.py` issues an HS256 JWT with:

| Claim | Value |
|---|---|
| `sub` | User UUID |
| `email`, `rol` | Informational copies of the user's email and role |
| `type` | `access` (MFA challenge tokens use `mfa`, so one cannot be used as the other) |
| `iss` / `aud` | `licitdata` / `licitdata-api` |
| `iat` / `exp` | Issue time and expiry |
| `sid` | Session identifier, which lets the audit middleware attribute a request to a session without a database lookup |

`decodificar_access_token` verifies signature, algorithm, issuer and audience, and
rejects any token whose `type` is not `access`. `JWT_SECRET` must be at least 32
characters; `create_app` in `main.py` refuses to start otherwise.

## Login flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant R as router_auth.py
    participant L as Rate limiters
    participant S as IdentidadService
    participant D as PostgreSQL

    B->>R: POST /api/v1/auth/login {email, password}
    R->>L: retry_after(login:IP:email), retry_after(login_ip:IP)
    alt limit reached
        R-->>B: 429 "Demasiados intentos"
    end
    R->>S: login()
    S->>D: Find user by normalized email
    alt unknown email
        S->>S: Verify against a dummy Argon2 hash (equalize timing)
        S->>D: auth_eventos: login, failed
        S-->>R: CredencialesInvalidas
        R->>L: record_failure (both keys)
        R-->>B: 401 generic message
    else wrong password or inactive
        S->>D: auth_eventos: login, failed
        R-->>B: 401 generic message
    else MFA enabled
        S->>D: auth_eventos: login_mfa_desafio
        S-->>B: {challenge} (5-minute MFA token)
    else success
        S->>D: Create refresh token (hash), new session id
        S->>D: auth_eventos: login, success
        R-->>B: {access_token, usuario} + Set-Cookie refresh
    end
```

Three details reduce information leakage:

- **Uniform error.** Unknown email, wrong password and inactive account all produce the
  same "invalid credentials" error.
- **Timing equalization.** For an unknown email, `Argon2Hasher.verificar_dummy`
  (`modules/identidad/infrastructure/hasher.py`) verifies the password against a decoy
  hash so that response time does not reveal whether the account exists.
- **Normalized keys.** The email is trimmed and lowercased before lookup and before
  building the rate-limit key, so case variations do not bypass the limit.

## Refresh token rotation and reuse detection

Every call to `POST /api/v1/auth/refresh` consumes the presented refresh token and
issues a new one (`IdentidadService.refresh`). The old row is marked revoked and linked
to its replacement (`replaced_by`). The session identifier is carried over, so a session
keeps its identity and its duration statistics across rotations.

```mermaid
stateDiagram-v2
    [*] --> Active: login / MFA login
    Active --> Rotated: refresh (atomic revoke + new token)
    Active --> Revoked: logout, session closed, password change
    Active --> Expired: expires_at reached
    Rotated --> [*]: replay within grace window -> 401 only
    Rotated --> AllSessionsRevoked: replay after grace window
    AllSessionsRevoked --> [*]: auth_eventos refresh_reuse
```

The rules are:

1. The token is looked up by its SHA-256 hash; the raw value is never stored.
2. If the row is revoked **and** has a replacement, the request is a replay. Within
   `REFRESH_REUSE_GRACE_SECONDS` (10 seconds by default) it is treated as a benign race
   between two tabs and simply rejected. After the grace window it is treated as theft:
   every session of the user is revoked and a `refresh_reuse` failure event is recorded.
3. A token revoked without a replacement (logout, closed session, password change) is
   rejected without side effects.
4. Revocation is atomic (`revocar_refresh_si_activo`): when two refresh calls race, only
   one wins.
5. An expired token or an inactive user ends the session; the response clears the cookie.

Revoked and expired tokens are kept for `TOKENS_RETENCION_DIAS` (30 days) so that replay
of a recently rotated token can still be detected, and are then purged by the daily
retention job (`workers/sync_diario.py`, `depurar_identidad`).

## Session management

A user can see and close their sessions from the profile page. The endpoints live under
`/api/v1/auth/sesiones` because the refresh cookie is scoped to `/api/v1/auth`; that lets
the API recognize which listed session is the current one.

| Endpoint | Effect | Audit event |
|---|---|---|
| `GET /api/v1/auth/sesiones` | Lists active sessions with user agent, IP, start, expiry and last activity | — |
| `DELETE /api/v1/auth/sesiones/{id}` | Revokes one session | `sesion_revocada` |
| `POST /api/v1/auth/sesiones/revocar-otras` | Revokes every session except the current one | `sesiones_revocadas` |
| `POST /api/v1/auth/logout` | Revokes the current refresh token and clears the cookie | `logout` |

All sessions of a user are also revoked when the user changes their password, when an
administrator resets it, when a reset link is consumed, when MFA is disabled, when the
account is deactivated, and when its role changes.

## Second factor (TOTP)

`shared/totp.py` implements RFC 6238 without external dependencies:

- 160-bit random secret, base32-encoded.
- HMAC-SHA1, 6 digits, 30-second step; verification accepts the previous, current and
  next step to tolerate clock drift, using constant-time comparison.
- `provisioning_uri` produces an `otpauth://` URI with issuer `LicitData` for
  authenticator apps.
- The secret is encrypted at rest with the same mechanism as AI keys
  (`shared/secrets.py`, see [9.4](secrets-and-cryptography.md)).

When MFA is enabled, a correct password does not create a session. The API returns a
short-lived challenge token (`type: mfa`, 5 minutes) and the client must present it with
a valid 6-digit code to `POST /api/v1/auth/mfa/login`. That endpoint is rate-limited per
IP and fails closed.

Enrollment is available in two ways:

| Path | Steps | Notes |
|---|---|---|
| Self-service API | `POST /api/v1/auth/mfa/configurar` returns the secret and URI; `POST /api/v1/auth/mfa/confirmar` with a valid code enables it | A pending secret is stored encrypted until confirmed |
| Server CLI | `python -m licitdata.cli mfa-habilitar --email ...` prints the URI; `mfa-confirmar --email ... --codigo ...` enables it | The secret never passes through a browser |

Disabling MFA through the API (`POST /api/v1/auth/mfa/deshabilitar`) requires the
account password and revokes all sessions; operators can also run
`python -m licitdata.cli mfa-deshabilitar --email ...`. Events `mfa_habilitado` and
`mfa_deshabilitado` are recorded.

MFA is strongly recommended for `admin` and `superadmin` and is mandatory for them under
the access-control policy ([P-02](policies.md)); the code itself does not force
enrollment.

## Password policy

Passwords are validated by `validar_password` (`modules/identidad/domain/politicas.py`)
using the configured policy:

- Minimum length `PASSWORD_MIN_LENGTH`, 12 by default. The settings model bounds it to
  8–64, so a misconfiguration cannot weaken it below 8.
- Maximum length 128, which bounds hashing cost.
- Optional `PASSWORD_REQUIERE_MIXTA=true` requires at least one letter and one digit.

The policy is published at the public endpoint `GET /api/v1/auth/politica-password` so
that forms can show the rules, while the API enforces them on every password write.

## Password recovery

Self-service email recovery is not offered because the platform has no outbound email
provider. Recovery is administrator-mediated through two endpoints of the admin router
(`modules/identidad/api/router_admin.py`):

| Endpoint | Effect |
|---|---|
| `POST /api/v1/admin/usuarios/{id}/password` | Sets a temporary password chosen by the administrator |
| `POST /api/v1/admin/usuarios/{id}/reset-link` | Generates a one-use link `APP_PUBLIC_URL/reset-password?token=...` valid for `RESET_TOKEN_MINUTES` (30) |

Safeguards:

- An administrator can act only on accounts their role can manage
  (`Rol.puede_gestionar`): admins manage analysts; only superadmins manage privileged
  accounts. An administrator cannot generate a link for their own account, and the
  target account must be active.
- Generating a link invalidates any earlier pending link for that user. Tokens are
  stored as SHA-256 hashes.
- The public endpoint `POST /api/v1/auth/reset-password` consumes the token atomically,
  so two concurrent requests cannot reuse it, and revokes all sessions of the user.
- Both actions are recorded as `admin_reset_password` / `admin_reset_link` identity
  events and as activity-log entries.

## Rate limiting

Rate limiters are defined in `backend/src/licitdata/shared/ratelimit.py` and applied in
`modules/identidad/api/router_auth.py`.

| Limiter | Key | Limit | Window | When Redis is configured but down |
|---|---|---|---|---|
| `login_limiter` | IP + normalized email | 5 failures | 5 minutes | Blocks (fail closed) |
| `login_ip_limiter` | IP | 20 failures | 5 minutes | Blocks (fail closed) |
| `mfa_limiter` | IP | 5 failures | 5 minutes | Blocks (fail closed) |
| `reset_limiter` | IP | 5 failures | 15 minutes | Blocks (fail closed) |
| `refresh_limiter` | IP | 60 failures | 5 minutes | Falls back to per-process counting |
| `analisis_cuota` | User | 20 analysis requests | 1 hour | Rejects the request (cost guard) |

The per-IP login limiter complements the per-account limiter: it bounds *password
spraying*, where an attacker tries one common password against many accounts from the
same origin.

Implementation notes:

- With `REDIS_URL` set, each limiter is a sliding window stored in a Redis sorted set
  (`rl:<name>:<key>`), shared by every API process. Production validation requires
  `REDIS_URL` (see [9.4](secrets-and-cryptography.md)); the production overlay defaults
  it to the stack's own Redis service.
- Without Redis (development), each process counts on its own. The in-memory registry is
  bounded to 10,000 keys, purges expired keys and does not keep keys with no live
  attempt, so a flood of distinct emails cannot exhaust memory.
- A successful login, MFA verification, refresh or reset clears the corresponding
  counters.
- Rejections return HTTP 429 with the number of seconds to wait.

## Authentication events

Every authentication-relevant action calls `IdentidadService._auditar`, which writes a
row to `auth_eventos` with action, success flag, user, email, IP, user agent and an
optional detail object. A failure to write the event is logged but never breaks the
user operation. Recorded actions include `login`, `login_mfa_desafio`, `login_mfa`,
`refresh_reuse`, `logout`, `reset_password`, `cambio_password`, `mfa_habilitado`,
`mfa_deshabilitado`, `sesion_revocada`, `sesiones_revocadas`, `admin_crear_usuario`,
`admin_estado_usuario`, `admin_rol_usuario`, `admin_reset_password` and
`admin_reset_link`. Administrators read them at `GET /api/v1/admin/logs`; see
[9.3](authorization-and-audit.md).

## Limitations

- Access tokens cannot be revoked before expiry; deactivation is immediate only because
  the user row is checked on every request.
- MFA is opt-in at the code level.
- Recovery depends on an administrator being available.
- Without Redis in development, rate limits are per process.
