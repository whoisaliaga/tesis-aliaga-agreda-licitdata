# ADR-0010: Administrator-Managed Password Recovery

- **Status:** Accepted
- **Scope:** Account recovery

## Context

The platform has no email provider. Email-based password reset would add an external
dependency, depend on deliverability and expose an endpoint that can be abused for
account enumeration. The user base is small and administered by the company.

## Decision

1. There is no public "forgot password" endpoint that sends email. The login screen
   shows a message telling the user to contact an administrator.
2. From **Administration -> Users**, an administrator can:
   - set a temporary password (`POST /api/v1/admin/usuarios/{id}/password`), which
     revokes all sessions of the user immediately; or
   - generate a one-use recovery link (`POST /api/v1/admin/usuarios/{id}/reset-link`).
3. The link contains an opaque random token stored as a SHA-256 hash, valid for
   `RESET_TOKEN_MINUTES` (30); generating a new link invalidates previous ones.
4. The user sets a new password at `/reset-password` (`POST /api/v1/auth/reset-password`);
   the token is consumed atomically and all sessions are revoked.
5. Role hierarchy applies: an administrator cannot generate a link or set a password for
   accounts they cannot manage, nor for their own account.
6. Links are never written to logs in production (`EXPOSE_RESET_LINKS` must be false).
7. The administrator shares the link or temporary password through a secure channel.

## Alternatives considered

| Alternative | Why it is not used |
|---|---|
| Email reset links | Requires an email provider and opens enumeration and deliverability issues |
| Security questions | Weak and guessable |
| Self-service with MFA only | Users without MFA would be locked out |

## Consequences

**Positive**

- Recovery works without external services.
- Every recovery action is attributable to an administrator and audited.

**Negative**

- Administrators become the support channel for account recovery.
- A leaked link is sensitive until it expires or is used.

## Implementation references

- `backend/src/licitdata/modules/identidad/application/service.py`
  (`crear_reset_admin`, `restablecer_password_admin`, `restablecer_password`)
- `backend/src/licitdata/modules/identidad/api/router_admin.py`, `router_auth.py`
