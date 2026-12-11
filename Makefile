.PHONY: help setup up up-obs up-ia up-all down logs migrate api web test test-back test-front test-integration lint build contract docs api-reference audit cov-back bundle-budget lazy-route-budget budget qa-seed qa-e2e qa-e2e-ui qa-e2e-mobile qa-a11y qa-visual qa-visual-update qa-cov check-prod-compose load-baseline up-prod down-prod ps-prod

# Overlay de desarrollo: solo núcleo por defecto. Producción usa otros `-f`
# (ver docker-compose.prod.yml) y nunca incluye este archivo.
COMPOSE_DEV := docker compose -f docker-compose.yml -f docker-compose.dev.yml
# Servidor (staging y producción): mismo comando; el `.env` del servidor fija
# ENVIRONMENT=staging o ENVIRONMENT=production. Capacidad completa.
COMPOSE_PROD := docker compose -f docker-compose.yml -f docker-compose.prod.yml

help:
	@echo "setup      Instala dependencias de backend y frontend"
	@echo "up         Levanta el núcleo del stack (sin observabilidad ni IA)"
	@echo "up-obs     Levanta el núcleo + observabilidad (Prometheus/Grafana/Loki)"
	@echo "up-ia      Levanta el núcleo + worker de análisis (IA)"
	@echo "up-all     Levanta el stack completo (núcleo + observabilidad + IA)"
	@echo "down       Detiene el stack"
	@echo "up-prod    Servidor (staging/producción): valida, migra y levanta con capacidad completa"
	@echo "ps-prod    Estado de los servicios del servidor"
	@echo "down-prod  Detiene el stack del servidor (conserva los volúmenes)"
	@echo "migrate    Aplica migraciones Alembic"
	@echo "api        API en modo desarrollo (sin Docker)"
	@echo "web        Frontend en modo desarrollo"
	@echo "test       pytest + vitest"
	@echo "test-integration  pytest de integración contra PostgreSQL migrado"
	@echo "lint       ruff + mypy + tsc + eslint"
	@echo "build      Build de producción del frontend"
	@echo "contract   Regenera openapi.json y los tipos del frontend"
	@echo "bundle-budget     Verifica el presupuesto gzip de la carga inicial"
	@echo "lazy-route-budget Verifica el presupuesto gzip de los chunks lazy (exige el build: make build)"
	@echo "budget      Ejecuta los dos presupuestos de bundle"
	@echo "docs       Valida y construye la documentación con MkDocs en modo estricto"
	@echo "api-reference Regenera docs/api/reference.md desde el OpenAPI"
	@echo "check-prod-compose  Valida el compose de producción con la config del backend"
	@echo "load-baseline   Línea base de carga de la búsqueda (pide LICITDATA_LOAD_EMAIL y LICITDATA_LOAD_PASSWORD)"

setup:
	cd backend && uv sync --extra dev
	cd frontend && npm ci
	git config core.hooksPath .githooks

up:
	$(COMPOSE_DEV) up -d --build

up-obs:
	$(COMPOSE_DEV) --profile observability up -d --build

up-ia:
	$(COMPOSE_DEV) --profile ia up -d --build

up-all:
	$(COMPOSE_DEV) --profile observability --profile ia up -d --build

down:
	$(COMPOSE_DEV) down

logs:
	$(COMPOSE_DEV) logs -f api web

migrate:
	cd backend && uv run alembic upgrade head

api:
	cd backend && uv run uvicorn licitdata.main:app --reload --port 5099

web:
	cd frontend && npm run dev

test-back:
	cd backend && uv run pytest

test-front:
	cd frontend && npm test

test-integration:
	bash scripts/test_integration.sh

check-prod-compose:
	bash scripts/check_compose_configuracion.sh $(if $(ROOT),$(ROOT),)

load-baseline:
	python3 scripts/load_baseline.py $(ARGS)

qa-seed:
	cd backend && uv run python scripts/qa_seed.py

qa-e2e:
	cd frontend && npm run test:e2e

qa-e2e-ui:
	cd frontend && npm run test:e2e:ui

qa-e2e-mobile:
	cd frontend && npx playwright test --project=mobile

qa-a11y:
	cd frontend && npx playwright test e2e/a11y.spec.ts --project=chromium

qa-visual:
	cd frontend && E2E_VISUAL=1 npx playwright test --project=visual

qa-visual-update:
	cd frontend && E2E_VISUAL=1 npx playwright test --project=visual --update-snapshots

qa-cov:
	cd frontend && npm run test:cov

test: test-back test-front

audit:
	cd backend && uv export --frozen --no-dev --no-emit-project --no-hashes \
		-o /tmp/requirements-audit.txt
	cd backend && uvx pip-audit -r /tmp/requirements-audit.txt
	cd frontend && npm audit --omit=dev

cov-back:
	cd backend && uv run pytest --cov=licitdata --cov-report=term-missing \
		--cov-fail-under=78

lint:
	cd backend && uv run ruff check src tests
	cd backend && uv run mypy src
	cd frontend && npm run typecheck
	cd frontend && npm run lint

build:
	cd frontend && npm run build

bundle-budget:
	python3 scripts/check_bundle_budget.py

lazy-route-budget:
	# El presupuesto es un portón: sin build del frontend NO se mide nada y
	# el comando falla. Para medirlo, antes hay que construir el frontend.
	python3 scripts/check_lazy_route_budget.py

budget: bundle-budget lazy-route-budget

contract:
	cd backend && JWT_SECRET=$${JWT_SECRET:-dev-only-secret-change-me-0123456789abcdef0123456789} uv run python -c "import json; from licitdata.main import app; open('openapi.json','w').write(json.dumps(app.openapi(), ensure_ascii=False, indent=2))"
	cd frontend && npm run gen:api

api-reference:
	python3 scripts/generar_referencia_api.py

docs:
	python3 scripts/generar_referencia_api.py --check
	python3 scripts/check_docs.py
	uv run --with-requirements docs/requirements.txt mkdocs build --strict

crear-admin:
	cd backend && uv run python -m licitdata.cli crear-admin --email "$(EMAIL)" --nombre "$(NOMBRE)"

up-prod: check-prod-compose
	$(COMPOSE_PROD) config > /dev/null
	$(COMPOSE_PROD) up -d migrate
	$(COMPOSE_PROD) up -d --build

ps-prod:
	$(COMPOSE_PROD) ps

down-prod:
	$(COMPOSE_PROD) down
