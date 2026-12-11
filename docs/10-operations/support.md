# Support

## Who to contact

LicitData is a thesis project developed by Manuel Aliaga and Oscar Agreda at the Pontificia
Universidad Católica del Perú (PUCP), Peru. Support requests, defect reports and questions about the
design go to the project team; the repository's issue tracker is the record of the conversation.

## What to include in a report

| Item | Why |
| --- | --- |
| What you did, step by step | Reproduces the path |
| What you expected and what happened | Separates a defect from a misunderstanding |
| The correlation id, if the interface showed an error | Maps to exactly one log line |
| The tender code or the screen | Locates the data |
| The time with time zone | Aligns the report with the logs |
| A screenshot, when the problem is visual | Often the fastest description |

Never attach a password, a token, an API key or a database dump. If a secret may have leaked, say so
in the report without pasting the value, and rotate it.

## Severity

| Level | Meaning | Response |
| --- | --- | --- |
| Critical | The platform is unusable, or data is being lost | Immediate, the restore and rollback procedures apply |
| High | A main capability fails for everyone | Same business day |
| Medium | A capability fails for some cases, or a workaround exists | Next maintenance window |
| Low | Cosmetic or documentation | Batched |

## Reporting a security issue

Security reports do not go through the public issue tracker. Use the private channel described in
`SECURITY.md`, which also states what the project will and will not do with the report.

## What is supported

- The current version on the documented stack. Docker Compose is the only supported deployment
  method.
- The configured AI providers. A provider that the code does not list is not supported, because the
  request and response contract is validated per provider.

## What is not supported

- A modified database schema outside the migrations.
- A deployment without TLS in a network the platform does not control.
- Running the workers without the API having applied the migrations first.

## Related sections

- [Installation](installation.md) and [deployment](deployment.md) for the supported environments.
- [Runbooks](runbooks.md) before opening a critical report: the failure may already be covered.
