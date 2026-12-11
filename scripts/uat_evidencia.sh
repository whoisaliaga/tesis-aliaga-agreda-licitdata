#!/usr/bin/env bash
# Recolecta la evidencia de una corrida de aceptación (O-09).
#
# La UAT la firma el cliente. Este script deja el respaldo de esa firma: ejecuta
# las comprobaciones automáticas del stack QA, guarda el registro de cada una y
# escribe un informe con el entorno, la fecha y el resultado. El informe es lo
# que se adjunta al acta.
#
# Uso:
#   scripts/uat_evidencia.sh                     # evidencia en evidencias/uat-<fecha>/
#   scripts/uat_evidencia.sh --destino /ruta     # otro destino
#   scripts/uat_evidencia.sh --rapido            # solo el smoke (para una demo corta)
#
# No modifica los datos del cliente: siembra los datos de QA deterministas en el
# stack QA y solo lee el resto.
set -uo pipefail

cd "$(dirname "$0")/.."
RAIZ="$(pwd)"

DESTINO=""
RAPIDO=0
while [ $# -gt 0 ]; do
  case "$1" in
    --destino) DESTINO="$2"; shift 2 ;;
    --rapido) RAPIDO=1; shift ;;
    -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
    *) echo "Opción desconocida: $1" >&2; exit 2 ;;
  esac
done

Sello="$(date +%Y%m%d-%H%M%S)"
[ -n "$DESTINO" ] || DESTINO="$RAIZ/evidencias/uat-$Sello"
mkdir -p "$DESTINO"
LOG="$DESTINO/registro.log"

declare -a RESULTADOS=()

ejecuta() {
  local nombre="$1"; shift
  local salida="$DESTINO/$(echo "$nombre" | tr ' /' '__').log"
  echo ">> $nombre" | tee -a "$LOG"
  if "$@" > "$salida" 2>&1; then
    RESULTADOS+=("| $nombre | OK | $(basename "$salida") |")
    echo "   OK" | tee -a "$LOG"
  else
    RESULTADOS+=("| $nombre | FALLA | $(basename "$salida") |")
    echo "   FALLA (registro en $salida)" | tee -a "$LOG"
  fi
}

echo "== Evidencia de aceptación ($Sello)" | tee -a "$LOG"

# ── Entorno ─────────────────────────────────────────────────────────────────
{
  echo "Fecha (America/Bogota): $(TZ=America/Bogota date '+%Y-%m-%d %H:%M:%S %Z')"
  echo "Host: $(hostname)"
  echo "Commit: $(git rev-parse --short HEAD) ($(git branch --show-current))"
  echo "Servidores:"
  docker compose ps --format '{{.Service}} {{.Status}}' 2>/dev/null | sed 's/^/  /'
} > "$DESTINO/entorno.txt" 2>&1
echo ">> entorno" | tee -a "$LOG"

# ── Comprobaciones ──────────────────────────────────────────────────────────
# El smoke va AL FINAL a propósito: su comprobación del límite por IP deja la
# IP del host bloqueada durante cinco minutos, y las suites que inician sesión
# después fallarían por eso y no por un defecto del producto.
ejecuta "Semilla de datos de QA" make qa-seed

if [ "$RAPIDO" -eq 0 ]; then
  ejecuta "Suite E2E" make qa-e2e
  ejecuta "Accesibilidad" make qa-a11y
  ejecuta "Regresión visual" make qa-visual
  ejecuta "Suite de integración" make test-integration
  ejecuta "Pruebas de backend" make test-back
  ejecuta "Pruebas de frontend" make test-front
  ejecuta "Análisis estático" make lint
  ejecuta "Documentación" make docs
fi

ejecuta "Smoke del stack" bash scripts/smoke_stack.sh

# ── Informe ─────────────────────────────────────────────────────────────────
INFORME="$DESTINO/informe.md"
{
  echo "# Evidencia de aceptación (UAT)"
  echo
  echo "Generado el $(TZ=America/Bogota date '+%Y-%m-%d %H:%M:%S %Z') en \`$(hostname)\`."
  echo "Commit \`$(git rev-parse --short HEAD)\` de la rama \`$(git branch --show-current)\`."
  echo
  echo "| Comprobación | Resultado | Registro |"
  echo "|---|---|---|"
  printf '%s\n' "${RESULTADOS[@]}"
  echo
  echo "## Cómo reproducir"
  echo
  echo '```bash'
  echo "scripts/uat_evidencia.sh"
  echo '```'
  echo
  echo "## Casos manuales pendientes"
  echo
  echo "Los casos que no se automatizan están en [Casos de prueba](test-cases.md) y"
  echo "en el [paquete de UAT](uat-pack.md): TC-MAN-01 (proveedor de IA real),"
  echo "TC-MAN-02 (restauración), TC-MAN-03 (HTTPS) y TC-MAN-04 (comprobaciones"
  echo "tras la instalación)."
} > "$INFORME"

fallos="$(grep -c 'FALLA' "$INFORME" || true)"
echo
echo "== Informe: $INFORME"
echo "== Comprobaciones con fallo: ${fallos:-0}"
exit $((fallos > 0 ? 1 : 0))
