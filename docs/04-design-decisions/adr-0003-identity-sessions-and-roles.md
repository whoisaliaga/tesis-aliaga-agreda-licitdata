# ADR-0003: Identity, Sessions and Roles

- **Status:** Accepted
- **Scope:** Authentication and authorization

## Context

LicitData holds commercially sensitive information (which processes the company follows,
its analyses and answers) and controls actions that cost money (AI calls). Browser
sessions must resist token theft through XSS, leaked databases and stolen refresh
tokens, while remaining usable across several tabs. The platform has a small number of
accounts administered by the company itself.

## Decision

### Passwords

- Hashed with **Argon2id** in Python (`identidad/infrastructure/hasher.py`); the
  database never sees or hashes plain passwords.
- Configurable policy: minimum length `PASSWORD_MIN_LENGTH` (default 12, never below 8),
  optional mixed-character requirement `PASSWORD_REQUIERE_MIXTA`.
- Unknown emails trigger a dummy verification so response time does not reveal whether
  an account exists.

### Sessions

| Element | Design |
|---|---|
| Access token | JWT HS256, 15 minutes, claims `sub`, `email`, `rol`, `type`, `iss`, `aud`, `sid`; kept only in browser memory |
| Refresh token | Opaque random token, 30 days, rotated on every use |
| Refresh storage | SHA-256 hash in `refresh_tokens`; plain tokens are never stored |
| Transport | Cookie `licitdata_refresh`, `HttpOnly`, `SameSite=Lax`, path `/api/v1/auth`, `Secure` in production |
| Session identity | `sesion_id` preserved across rotations; last activity tracked |
| Reuse detection | A rotated token presented again after a 10-second grace window revokes all sessions of the user |
| Revocation | Logout, per-session revocation, password change, administrator reset, MFA disable |
| Second factor | Optional TOTP; the secret is stored encrypted |

On reload the client obtains a new access token through `POST /api/v1/auth/refresh`
using the cookie; the access token is never written to `localStorage`.

### Roles

- One role per user, enforced by the check constraint
  `rol IN ('superadmin', 'admin', 'analista')`.
- Hierarchy `superadmin > admin > analista` modelled by `Rol`
  (`identidad/domain/models.py`).
- An `admin` manages analysts; only a `superadmin` manages privileged accounts.
- Nobody changes their own role or status; the last active superadministrator cannot be
  deactivated or demoted.
- The first superadministrator is created with `python -m licitdata.cli crear-admin`;
  no accounts or passwords are seeded.

### Abuse protection

Login (per IP and email, and per IP), MFA, reset and refresh endpoints are rate limited
(`shared/ratelimit.py`). Limits are shared through Redis when `REDIS_URL` is set; the
security-relevant limiters fail closed when Redis is configured but unreachable.

## Alternatives considered

| Alternative | Why it is not used |
|---|---|
| Long-lived JWT in `localStorage` | Exposed to XSS and not revocable |
| Server-side sessions only (opaque cookie for every request) | Requires a database or cache lookup on every request; the chosen design limits lookups to refresh |
| External identity provider | Adds an external dependency and configuration for a small, self-administered user base |
| bcrypt or PBKDF2 | Argon2id is memory-hard and the current recommendation for password hashing |

## Consequences

**Positive**

- No session survives more than 15 minutes without a successful refresh.
- A leaked database does not expose usable refresh or reset tokens.
- Stolen refresh tokens are detected on reuse.

**Negative**

- Access tokens remain valid until expiry even after logout (bounded to 15 minutes).
- Correct multi-instance rate limiting requires Redis, which is mandatory in production.
- Multi-tenancy is out of scope.

## Implementation references

- `backend/src/licitdata/modules/identidad/`
- `backend/src/licitdata/shared/security.py`, `shared/totp.py`, `shared/ratelimit.py`
- Flow description: [Architecture](../03-architecture/index.md) (authentication flow)
- Related: [ADR-0010](adr-0010-administrator-managed-recovery.md),
  [ADR-0012](adr-0012-role-model-and-ai-cost-guard.md)
