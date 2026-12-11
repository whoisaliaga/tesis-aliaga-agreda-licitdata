# Quality gates

A quality gate is a check with an objective pass condition. This page lists the gates of
LicitData, their thresholds, the command that evaluates each one, and how to run the whole
set. All gates run locally; the reasons are explained at the end of the page.

## Exit criteria

A release candidate passes when every gate below holds.

| Gate | Command | Pass condition |
| --- | --- | --- |
| Backend unit and API tests | `make test-back` | 0 failures |
| Backend integration tests | `make test-integration` | 0 failures against a migrated PostgreSQL; the Redis quota tests executed, none skipped |
| Frontend unit tests | `make test-front` | 0 failures |
| End to end | `make qa-seed && make qa-e2e` | 0 failures, repeatable on two consecutive runs |
| Visual regression | `make qa-visual` | 0 failures against the committed baselines |
| Accessibility | `make qa-a11y` | No `critical` or `serious` axe violations |
| Static analysis | `make lint` | `ruff`, `mypy`, `tsc` and `eslint` without errors |
| Backend coverage | `make cov-back` | At least 78 % of backend statements (`--cov-fail-under=78`) |
| Frontend coverage | `npm run test:cov` in `frontend/` (`make qa-cov`) | At least 25 % lines, 25 % statements, 18 % functions, 24 % branches over `src/**` |
| Contract | `make contract`, then `git diff --exit-code` on the generated files | No difference |
| Documentation | `make docs` | API reference up to date, `check_docs.py` without findings, `mkdocs build --strict` succeeds |
| Initial frontend payload | `make bundle-budget` | At most 256,000 bytes gzip for the entry script, its preloaded modules and the stylesheet |
| Lazy route chunks | `make lazy-route-budget` | At most 614,400 bytes (600 KB) gzip in total and 153,600 bytes (150 KB) gzip for the largest chunk |
| Dependency audit | `make audit` | No known vulnerability in the production dependency sets |
| Production configuration | `make check-prod-compose` and `python3 scripts/check_env_produccion.py <.env>` | The production Compose file and `.env` satisfy the backend's own configuration rules |
| Stack smoke test | `bash scripts/smoke_stack.sh` | Every check reports OK |

### About the coverage thresholds

Both coverage thresholds are ratchets against regression, not quality targets. They are
set close to the measured value so that a change that deletes tests or adds large untested
code paths fails, while ordinary work does not.

- The backend threshold applies to the unit suite without the integration tests; coverage
  against PostgreSQL is higher.
- The frontend threshold is modest on purpose. The unit suite protects helpers, guards and
  the API layer; the product screens are covered by Playwright, which line coverage does not
  measure. `src/shared/api/schema.d.ts` and test files are excluded from the measurement
  (`frontend/vitest.config.ts`).

### About the payload budgets

The budgets bound what a user downloads.

- `scripts/check_bundle_budget.py` measures the gzip size of the assets referenced by
  `frontend/dist/index.html`: what the browser needs for the first paint. Routes loaded
  lazily are not counted.
- `scripts/check_lazy_route_budget.py` measures every JavaScript chunk in
  `frontend/dist/assets`, so lazily loaded code cannot grow without limit. It fails when
  there is no build or no chunk to measure: a budget that measures nothing must not pass.
  This behaviour is pinned by `backend/tests/test_lazy_route_budget.py`.

The ceilings leave deliberate headroom above the measured build so that a normal feature
does not break the gate while a regression does. When a chunk must grow, the ceiling is
raised in the script with a written reason. The vendor chunking that keeps these numbers
stable (`vendor-react`, `vendor-query`, `vendor-antd`) is configured in
`frontend/vite.config.ts`. Both scripts print the sizes they measured, so a growing trend is
visible in the log before it fails the gate.

### About the dependency audit

`make audit` audits the dependencies that reach production:

- backend: `uv export --frozen --no-dev --no-emit-project --no-hashes` followed by
  `pip-audit` over that list;
- frontend: `npm audit --omit=dev`.

Development-only tooling (linters, type checkers, test runners) does not ship in the
browser bundle or in the backend image and is not part of this gate. The result depends on
the advisory databases on the day the audit runs, so it is repeated before every
deployment.

## Running the full gate

With the development stack running (`make up-all`):

```bash
make lint && make test && make cov-back
make test-integration
make qa-seed && make qa-e2e
make qa-visual
make qa-a11y
make contract && git diff --exit-code -- backend/openapi.json frontend/src/shared/api/schema.d.ts
make audit
make build && make budget
make docs
make check-prod-compose
bash scripts/smoke_stack.sh
```

Order matters in two places:

- Run `make test-integration` and the end-to-end suite one after the other, never at the
  same time; both use the same PostgreSQL.
- Run the smoke test last. One of its checks verifies the per-IP login limit and therefore
  leaves the host's IP limited for five minutes; suites that log in afterwards would fail
  for that reason.

`scripts/uat_evidencia.sh` runs most of this sequence in the right order and writes an
evidence report; see [Acceptance testing](acceptance-testing.md).

## Gates enforced automatically during development

Some gates run without being asked, through the Git hooks in `.githooks/`:

| Moment | Check |
| --- | --- |
| Every commit | Staged `.env`, `.pem` or `.key` files are rejected; `ruff` over backend sources, tests, scripts and migrations; secret scan of the working tree |
| Every commit message | Conventional Commits format |
| Every push | Backend unit suite |

## Why the gates run locally

LicitData deliberately has no hosted continuous-integration service. The reasons are:

- **Independence.** The project does not depend on a third-party service, its availability,
  its pricing or its access to container registries in order to verify a change.
- **No secrets in external systems.** No repository credential, registry token or
  deployment key has to be stored in a CI provider.
- **Reproducibility.** Every gate is a `make` target that behaves the same on any machine
  with Docker, `uv` and Node.js, which is the same environment a reviewer or an examiner
  uses to reproduce a result.

The trade-off is discipline: a gate protects only when it is run. The mitigation is that
the hooks enforce the cheapest gates on every commit and push, the release checklist in
[Operations](../10-operations/index.md) lists the full gate, and the release remains an
explicit human decision.

Some configuration still reads a `CI` environment variable (for example
`frontend/playwright.config.ts` enables `forbidOnly`, one retry and an HTML report when
`CI` is set), so the same commands can run unchanged under a CI runner if one is added.
