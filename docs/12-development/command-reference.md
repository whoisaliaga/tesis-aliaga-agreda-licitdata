# Command reference

Every routine task has a `make` target in the root `Makefile`. This page lists them by
purpose, with the command each one runs. `make help` prints a short description of the main
targets.

## Setup and stack

| Target | Runs | Notes |
| --- | --- | --- |
| `setup` | `uv sync --extra dev` (backend), `npm ci` (frontend), `git config core.hooksPath .githooks` | Once per clone |
| `up` | `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build` | Core services |
| `up-obs` | Same with `--profile observability` | Adds Prometheus, Grafana, Loki, Alloy, socket proxy and exporters |
| `up-ia` | Same with `--profile ia` | Adds `analisis-worker` |
| `up-all` | Same with both profiles | Every service |
| `down` | `docker compose ... down` | Keeps volumes |
| `logs` | `docker compose ... logs -f api web` | Follows API and web logs |
| `up-prod` | `check-prod-compose`, then `docker compose -f docker-compose.yml -f docker-compose.prod.yml config`, `up -d migrate`, `up -d --build` | Servers only; see [Operations](../10-operations/index.md) |
| `ps-prod` | `docker compose ... ps` with the production files | Server status |
| `down-prod` | `docker compose ... down` with the production files | Keeps volumes |

## Running outside Docker

| Target | Runs |
| --- | --- |
| `migrate` | `uv run alembic upgrade head` in `backend/` |
| `api` | `uv run uvicorn licitdata.main:app --reload --port 5099` in `backend/` |
| `web` | `npm run dev` in `frontend/` |
| `crear-admin` | `uv run python -m licitdata.cli crear-admin --email "$(EMAIL)" --nombre "$(NOMBRE)"` |

## Tests

| Target | Runs |
| --- | --- |
| `test` | `test-back` and `test-front` |
| `test-back` | `uv run pytest` in `backend/` (integration excluded by `addopts`) |
| `test-front` | `npm test` (Vitest) in `frontend/` |
| `test-integration` | `bash scripts/test_integration.sh` (PostgreSQL of the stack plus disposable Redis) |
| `cov-back` | `uv run pytest --cov=licitdata --cov-report=term-missing --cov-fail-under=78` |
| `qa-cov` | `npm run test:cov` (Vitest coverage with thresholds) |
| `qa-seed` | `uv run python scripts/qa_seed.py` in `backend/` |
| `qa-e2e` | `npm run test:e2e` (Playwright) |
| `qa-e2e-ui` | `npm run test:e2e:ui` (Playwright UI mode) |
| `qa-e2e-mobile` | `npx playwright test --project=mobile` |
| `qa-a11y` | `npx playwright test e2e/a11y.spec.ts --project=chromium` |
| `qa-visual` | `E2E_VISUAL=1 npx playwright test --project=visual` |
| `qa-visual-update` | Same with `--update-snapshots` |
| `load-baseline` | `python3 scripts/load_baseline.py $(ARGS)`; needs `LICITDATA_LOAD_EMAIL` and `LICITDATA_LOAD_PASSWORD` |

## Static analysis, build and budgets

| Target | Runs |
| --- | --- |
| `lint` | `ruff check src tests`, `mypy src`, `npm run typecheck`, `npm run lint` |
| `build` | `npm run build` (type check, then `vite build`) |
| `bundle-budget` | `python3 scripts/check_bundle_budget.py` |
| `lazy-route-budget` | `python3 scripts/check_lazy_route_budget.py` |
| `budget` | Both budgets |
| `audit` | `pip-audit` over the frozen production export of `uv.lock`; `npm audit --omit=dev` |

## Contract and documentation

| Target | Runs |
| --- | --- |
| `contract` | Writes `backend/openapi.json` from `licitdata.main:app`, then `npm run gen:api` |
| `api-reference` | `python3 scripts/generar_referencia_api.py` |
| `docs` | `generar_referencia_api.py --check`, `scripts/check_docs.py`, `mkdocs build --strict` with `docs/requirements.txt` |

## Configuration checks

| Target | Runs |
| --- | --- |
| `check-prod-compose` | `scripts/check_compose_configuracion.sh`: validates the production Compose file with the backend's own configuration rules, inside the backend environment |

## Scripts without a make target

| Command | Purpose |
| --- | --- |
| `bash scripts/smoke_stack.sh [API_URL] [WEB_URL]` | Smoke test of a running stack (defaults `http://127.0.0.1:5099` and `http://127.0.0.1:8183`) |
| `scripts/uat_evidencia.sh [--rapido] [--destino DIR]` | Acceptance checks with an evidence report |
| `python3 scripts/verificar_secretos.py [--arbol]` | Credential scan of the working tree, and of Git history without `--arbol` |
| `python3 scripts/check_env_produccion.py [path/to/.env]` | Validates a production `.env` |

## Administrative command line

`python -m licitdata.cli <command>` (inside the `api` container or the backend environment)
exposes administrative commands defined in `backend/src/licitdata/cli.py`:

| Command | Purpose |
| --- | --- |
| `crear-admin` | Create the first superadmin |
| `mfa-habilitar`, `mfa-confirmar`, `mfa-deshabilitar` | Manage the TOTP second factor of an account |
| `sincronizar` | Synchronise opportunities from SECOP II |
| `backfill` | Load a date range of operational processes (idempotent) |
| `retener` | Apply retention to closed opportunities |
| `marcar-participacion` | Mark participation |
| `sincronizar-oferentes` | Synchronise bidders |
| `documentos-indexar` | Index documents |
| `generar-alertas` | Generate close-date alerts |

Run `python -m licitdata.cli <command> --help` for the arguments of each command.
