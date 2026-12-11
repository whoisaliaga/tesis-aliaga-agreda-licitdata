# Testing guide

This page is the practical guide for writing and running tests while developing. The test
strategy (why the suites are shaped this way, which levels exist, and what each one is
expected to prove) and the quality gates are defined in
[Quality assurance](../08-quality/index.md).

## Suites at a glance

| Suite | Location | Runner | Needs | Command |
| --- | --- | --- | --- | --- |
| Backend unit and API | `backend/tests/test_*.py` without the `integration` marker | pytest, FastAPI `TestClient` | Nothing external | `make test-back` or `cd backend && uv run pytest` |
| Backend integration | `backend/tests/` files marked `integration` | pytest | Migrated PostgreSQL (the Compose `db`), disposable Redis | `make test-integration` |
| Frontend unit and component | `frontend/src/**/*.test.ts(x)` | Vitest, Testing Library | Nothing external | `make test-front` or `cd frontend && npm test` |
| End to end | `frontend/e2e/*.spec.ts` | Playwright | Running Docker stack, QA data | `make qa-e2e` |
| Accessibility | `frontend/e2e/a11y.spec.ts` | Playwright with axe-core | Running stack | `make qa-a11y` |
| Visual regression | `frontend/e2e/visual.spec.ts` | Playwright screenshots | Running stack | `make qa-visual` |

`make test` runs the backend unit suite and the frontend unit suite.

## Backend unit and API tests

### How the suite isolates itself

`backend/tests/conftest.py` prepares the process before the application is imported:

- sets a test-only `JWT_SECRET`, `ENVIRONMENT=test` and `METRICS_ENABLED=false`, so the
  application builds and does not open the metrics port;
- empties `REDIS_URL` unless `LICITDATA_TEST_REDIS_URL` is set, so a Redis URL inherited from
  a developer `.env` cannot make the suite depend on an unreachable host;
- resets every rate limiter before each test (an autouse fixture), because limiters are
  module-level singletons and failed logins in one test would otherwise affect the next;
- provides a `client` fixture: a `TestClient` over `create_app()` with the catalogue use case
  replaced by an in-memory repository.

### Fakes instead of mocks

Each module has an in-memory implementation of its repository and external ports in
`backend/tests/fakes/` (`analisis.py`, `catalogos.py`, `documentos.py`, `identidad.py`,
`ingesta.py`, `licitaciones.py`, `notificaciones.py`, `ofertas.py`, `vigilancia.py`). A test
builds the real application service on top of a fake and either calls it directly or
injects it into the API through `app.dependency_overrides`.

Fakes are preferred over call-by-call mocks because they behave like the real port: a fake
repository stores what it is given and returns it later, so the test asserts observable
outcomes (state, responses, emitted alerts) rather than the sequence of internal calls. A
refactor that keeps behaviour does not break the test.

### External HTTP

Clients that call external services (the SODA open-data API, the SECOP document service,
AI providers, Telegram) are tested with a replaced HTTP layer. For example,
`backend/tests/test_ia.py` substitutes the HTTP response object to cover valid JSON, invalid
JSON with one repair attempt, timeouts, rate limits and citation filtering;
`test_soda_reintentos.py` covers retries with back-off. No automated test calls a real
provider.

## Backend integration tests

Integration tests exercise SQL, migrations, indexes and the authorisation matrix against a
real PostgreSQL. They carry the marker and skip themselves when no database is configured:

```python
URL = os.getenv("LICITDATA_TEST_DATABASE_URL")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not URL, reason="sin DB")]
```

`backend/pyproject.toml` sets `addopts = "-q -m 'not integration'"`, so a bare `pytest` and
`make test` **exclude** them. A green unit run says nothing about repositories, routes or
roles; run the integration suite before closing any change that touches them.

```bash
make up                 # the Compose `db` must be running and migrated
make test-integration
```

`scripts/test_integration.sh` does the following:

1. Starts a disposable `redis-test` on `127.0.0.1:6380` with its own Compose project
   (`licitdata-test`, file `docker-compose.test.yml`), because the main stack keeps Redis on
   the internal network without a published port.
2. Exports `LICITDATA_TEST_DATABASE_URL` (default
   `postgresql://postgres:postgres@localhost:5435/licitdata`) and `LICITDATA_TEST_REDIS_URL`.
3. Runs `pytest -o addopts="" -m integration`; the empty `addopts` cancels the default
   exclusion.
4. Runs the Redis quota tests (`tests/test_ratelimit_redis.py`) a second time with a JUnit
   report and fails if any of them was skipped, failed or errored. pytest exits with 0 when
   every test is skipped, so without this check an unreachable Redis would turn the gate
   green without testing anything.
5. Removes the disposable Redis even when pytest fails.

Integration tests create their own rows with recognisable prefixes (for example `TEST-` for
opportunities and `lic-test-%@licitdata.test` for users) and delete them in module-scoped
fixture teardown.

### One database, two suites

The integration suite and the end-to-end suite both use the Compose `db` on port 5435, and
the integration tests mutate it. Run the two suites one after the other, never at the same
time: concurrent runs contend for connections and make failures ambiguous. The end-to-end
global setup re-seeds the QA data, so a previous integration run does not leave the
end-to-end suite in a broken state.

## Frontend unit and component tests

Vitest runs `src/**/*.test.ts` and `src/**/*.test.tsx` (`frontend/vitest.config.ts`). The
default environment is `node`; component tests opt into a DOM with a first-line comment:

```ts
// @vitest-environment jsdom
```

The per-test timeout is 30 seconds, because full-page tests that render Ant Design tables
under coverage instrumentation take several seconds. Unit tests sit next to the code they
test (for example `src/shared/auth/guards.test.tsx`, `src/features/auth/refresh.test.ts`).
They protect helpers, route guards, the API client and formatting rules; the product
screens are covered end to end by Playwright.

```bash
cd frontend
npm test              # run once
npm run test:cov      # with coverage and the thresholds of vitest.config.ts
```

## End-to-end tests

```bash
make up               # or make up-all; the web interface must answer on :8183
make qa-e2e
```

Configuration (`frontend/playwright.config.ts`):

- `baseURL` defaults to `http://localhost:8183` and can be changed with `E2E_BASE_URL`.
- One worker, not fully parallel: the specs share one database and one QA data set.
- Projects: `chromium` (desktop) and `mobile` (Pixel 7, `mobile.spec.ts` only). With
  `E2E_EXTENDED=1`, `firefox` and `webkit` run too. With `E2E_VISUAL=1`, the `visual`
  project runs `visual.spec.ts` at 1440x900.
- Traces, screenshots and videos are kept only for failing tests.

The global setup `frontend/e2e/global-setup.ts` runs `uv run python scripts/qa_seed.py` in
`backend/` before every run, so the suite is repeatable even though tests change profiles,
follows, notifications and reviews. The fixture in `frontend/e2e/fixtures.ts` logs in a fresh
context for every test (refresh tokens are single-use, so a shared storage state would be
invalidated by the second test) and restores the follow state of the seeded opportunities
afterwards.

Specs select elements by their visible text, labels and placeholders. Run the end-to-end
suite after any change to a page, a label or a placeholder.

Other useful targets: `make qa-e2e-ui` (Playwright UI mode), `make qa-e2e-mobile`
(mobile project only).

### Visual regression baselines

The baselines live in `frontend/e2e/__screenshots__/visual/` and are committed: login,
opportunity list, opportunity detail and catalogues, each in light and dark themes. They
are versioned on purpose: without a hosted CI to generate them, a fresh clone must be able
to run `make qa-visual` immediately. The tolerance is a maximum pixel-difference ratio of
1 % with animations disabled. Regenerate them with `make qa-visual-update` only when a UI
change is intentional, and commit the new images with that change.

### Accessibility

`frontend/e2e/a11y.spec.ts` runs axe-core with the `wcag2a` and `wcag2aa` tags over the main
pages (home, opportunities, catalogues, profile, user administration and the opportunity
detail) in both themes, plus the login page, and fails on any violation of `critical` or
`serious` impact. It also checks visible focus while tabbing through the login form and
that `Esc` closes the detail and returns focus to the page.

## Writing new tests

| Change | Test to add |
| --- | --- |
| New domain rule | Unit test of the pure function or service, through the module's public interface |
| New or changed endpoint | API test with `TestClient` and a fake; classify the route in `test_matriz_autorizacion.py` |
| New repository query | Integration test against PostgreSQL |
| New index or migration with performance intent | Integration test that asserts the index exists (see `test_indices_integration.py`) |
| New user-visible flow | Playwright spec under `frontend/e2e/` |
| Frontend helper, guard or API call | Vitest unit test next to the file |
| Bug fix | A regression test that fails without the fix |
| Operational script behaviour | Process-level test of exit codes and messages (see `test_scripts_operacion.py`, `test_lazy_route_budget.py`) |

A good test asserts every observable effect of the rule it covers: the status code, the
response body, and, for rejected input, that stored data did not change.

## AI in tests

- The AI client is always tested with a replaced HTTP layer.
- The end-to-end suite uses analyses that `qa_seed.py` inserts already processed; it never
  calls a provider.
- A smoke test against a real provider is a manual procedure (it costs tokens and its output
  is not deterministic). It is listed among the manual cases in
  [Quality assurance](../08-quality/index.md).
