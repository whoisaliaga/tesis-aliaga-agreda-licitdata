# Development workflow

This page describes how a change moves from an idea to the main branch: branching,
commit messages, the Git hooks that guard every commit and push, the local verification
expected before a pull request, and dependency management. The authoritative summary for
contributors is the root `CONTRIBUTING.md`; this page adds the reasoning behind each step.

## Overview

```mermaid
flowchart LR
    A[Branch from main] --> B[Code + tests + docs]
    B --> C{pre-commit hook}
    C -->|blocked files, ruff, secret scan| B
    C --> D{commit-msg hook}
    D -->|not Conventional Commits| B
    D --> E[Local verification]
    E --> F{pre-push hook}
    F -->|backend unit tests fail| B
    F --> G[Pull request and review]
    G --> H[Merge into main]
```

## Branches

- `main` is the stable branch. Nobody pushes to it directly.
- Work happens on a short-lived branch created from `main`:

| Prefix | Use |
| --- | --- |
| `feat/<topic>` | New functionality |
| `fix/<topic>` | Corrections |
| `chore/<topic>` | Infrastructure, tooling or maintenance |
| `docs/<topic>` | Documentation only |

- A branch is merged through a pull request.

## Commit messages

Commits follow Conventional Commits:

```text
<type>(<optional scope>): <description>
```

| Type | Meaning |
| --- | --- |
| `feat` | A user-visible capability |
| `fix` | A defect correction |
| `docs` | Documentation |
| `test` | Tests only |
| `refactor` | Internal restructuring without behaviour change |
| `perf` | Performance improvement |
| `build` | Build system or dependencies |
| `ci` | Verification tooling |
| `chore` | Maintenance |
| `revert` | Reverting an earlier commit |

The scope is optional and, when present, matches `[a-z0-9._-]+`, usually a module or area
(`analisis`, `api`, `qa`). The description has at least three characters. Examples:

```text
feat(analisis): add review history per analysis
fix(api): correct bidder pagination
docs(qa): document the coverage matrix
```

A consistent format makes the history searchable by type and scope and lets a reader tell
behaviour changes apart from maintenance at a glance.

## Git hooks

The hooks live in `.githooks/` and are activated once per clone with
`git config core.hooksPath .githooks` (done by `make setup`).

| Hook | What it does | Why |
| --- | --- | --- |
| `pre-commit` | Rejects staged `.env`, `.pem` and `.key` files; runs `ruff check src tests scripts migrations` in `backend/` when `uv` is available; runs `python3 scripts/verificar_secretos.py --arbol` | Secrets and private keys never enter history; lint errors are caught before they reach review |
| `commit-msg` | Validates the first line against the Conventional Commits pattern and rejects anything else | Keeps the history uniform |
| `pre-push` | Runs the backend unit suite (`uv run pytest -q`) when `uv` is available | A push never publishes a branch whose backend unit tests fail |

`scripts/verificar_secretos.py` searches for high-confidence credential patterns (Git hosting
access tokens, AWS keys, OpenAI-compatible keys, Slack tokens, JWTs and private-key
headers). It reports the pattern, file and line but never prints the matched value. Without
`--arbol` it also scans the Git history.

In an exceptional case a hook can be bypassed with `git commit --no-verify`. Bypassing does
not relax the checks expected before a pull request.

## Local verification before a pull request

There is no hosted CI service: the author runs the checks. The minimum set is:

```bash
make lint               # ruff, mypy, tsc, eslint
make test               # backend unit + frontend unit
make test-integration   # when repositories, routes or roles changed
make contract && git diff --exit-code -- backend/openapi.json frontend/src/shared/api/schema.d.ts
```

Depending on the change, add:

```bash
make qa-seed && make qa-e2e   # pages, labels, placeholders or user flows changed
make qa-visual                # layout or theme changed
make qa-a11y                  # interactive components changed
make build && make budget     # frontend dependencies or routes changed
make audit                    # dependencies changed
make docs                     # documentation changed
```

The complete list of release gates and thresholds is in
[Quality assurance](../08-quality/index.md).

## Pull requests

- One pull request per coherent change.
- Tests and documentation travel in the same pull request as the code.
- Regenerated contract files are committed with the backend change that caused them.
- The reviewer confirms that every behaviour change carries a test and that the relevant
  documentation page is updated.

## Dependency management

| Side | Manifest | Lock file | Install |
| --- | --- | --- | --- |
| Backend | `backend/pyproject.toml` | `backend/uv.lock` | `uv sync --extra dev` |
| Frontend | `frontend/package.json` | `frontend/package-lock.json` | `npm ci` |
| Backend image tooling | `backend/requirements-tools.txt` (hash-pinned) | Same file | `pip install --require-hashes` in `backend/Dockerfile` |

Lock files are committed, and installs use them, so every workstation and every image
resolves the same versions. The backend image installs its runtime dependencies from a
hash-verified export of the lock file. Base images in the Dockerfiles and Compose files are
pinned by tag and digest.

`make audit` audits the production dependency sets: `pip-audit` over
`uv export --frozen --no-dev` for the backend and `npm audit --omit=dev` for the frontend.
Run it whenever dependencies change and before a deployment; the result depends on the day
the advisory databases are queried.

## Secrets during development

- Never commit `.env`; start from `env.example`.
- AI provider keys entered in the interface are stored encrypted in the database, never in
  the repository.
- Rotate any credential that has appeared in a log, a chat or a commit.

See the root `SECURITY.md` and [Security and governance](../09-security-and-governance/index.md).
