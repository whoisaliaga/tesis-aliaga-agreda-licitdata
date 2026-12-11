#!/usr/bin/env bash
# Prueba de restauración: restaura el dump en un PostgreSQL aislado y desechable,
# verifica el contenido y borra todo al terminar. No toca la base de desarrollo.
#
#   scripts/restore_test.sh                     # último backup
#   scripts/restore_test.sh backups/2026...     # backup concreto
#   scripts/restore_test.sh --verificacion      # solo valida dump y checksum
#
# El PostgreSQL de prueba corre en un contenedor efímero con su propio volumen y
# un puerto distinto al de desarrollo (RESTORE_TEST_PUERTO, 55433 por defecto).
set -euo pipefail

cd "$(dirname "$0")/.."
DESTINO="${BACKUP_DIR:-backups}"
PUERTO="${RESTORE_TEST_PUERTO:-55433}"
IMAGEN="${RESTORE_TEST_IMAGEN:-postgres:16-alpine}"
SOLO_VERIFICACION=0
CARPETA=""

usage() {
  cat <<'EOF'
Uso: scripts/restore_test.sh [--verificacion] [carpeta-de-backup]

  --verificacion   Solo valida el dump, su checksum y el espejo del bucket.
                   No levanta ningún contenedor.
  carpeta-de-backup  Backup a probar (por defecto, el más reciente).
EOF
}

for arg in "$@"; do
  case "$arg" in
    --verificacion) SOLO_VERIFICACION=1 ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "Opción desconocida: $arg" >&2; usage >&2; exit 2 ;;
    *) CARPETA="$arg" ;;
  esac
done

if [ -z "$CARPETA" ]; then
  # Se toma el backup más reciente COMPLETO: un backup fallado a medias no
  # tiene checksum y no se puede restaurar.
  for candidato in $(ls -d "$DESTINO"/*/ 2>/dev/null | sort -r); do
    candidato="${candidato%/}"
    if [ -f "$candidato/licitdata.dump" ] && [ -f "$candidato/licitdata.dump.sha256" ] \
       && [ -f "$candidato/alembic_version.txt" ] && [ -f "$candidato/objetos.txt" ] \
       && [ -f "$candidato/tablas.txt" ] && [ -f "$candidato/filas.txt" ]; then
      CARPETA="$candidato"
      break
    fi
  done
  [ -n "$CARPETA" ] || { echo "No hay backups completos en $DESTINO" >&2; exit 1; }
fi
CARPETA="${CARPETA%/}"

for archivo in licitdata.dump licitdata.dump.sha256 alembic_version.txt objetos.txt \
               tablas.txt filas.txt; do
  if [ ! -f "$CARPETA/$archivo" ]; then
    echo "FALTA $CARPETA/$archivo: el backup no está completo" >&2
    exit 1
  fi
done

echo ">> Verificando integridad de $CARPETA"
( cd "$CARPETA" && sha256sum -c licitdata.dump.sha256 )

echo ">> Contenido del backup"
echo "   dump: $(du -h "$CARPETA/licitdata.dump" | cut -f1)"
echo "   objetos del bucket: $(cat "$CARPETA/objetos.txt")"
echo "   migracion: $(cat "$CARPETA/alembic_version.txt")"

if [ "$SOLO_VERIFICACION" -eq 1 ]; then
  echo "VERIFICACION OK (no se restauró nada)"
  exit 0
fi

NOMBRE="licitdata-restore-test-$$"
VOLUMEN="$NOMBRE-datos"
limpiar() {
  docker rm -f -v "$NOMBRE" >/dev/null 2>&1 || true
  docker volume rm -f "$VOLUMEN" >/dev/null 2>&1 || true
}
trap limpiar EXIT

echo ">> Restaurando en un PostgreSQL aislado (puerto $PUERTO, contenedor $NOMBRE)"
docker run -d --name "$NOMBRE" \
  -p "127.0.0.1:$PUERTO:5432" \
  -v "$VOLUMEN:/var/lib/postgresql/data" \
  -e POSTGRES_PASSWORD=restore -e POSTGRES_DB=licitdata \
  "$IMAGEN" >/dev/null

intentos=0
until docker exec "$NOMBRE" pg_isready -U postgres -d licitdata >/dev/null 2>&1; do
  intentos=$(( intentos + 1 ))
  if [ "$intentos" -ge 60 ]; then
    echo "El PostgreSQL de prueba no arrancó a tiempo" >&2
    exit 1
  fi
  sleep 1
done

# `--no-owner` descarta la pertenencia y `--no-acl` los GRANT: el dump de un
# despliegue con mínimo privilegio trae GRANT a `licitdata_app` y `licitdata_exporter`,
# roles que no existen en esta base aislada. Sin `--no-acl` la restauración
# terminaba con 82 errores ignorados y el backup parecía bueno sin serlo.
# `--exit-on-error` hace que cualquier error real corte la prueba.
docker exec -i "$NOMBRE" pg_restore -U postgres -d licitdata \
  --no-owner --no-acl --exit-on-error < "$CARPETA/licitdata.dump"

consulta() { docker exec "$NOMBRE" psql -U postgres -d licitdata -tAc "$1" 2>/dev/null || true; }
original() { docker compose exec -T db psql -U postgres -d licitdata -tAc "$1" 2>/dev/null || true; }

FALLOS=0
verificar() {
  if [ "$2" = "$3" ]; then echo "   ok   $1 = $2"; else echo "   FALLA $1: restaurado=$2 original=$3"; FALLOS=1; fi
}

echo ">> Verificación contra el manifiesto del propio backup"
TABLAS_RESTAURADAS="$(consulta "select count(*) from information_schema.tables where table_schema='public'")"
verificar "numero de tablas" "$TABLAS_RESTAURADAS" "$(cat "$CARPETA/tablas.txt")"
verificar "version de migracion" "$(consulta 'select version_num from alembic_version')" "$(cat "$CARPETA/alembic_version.txt")"

# La base restaurada tiene que coincidir con el manifiesto de filas del
# backup (filas.txt). Comparar con la base de desarrollo no prueba el backup:
# esa base pudo cambiar después del dump.
while IFS='|' read -r tabla filas; do
  [ -n "$tabla" ] || continue
  verificar "filas de $tabla" "$(consulta "select count(*) from \"$tabla\"")" "$filas"
done < "$CARPETA/filas.txt"

echo ">> Comparación informativa con la base de desarrollo (solo lectura)"
TABLAS_DESARROLLO="$(original "select count(*) from information_schema.tables where table_schema='public'")"
if [ "$TABLAS_DESARROLLO" != "$TABLAS_RESTAURADAS" ]; then
  echo "   nota  el desarrollo tiene $TABLAS_DESARROLLO tablas y el dump $TABLAS_RESTAURADAS: la base cambio despues del backup"
fi
for tabla in usuarios licitaciones licitaciones_documentos analisis_presente; do
  restauradas="$(consulta "select count(*) from $tabla")"
  desarrollo="$(original "select count(*) from $tabla")"
  if [ -z "$desarrollo" ] || [ "$restauradas" = "$desarrollo" ]; then
    continue
  fi
  echo "   nota  $tabla: restaurado=$restauradas desarrollo=$desarrollo (la base de desarrollo cambio despues del backup)"
done

echo ">> Objetos del bucket"
ESPERADOS="$(cat "$CARPETA/objetos.txt")"
ENCONTRADOS="$(find "$CARPETA/bucket" -type f | wc -l)"
verificar "objetos en el espejo" "$ENCONTRADOS" "$ESPERADOS"

if [ "$FALLOS" -ne 0 ]; then echo "RESTAURACIÓN CON DIFERENCIAS"; exit 1; fi
echo "RESTAURACIÓN VERIFICADA"
