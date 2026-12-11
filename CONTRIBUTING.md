# Contributing

This guide describes how to contribute to LicitData. The detailed engineering handbook
(environment setup, coding standards, API contract, testing guide and command reference)
is the [Development section](docs/12-development/index.md) of the documentation.

## Getting started

```bash
cp env.example .env
make setup        # backend and frontend dependencies, and the Git hooks
make up           # core Docker stack
```

`make setup` runs `git config core.hooksPath .githooks`. Git does not activate repository
hooks after a clone, so run it (or that command) once per clone.

## Branches

- `main` is the stable branch. Do not push to it directly.
- Create a branch from `main`:
  - `feat/<topic>` for functionality;
  - `fix/<topic>` for corrections;
  - `chore/<topic>` for infrastructure or maintenance;
  - `docs/<topic>` for documentation.
- Merge through a pull request.

## Commits

Use Conventional Commits:

```text
<type>(<optional scope>): <description>
```

Types: `feat`, `fix`, `docs`, `test`, `ci`, `chore`, `refactor`, `perf`, `build`, `revert`.
The scope uses lowercase letters, digits, `.`, `_` or `-`.

```text
feat(analisis): add review history per analysis
fix(api): correct bidder pagination
docs(qa): document the coverage matrix
```

## Git hooks

| Hook | Checks |
| --- | --- |
| `pre-commit` | Rejects staged `.env`, `.pem` and `.key` files; runs `ruff` over backend sources, tests, scripts and migrations; scans the working tree for credentials with `scripts/verificar_secretos.py --arbol` |
| `commit-msg` | Rejects messages that do not follow Conventional Commits |
| `pre-push` | Runs the backend unit tests |

A hook can be bypassed in an exceptional case with `git commit --no-verify`; the checks
below are still expected before a pull request.

## Before opening a pull request

Run at least:

```bash
make lint              # ruff, mypy, tsc, eslint
make test              # backend and frontend unit tests
make contract          # regenerate OpenAPI and frontend types; commit any change
```

Depending on what changed, also run:

```bash
make test-integration          # repositories, SQL, routes or roles
make qa-seed && make qa-e2e    # pages, labels, placeholders or user flows
make qa-visual                 # layout or theme
make qa-a11y                   # interactive components
make build && make budget      # frontend dependencies or routes
make audit                     # dependencies
make docs                      # documentation
```

The integration suite and the end-to-end suite share the same PostgreSQL, and the
integration tests modify it. Run them one after the other, never at the same time.

The full list of quality gates and thresholds is in the
[Quality assurance section](docs/08-quality/index.md).

## Pull requests

- One pull request per coherent change.
- Include the tests that prove the change; a bug fix includes a regression test.
- Update the relevant documentation in the same pull request.
- Commit regenerated contract files (`backend/openapi.json`,
  `frontend/src/shared/api/schema.d.ts`) together with the backend change.
- Never edit `frontend/src/shared/api/schema.d.ts` by hand.

## Secrets and data

- Never commit `.env`, credentials, private keys or real procurement documents uploaded by
  users. Use `env.example` as the template.
- AI provider keys entered in the interface are stored encrypted in the database, never in
  the repository.
- The QA accounts and password in `backend/scripts/qa_seed.py` are for local and end-to-end
  use only.

## Documentation

Documentation is written in English, in the present tense, without emojis, under `docs/`.
`make docs` rejects emojis and absolute local paths and builds the site in strict mode.
