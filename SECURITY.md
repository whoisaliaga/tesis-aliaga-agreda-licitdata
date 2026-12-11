# Security policy

## Supported code

LicitData is developed on a single main line. Security fixes are applied to the `main`
branch, and deployments are updated from it.

## Reporting a vulnerability

Do not open a public issue for a security vulnerability. Report it privately to the
maintainers with:

- the affected component and the commit;
- steps to reproduce;
- observed and expected behaviour;
- the potential impact;
- any suggested mitigation.

Do not include production credentials, personal data or real procurement documents in the
report.

## Secrets

- `.env` files are ignored by Git, and the `pre-commit` hook rejects staged `.env`, `.pem`
  and `.key` files and scans the working tree for credentials.
- `JWT_SECRET` and `SECRETS_KEY` must be defined, unique and at least 32 characters long
  outside local environments. The application refuses to start while either keeps a
  development default.
- `SECRETS_KEY` encrypts the AI provider keys stored in the database. The API never returns
  a stored key.
- Before a deployment, `python3 scripts/check_env_produccion.py <path to .env>` validates the
  server `.env`, including its file permissions.
- Rotate any credential that has appeared in a log, a chat, a ticket or a commit.

## Dependency and supply-chain security

- Dependencies are installed from committed lock files (`backend/uv.lock`,
  `frontend/package-lock.json`).
- `make audit` audits the production dependency sets with `pip-audit` and
  `npm audit --omit=dev`. Run it whenever dependencies change and before every deployment.
- The backend image installs its build tooling and runtime dependencies with hash
  verification, and base images are pinned by digest.

## Security verification

Security controls (authorisation on every route, rate limits, safe document download,
upload bounds, CSV formula neutralisation, hidden API documentation in production,
HTTPS redirect and headers, refusal to start with unsafe configuration) are pinned by
automated tests. The threat model, the controls and the governance framework are
documented in the [Security and governance section](docs/09-security-and-governance/index.md),
and the verification evidence in the [Quality assurance section](docs/08-quality/index.md).

## Known limitations

- No independent penetration test or dynamic application security scan has been performed.
- Secrets are kept in the server `.env` rather than in a managed secret store.
- There is no outbound email; password recovery is managed by administrators.
- The observability stack reports through dashboards and does not raise automatic alerts.
