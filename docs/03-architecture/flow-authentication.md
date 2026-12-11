# Flow: Authentication and Sessions

This flow covers how a user signs in, how the session is kept alive and revoked, how the
optional second factor works, and how passwords are recovered without email. The design
rationale is in
[ADR-0003](../04-design-decisions/adr-0003-identity-sessions-and-roles.md) and
[ADR-0010](../04-design-decisions/adr-0010-administrator-managed-recovery.md); the
security analysis is in [Security and governance](../09-security-and-governance/index.md).

Code: `backend/src/licitdata/modules/identidad/` (routers `router_auth.py`,
`router_usuarios.py`, `router_admin.py`; service `application/service.py`),
`backend/src/licitdata/shared/security.py`, `shared/totp.py`, `shared/ratelimit.py`.

## Session model

| Element | Design | Configuration |
|---|---|---|
| Password hashing | Argon2id (`infrastructure/hasher.py`); a dummy verification runs for unknown emails so timing does not reveal account existence | `PASSWORD_MIN_LENGTH` (default 12, never below 8), `PASSWORD_REQUIERE_MIXTA` |
| Access token | JWT HS256 with `sub`, `email`, `rol`, `type=access`, `iss=licitdata`, `aud=licitdata-api`, `sid` (session id) | `ACCESS_TOKEN_MINUTES` (15), `JWT_SECRET` (≥ 32 chars) |
| Refresh token | Opaque random token (`secrets.token_urlsafe(48)`), stored only as a SHA-256 hash in `refresh_tokens` | `REFRESH_TOKEN_DAYS` (30) |
| Refresh transport | Cookie `licitdata_refresh`, `HttpOnly`, `SameSite=Lax`, path `/api/v1/auth`, `Secure` when `COOKIE_SECURE=true` | `COOKIE_SECURE` (mandatory in production) |
| Session identity | `refresh_tokens.sesion_id` survives rotation, so a session keeps its start time and last activity | — |
| Second factor | TOTP; secret encrypted with Fernet/HKDF in `usuarios.mfa_secret_cifrado` | — |

## Login

```mermaid
sequenceDiagram
    participant U as User
    participant W as Web app
    participant A as API
    participant R as Redis / in-process limiter
    participant D as PostgreSQL

    U->>W: email + password
    W->>A: POST /api/v1/auth/login
    A->>R: check limits (per IP+email, per IP)
    A->>D: load user by normalized email
    A->>A: verify Argon2id hash
    alt MFA enabled
        A->>D: audit login_mfa_desafio
        A-->>W: 200 MfaRequiredOut (challenge JWT, 5 min)
        U->>W: TOTP code
        W->>A: POST /api/v1/auth/mfa/login
        A->>A: verify challenge and TOTP
    end
    A->>D: insert refresh_tokens (hash, sesion_id), audit login
    A-->>W: access token + Set-Cookie licitdata_refresh
    W->>W: keep access token in memory
```

- Wrong credentials and inactive accounts return the same `401 invalid_credentials`.
- Every attempt, successful or not, is written to `auth_eventos` with IP and user agent.
- Rate limits (`shared/ratelimit.py`):

| Limiter | Key | Limit | Behaviour when Redis is configured but down |
|---|---|---|---|
| `login` | IP + email | 5 failures / 5 min | Fails closed |
| `login_ip` | IP | 20 failures / 5 min | Fails closed |
| `mfa` | IP | 5 failures / 5 min | Fails closed |
| `reset` | IP | 5 / 15 min | Fails closed |
| `refresh` | IP | 60 / 5 min | Degrades to in-process counting |

When `REDIS_URL` is empty (development), limits are counted per process.

## Refresh and rotation

```mermaid
sequenceDiagram
    participant W as Web app
    participant A as API
    participant D as PostgreSQL

    W->>A: POST /api/v1/auth/refresh (cookie)
    A->>D: find refresh token by SHA-256 hash
    alt token revoked and replaced, outside grace window
        A->>D: revoke all sessions of the user
        A->>D: audit refresh_reuse
        A-->>W: 401
    else token valid
        A->>D: revoke current token atomically (only one concurrent refresh wins)
        A->>D: insert new token with same sesion_id, link replaced_by
        A-->>W: new access token + rotated cookie
    end
```

- Each refresh token can be used once. The atomic revocation
  (`revocar_refresh_si_activo`) guarantees that two concurrent refreshes cannot both
  succeed.
- A token that was already rotated and is presented again after
  `REFRESH_REUSE_GRACE_SECONDS` (10 s by default) is treated as theft: all sessions of
  the user are revoked. The grace window tolerates several browser tabs refreshing at
  the same time.
- A token revoked by logout or password change (no `replaced_by`) simply returns `401`.

## Logout and session management

- `POST /api/v1/auth/logout` revokes the current refresh token, clears the cookie and
  records the event; the frontend discards the in-memory access token and its query
  cache.
- `GET /api/v1/auth/sesiones` lists active sessions with user agent, IP, start time,
  last activity and duration; `DELETE /api/v1/auth/sesiones/{sesion_id}` revokes one,
  and `POST /api/v1/auth/sesiones/revocar-otras` revokes all except the current one.
- Changing the password, disabling MFA and administrator password resets revoke all
  sessions of the affected user.
- Access tokens are not revocable before their 15-minute expiry; this bounded exposure
  is the trade-off for stateless request authentication.

## Request authorization

`identidad/api/dependencies.py::get_current_user` decodes the bearer token, loads the
user and rejects inactive accounts with `401`. Each endpoint then applies its rule:

| Rule | Implementation | Used by |
|---|---|---|
| Authenticated session | `get_current_user` | Every non-public endpoint |
| Analysis permission | `exigir_analisis(rol)` (`Rol.puede_analizar`) | Start/regenerate analysis, review, answer questions, question history, document and bidder synchronization |
| Privileged role | `_requiere_admin` (`Rol.es_privilegiado`) | All `/api/v1/admin/...` endpoints |
| Superadministrator | `_requiere_superadmin` | Loading or removing AI API keys |
| Role hierarchy | `Rol.puede_gestionar(objetivo)` | User administration: an `admin` manages analysts; only a `superadmin` manages privileged accounts |

Users cannot change their own role or status, and the last active superadministrator
cannot be deactivated or demoted.

## Second factor (TOTP)

1. `POST /api/v1/auth/mfa/configurar` generates a secret, stores it encrypted as pending
   and returns it with a provisioning URI for an authenticator app.
2. `POST /api/v1/auth/mfa/confirmar` verifies a code and enables MFA.
3. From then on, login returns a short challenge and requires
   `POST /api/v1/auth/mfa/login`.
4. `POST /api/v1/auth/mfa/deshabilitar` requires the password and revokes all sessions.

The operator can manage MFA from the CLI (`mfa-habilitar`, `mfa-confirmar`,
`mfa-deshabilitar`).

## Password recovery without email

There is no public "forgot password" email flow. The login screen tells the user to
contact an administrator, who has two options in **Administration -> Users**:

```mermaid
flowchart LR
    U[User cannot sign in] --> A[Administrator]
    A -->|POST /admin/usuarios/{id}/password| T[Temporary password set,<br/>all sessions revoked]
    A -->|POST /admin/usuarios/{id}/reset-link| L[One-use link,<br/>valid RESET_TOKEN_MINUTES = 30]
    L --> U2[User opens /reset-password?token=...]
    U2 -->|POST /auth/reset-password| P[Password changed,<br/>token consumed atomically,<br/>all sessions revoked]
```

- Reset tokens are opaque random strings (48 random bytes) stored as SHA-256 hashes in
  `password_reset_tokens`; generating a new link invalidates previous ones.
- The administrator shares the link or temporary password through a secure channel.
- Both actions are recorded in `auth_eventos` and in the activity log.

## First account

The first superadministrator is created by the operator with
`python -m licitdata.cli crear-admin --email ... --nombre ...`. No account or password is
seeded by migrations.
