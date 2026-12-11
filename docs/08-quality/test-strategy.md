# Test strategy

This page states what the LicitData test suites are expected to prove, at which level each
property is verified, which environments and data they use, and why the strategy is shaped
the way it is. The practical instructions for writing and running tests are in
[Development](../12-development/index.md).

## Objectives

1. Show that every user-visible capability works end to end in a browser against the real
   stack.
2. Show that the authorisation boundary holds on every route, for every role.
3. Show that ingestion, document processing and analysis behave correctly under their
   documented failure modes: source errors and rate limits, malformed or oversized
   documents, invalid AI responses, missing AI configuration.
4. Pin security controls with regression tests so that a later change cannot silently
   remove them.
5. Keep the whole verification repeatable from the command line on one workstation.

## Test levels

```mermaid
flowchart TB
    E2E["End to end (Playwright)<br/>user flows, accessibility, visual regression"]
    INT["Integration (pytest + PostgreSQL + Redis)<br/>SQL, indexes, authorisation matrix, quotas"]
    FU["Frontend unit (Vitest)<br/>helpers, guards, API client, components"]
    BU["Backend unit and API (pytest + fakes)<br/>domain rules, services, routers, clients, scripts"]
    STATIC["Static analysis<br/>ruff, mypy, tsc, eslint, secret scan, dependency audit"]
    E2E --- INT --- FU --- BU --- STATIC
```

| Level | Tool | Scope | Environment | Data |
| --- | --- | --- | --- | --- |
| Static analysis | `ruff` (with `S` Bandit-derived and `C90` complexity rules), `mypy`, `tsc`, `eslint` | Source code | Workstation | Source |
| Backend unit and API | pytest, FastAPI `TestClient` | Domain rules, application services, routers, external clients with replaced HTTP, operational scripts | Workstation, no external services | In-memory fakes (`backend/tests/fakes/`) |
| Backend integration | pytest, marker `integration` | Repositories and SQL, migrations and indexes, authorisation matrix over every route, Redis quota script | Compose PostgreSQL on port 5435, disposable Redis on port 6380 | Rows created and removed by each test module |
| Frontend unit and component | Vitest, Testing Library, jsdom | Helpers, formatting, route guards, API client, selected components | Workstation | Mocks |
| End to end | Playwright (Chromium desktop and Pixel 7 mobile; Firefox and WebKit on demand) | Complete user flows through the web interface | Full Docker stack | Deterministic QA data (`make qa-seed`) |
| Accessibility | Playwright with axe-core (`wcag2a`, `wcag2aa`) | Main pages in light and dark themes | Full Docker stack | QA data |
| Visual regression | Playwright screenshots | Login, opportunity list, detail and catalogues, light and dark | Full Docker stack | QA data, committed baselines |
| Contract | `make contract` and diff | OpenAPI document and generated frontend types | Workstation | Source |
| Supply chain | `pip-audit`, `npm audit` (`make audit`) | Production dependency sets | Workstation | Lock files |
| Documentation | `scripts/check_docs.py`, `mkdocs build --strict` (`make docs`) | Markdown under `docs/` and the root files | Workstation | Source |

### Environments

There are three verification environments:

- **Development**: the workstation. Unit, integration, static analysis, contract, audit and
  documentation checks.
- **QA**: the full Docker stack on the workstation with the deterministic data set.
  End-to-end, accessibility, visual regression, smoke and acceptance runs.
- **Server**: a staging or production host started with `make up-prod`. Post-deployment
  checks follow the operational procedures in [Operations](../10-operations/index.md).

## Design choices and their rationale

### Fakes over mocks in the backend

Every backend module defines its persistence and external access as ports in its
`application` layer, implemented in `infrastructure`. Tests replace those ports with
in-memory fakes that behave like the real thing (they store and return data, record
queries, and can be told to fail). Tests then assert outcomes: HTTP status and body,
resulting state, emitted alerts. This keeps the large unit suite fast and independent of
PostgreSQL, and it makes the tests resistant to refactoring, because they do not encode the
sequence of internal calls.

The cost is that fakes can drift from the real SQL. The integration suite exists to close
that gap: every repository query has an integration test against a migrated PostgreSQL.

### Integration tests opt in

Integration tests are excluded by default (`addopts = "-q -m 'not integration'"`) and skip
themselves when `LICITDATA_TEST_DATABASE_URL` is not set. A developer can run the unit suite
anywhere in seconds. The trade-off is that a green unit run proves nothing about SQL,
routes or roles, so the integration suite is a separate, mandatory gate for changes in
those areas, and `scripts/test_integration.sh` refuses to report success if the Redis quota
tests were skipped.

### An authorisation matrix generated from the contract

`backend/tests/test_matriz_autorizacion.py` reads every path from the OpenAPI document and
calls it with no session and with each role. It asserts `401` without a session and `403`
for every role below the endpoint's minimum. The classification of each endpoint is written
in the test, so a new endpoint fails the suite until someone decides who may call it.
Public endpoints are checked to answer without a session. This turns access control from a
review item into an exhaustive, mechanical check.

### Browser tests as the main frontend safety net

Most frontend behaviour is composition of Ant Design components, routing and server state.
Unit-testing every screen would mostly test the libraries. The strategy therefore puts the
screens under Playwright, which exercises the real API, the real database and the real
browser, and keeps Vitest for logic with its own rules: date and amount formatting,
refresh-token handling, route guards, the API client, filters and the command palette. The
frontend unit coverage threshold is set accordingly (see [Quality gates](quality-gates.md)).

### Deterministic, re-created test data

The end-to-end suite runs `backend/scripts/qa_seed.py` in its global setup before every
run. The seed inserts opportunities, documents, bidders, notifications and already
processed analyses under the `QA-` prefix, and resets the state it owns. Each test logs in
with a fresh browser context, because refresh tokens are single-use, and restores the follow
state it may have changed. The suite is therefore repeatable and order-independent, at the
cost of running with one worker.

### AI is never called by automated tests

LLM output costs money and is not deterministic. The AI client is tested with a replaced
HTTP layer covering valid JSON, invalid JSON with one repair attempt, timeouts, rate limits
and citation filtering (`test_ia.py`, `test_ia_screening.py`). End-to-end tests use
analyses inserted already processed. The behaviour of a real provider is verified by a
manual smoke procedure (TC-MAN-01 in the [Test catalogue](test-catalogue.md)).

### Operational scripts are tested as processes

Scripts that operators depend on are tested by running them as subprocesses and asserting
exit codes and messages: the load-baseline tool refuses to run without credentials and
refuses a password passed as an argument (`test_scripts_operacion.py`); the lazy-route
budget fails when there is no build to measure (`test_lazy_route_budget.py`); the production
Compose check rejects a service that lacks a mandatory variable
(`test_check_compose_configuracion.py`); the production `.env` checker rejects unsafe values
(`test_check_env_produccion.py`).

## Entry criteria

Testing of a change starts when:

- the backend and the frontend build;
- migrations apply to an empty database (`make migrate` or the `migrate` service);
- `make qa-seed` runs without errors on the migrated database.

The exit criteria are the [Quality gates](quality-gates.md).

## Roles and responsibilities

| Role | Responsibility |
| --- | --- |
| Author of a change | Writes the tests with the change, runs the relevant gates before opening a pull request |
| Reviewer | Confirms that behaviour changes carry tests and documentation, and that regenerated artefacts are committed |
| Release owner | Runs the full gate before a release and records the result |

## Trade-offs and limitations of the strategy

| Choice | Benefit | Cost |
| --- | --- | --- |
| Local gates, no hosted CI | No external dependency, same results on every machine, no credentials in third-party services | Discipline: a gate that is not run does not protect anything |
| Fakes in unit tests | Fast, refactor-proof tests | Requires an integration test for every query to avoid drift |
| One database for integration and end-to-end suites | One stack to run, realistic data | The two suites must not run concurrently |
| End-to-end over frontend unit tests | Tests real behaviour, fewer brittle tests | Slower feedback, selectors depend on visible text |
| No real AI in automation | Free, deterministic suites | Provider-specific failure modes are only seen in manual smoke tests and production metrics |

The remaining gaps are listed in [Limitations](limitations.md).
