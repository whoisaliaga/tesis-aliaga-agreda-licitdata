# Authentication

LicitData authenticates people with an email and a password, optionally protected by a second
factor, and keeps the session with a short-lived access token plus a long-lived refresh cookie.

## Flow

1. `POST /api/v1/auth/login` with email and password. A successful login returns a short-lived
   access token in the body and sets the refresh token as an `HttpOnly`, `SameSite` cookie
   (`licitdata_refresh`).
2. When the account has MFA enabled, the password step returns a challenge instead, and
   `POST /api/v1/auth/mfa/login` completes the login with the six-digit code.
3. The client keeps the access token in memory only — never in `localStorage` — and sends it in the
   `Authorization` header.
4. When the access token expires, the client calls `POST /api/v1/auth/refresh`. The refresh token is
   rotated on every use: the old one is revoked and linked to its successor.
5. `POST /api/v1/auth/logout` revokes the session.

## Sessions

| Operation | Endpoint | Notes |
| --- | --- | --- |
| Current session | `GET /api/v1/auth/sesiones` | Lists active sessions with user agent, IP and last activity |
| Revoke one | `DELETE /api/v1/auth/sesiones/{sesion_id}` | Marks the session's tokens revoked |
| Revoke the others | `POST /api/v1/auth/sesiones/revocar-otras` | Keeps the caller's session |
| Change password | `POST /api/v1/usuarios/me/password` | Re-checks the current password |

Refresh tokens are stored only as hashes, with an expiry, a revocation timestamp and a hop link
(`replaced_by`). Reuse of a rotated refresh token within the configured grace window
(`REFRESH_REUSE_GRACE_SECONDS`) is tolerated for concurrent tabs; reuse outside it revokes the
whole session chain, because it means the cookie leaked.

## Second factor

| Operation | Endpoint |
| --- | --- |
| Status | `GET /api/v1/auth/mfa` |
| Start enrolment | `POST /api/v1/auth/mfa/configurar` |
| Confirm enrolment | `POST /api/v1/auth/mfa/confirmar` |
| Disable | `POST /api/v1/auth/mfa/deshabilitar` |

The TOTP secret is generated server-side, encrypted at rest and shown once as an `otpauth://` URI
for the authenticator app. Confirmation requires a valid code, so an interrupted enrolment cannot
leave an account in a locked state.

## Password policy and recovery

- `GET /api/v1/auth/politica-password` publishes the policy the frontend enforces
  (`PASSWORD_MIN_LENGTH`, `PASSWORD_REQUIERE_MIXTA`), so the client never hardcodes it.
- Recovery is administrator-managed: an administrator generates a one-time link
  (`POST /api/v1/admin/usuarios/{id}/reset-link`) that the platform records; the user completes it
  with `POST /api/v1/auth/reset-password`. The link expires and is single-use.
- `EXPOSE_RESET_LINKS` decides whether the link is returned to the administrator in the response.
  It exists for deployments without an email channel, and is off by default.

## Roles and enforcement

| Role | Reach |
| --- | --- |
| `analista` | Read the catalogue and opportunities, request analyses, answer questions, follow tenders, manage own profile and notifications |
| `admin` | Everything an analyst can, plus user administration, activity and authentication logs, synchronization, vigilance criteria and AI configuration |
| `superadmin` | Same as admin, plus the operations reserved for the top role (role changes, credential rotation) |

Enforcement happens in one place: every router declares its required role, the dependency resolves
the current user, and a matrix test asserts each (role, endpoint) pair. The frontend hides what a
role cannot use, but the API is the authority.

## Token details

- Access tokens are JWTs signed with `JWT_SECRET`, carrying the subject, the role and the session
  id, with the issuer and audience of this application.
- The refresh cookie is `HttpOnly` and `Secure` when `COOKIE_SECURE` is on, which must be enabled
  in any deployment served over TLS.
- `ALLOWED_HOSTS` restricts the `Host` header; `CORS_ALLOWED_ORIGINS` restricts cross-origin
  callers to the configured public URL.

## Related sections

- [Security: authentication and sessions](../09-security-and-governance/authentication-and-sessions.md)
  for the threat model behind these choices.
- [Implementation: frontend application](../05-implementation/frontend-application.md) for the
  client side of the flow.
