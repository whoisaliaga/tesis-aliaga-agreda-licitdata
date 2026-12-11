#!/usr/bin/env bash
# Runs the integration suite against the Compose PostgreSQL and a disposable Redis.
#
# The main stack keeps Redis on the internal network, so the quota tests (which
# need a real Redis) were always skipped. This script starts an ephemeral
# `redis-test` on 127.0.0.1:6380 with its own Compose project, runs the suite and
# removes the disposable service even when pytest fails.
#
# Usage: scripts/test_integration.sh [pytest args...]
set -euo pipefail

cd "$(dirname "$0")/.."
RAIZ="$(pwd)"

PROYECTO="licitdata-test"
# Absolute path: the cleanup trap also runs after `cd backend`, where the
# relative file would not resolve.
COMPOSE_TEST=(docker compose -p "$PROYECTO" -f "$RAIZ/docker-compose.test.yml")

DATABASE_URL_TEST="${LICITDATA_TEST_DATABASE_URL:-postgresql://postgres:postgres@localhost:5435/licitdata}"
REDIS_URL_TEST="${LICITDATA_TEST_REDIS_URL:-redis://localhost:6380/0}"

SCRATCH="$(mktemp -d /tmp/opencode/qa-cuota-XXXXXX)"

limpiar() {
  "${COMPOSE_TEST[@]}" down -v >/dev/null 2>&1 || true
  rm -rf "$SCRATCH"
}
trap limpiar EXIT

"${COMPOSE_TEST[@]}" up -d --wait redis-test

cd backend
export LICITDATA_TEST_DATABASE_URL="$DATABASE_URL_TEST"
export LICITDATA_TEST_REDIS_URL="$REDIS_URL_TEST"

uv run pytest -o addopts="" -m integration "$@"

# La puerta tiene que demostrar que la cuota contra Redis se ejecutó de verdad.
# pytest sale con 0 aunque los diez tests se omitan, así que un salto silencioso
# dejaría la puerta en verde sin probar nada. El veredicto sale del ESTADO DE
# SALIDA de pytest y del informe estructurado (no de leer el texto de la
# consola): un "9 passed, 1 failed" no puede pasar por verde.
INFORME="$SCRATCH/cuota.xml"
SALIDA="$SCRATCH/cuota.log"
set +e
# `-o addopts=""` anula el `-m 'not integration'` de pyproject: sin él, pytest
# deselecciona estos tests y sale con 5 ("no se recolectó nada").
uv run pytest -o addopts="" -m integration tests/test_ratelimit_redis.py \
  --junit-xml="$INFORME" > "$SALIDA" 2>&1
ESTADO_CUOTA=$?
set -e
cat "$SALIDA"

if [ "$ESTADO_CUOTA" -ne 0 ]; then
  echo "ERROR: la suite de cuota contra Redis falló (estado de salida $ESTADO_CUOTA)." >&2
  exit "$ESTADO_CUOTA"
fi

CONTEO="$(python3 - "$INFORME" <<'PY'
import sys
import xml.etree.ElementTree as ET

raiz = ET.parse(sys.argv[1]).getroot()
suites = raiz.findall(".//testsuite") or [raiz]
totales = {"tests": 0, "skipped": 0, "failures": 0, "errors": 0}
for suite in suites:
    for clave in totales:
        totales[clave] += int(suite.get(clave, 0) or 0)
print(" ".join(str(totales[clave]) for clave in ("tests", "skipped", "failures", "errors")))
PY
)"
echo "   cuota contra Redis (tests, omitidos, fallos, errores): $CONTEO"

TESTS_EJECUTADOS="$(echo "$CONTEO" | cut -d' ' -f1)"
OMITIDOS="$(echo "$CONTEO" | cut -d' ' -f2)"
FALLOS="$(echo "$CONTEO" | cut -d' ' -f3)"
ERRORES="$(echo "$CONTEO" | cut -d' ' -f4)"

if [ "${TESTS_EJECUTADOS:-0}" -lt 1 ] || [ "${OMITIDOS:-0}" -ne 0 ]; then
  echo "ERROR: la suite de cuota contra Redis no se ejecutó completa: la puerta no probó nada." >&2
  exit 1
fi
if [ "${FALLOS:-0}" -ne 0 ] || [ "${ERRORES:-0}" -ne 0 ]; then
  echo "ERROR: la suite de cuota contra Redis reportó fallos." >&2
  exit 1
fi
