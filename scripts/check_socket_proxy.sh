#!/bin/sh
# Valida la allowlist del docker-socket-proxy (tecnativa) a partir de su
# entorno, una variable `CLAVE=valor` por línea en stdin.
#
# Uso:  docker inspect <proxy> --format '{{range .Config.Env}}{{println .}}{{end}}' \
#         | scripts/check_socket_proxy.sh
#
# Es una LISTA BLANCA, no una lista negra: toda variable activada (`=1`) que
# no esté en la lista de APIs de lectura permitidas es un fallo, incluidas las
# APIs que la imagen añada en el futuro y que este script no conoce.
#
# Reglas:
#   - Sin entrada no hay veredicto: si `docker inspect` falla, es un fallo.
#   - CONTAINERS=1 es obligatorio: es la API que usa el colector de logs.
#   - Solo pueden estar activadas las APIs de lectura de PERMITIDAS; cualquier
#     otra activación (POST, ALLOW_START, EXEC, SECRETS...) es un fallo.
#   - Una clave repetida con valores distintos es un fallo: el chequeo no
#     adivina cuál de los dos usa el proxy.
#   - Las APIs de lectura abiertas además de CONTAINERS se informan.
#
# Salida: una línea por veredicto. Código 0 si la allowlist es válida, 1 si no.
set -u

PERMITIDAS="CONTAINERS NETWORKS EVENTS IMAGES VOLUMES INFO PING VERSION"

entorno="$(cat)"

if [ -z "$(printf '%s' "$entorno" | tr -d '[:space:]')" ]; then
  printf 'FALLA no se recibió el entorno del proxy (¿falló docker inspect?)\n'
  exit 1
fi

fallos=0
falla() { printf 'FALLA %s\n' "$1"; fallos=$((fallos + 1)); }

permitida() {
  for api in $PERMITIDAS; do
    [ "$api" = "$1" ] && return 0
  done
  return 1
}

# Claves repetidas con valores distintos.
repetidas="$(printf '%s\n' "$entorno" | grep -E '^[A-Z_][A-Z0-9_]*=' | sort -u \
  | sed 's/=.*//' | uniq -d)"
for clave in $repetidas; do
  falla "$clave aparece con valores distintos: no se puede saber cuál usa el proxy"
done

# Toda activación fuera de la lista blanca es un fallo.
activadas="$(printf '%s\n' "$entorno" | sed -n 's/^\([A-Z_][A-Z0-9_]*\)=1$/\1/p' | sort -u)"
for clave in $activadas; do
  permitida "$clave" || falla "$clave=1 no está en la lista blanca de APIs de lectura"
done

printf '%s\n' "$activadas" | grep -qx CONTAINERS \
  || falla "CONTAINERS no está habilitada: el colector de logs no puede leer los contenedores"

if [ "$fallos" -gt 0 ]; then
  exit 1
fi

abiertas=""
for clave in $activadas; do
  [ "$clave" = "CONTAINERS" ] || abiertas="$abiertas $clave"
done
if [ -n "$abiertas" ]; then
  printf 'OK solo lectura (contenedores y además, en lectura:%s)\n' "$abiertas"
else
  printf 'OK solo lectura (contenedores)\n'
fi
