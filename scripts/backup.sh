#!/usr/bin/env bash
# Backup completo: dump de PostgreSQL + espejo del bucket de MinIO.
#
#   scripts/backup.sh                      # deja todo en ./backups/<fecha>/
#   BACKUP_REMOTE=s3/mi-bucket scripts/backup.sh   # además lo sube fuera del host
#
# BACKUP_REMOTE es "alias/bucket" de un alias de mc ya configurado en
# ~/.mc/config.json. Un backup que vive en la misma máquina no protege de que
# la máquina muera: el destino externo es lo que lo vuelve un backup real.
#
# La configuración (BACKUP_DIR, BACKUP_RETENCION_DIAS, STORAGE_BUCKET,
# BACKUP_REMOTE) se lee del .env del despliegue si existe: el cron corre sin
# entorno y sin esto el backup programado no copiaría nada fuera del host.
#
# Los backups quedan en ./backups/, fuera de Git (ver .gitignore).
set -euo pipefail

RAIZ_SCRIPT="$(cd "$(dirname "$0")" && pwd)"
cd "$RAIZ_SCRIPT/.."
RAIZ="$(pwd)"
# shellcheck source=scripts/lib_entorno.sh
. "$RAIZ_SCRIPT/lib_entorno.sh"

cargar_env_deploy "$RAIZ/.env"

DESTINO="${BACKUP_DIR:-backups}"
RETENCION="${BACKUP_RETENCION_DIAS:-14}"
BUCKET="${STORAGE_BUCKET:-documentos-licitdata}"
SELLO="$(date +%Y%m%d-%H%M%S)"
CARPETA="$DESTINO/$SELLO"
mkdir -p "$CARPETA/bucket"

echo ">> PostgreSQL"

# El dump y el manifiesto de filas tienen que describir la MISMA foto de la
# base. Si el manifiesto se contara después del dump, cualquier escritura que
# caiga en el medio haría que la prueba de restauración viera diferencias en
# un backup perfectamente bueno, y que un dump incompleto pasara por bueno.
#
# Por eso el dump sale de un snapshot exportado por una transacción REPEATABLE
# READ, y el manifiesto se cuenta en esa misma transacción: los dos describen
# el mismo estado del motor.
CONSULTAS_FILAS="$(docker compose exec -T db psql -U postgres -d licitdata -tAc \
  "select string_agg(format('select %L as tabla, count(*) as filas from %I', table_name, table_name), ' union all ' order by table_name) from information_schema.tables where table_schema='public' and table_type='BASE TABLE'")"

if [ -z "$CONSULTAS_FILAS" ]; then
  echo "ERROR: no hay tablas públicas para el manifiesto de filas." >&2
  exit 1
fi

DIR_SNAPSHOT="$(mktemp -d)"
FIFO_SNAPSHOT="$DIR_SNAPSHOT/psql.in"
SALIDA_SNAPSHOT="$DIR_SNAPSHOT/salida.txt"
mkfifo "$FIFO_SNAPSHOT"

cerrar_sesion_snapshot() {
  exec 3>&- 2>/dev/null || true
  [ -n "${PID_SNAPSHOT:-}" ] && kill "$PID_SNAPSHOT" 2>/dev/null || true
  rm -rf "$DIR_SNAPSHOT"
}
trap cerrar_sesion_snapshot EXIT

docker compose exec -T db psql -U postgres -d licitdata -tA -f - \
  < "$FIFO_SNAPSHOT" > "$SALIDA_SNAPSHOT" 2>&1 &
PID_SNAPSHOT=$!

# Se abre en lectura-escritura para no bloquear esperando al otro extremo.
exec 3<> "$FIFO_SNAPSHOT"
printf 'begin isolation level repeatable read;\nselect pg_export_snapshot();\n' >&3

# La sesión tiene que seguir viva: pg_dump usa el snapshot desde otra
# conexión. Exportar el snapshot no depende del tamaño de la base (es abrir
# una transacción y devolver un identificador), así que acá sí hay un plazo:
# una sesión viva pero colgada dejaría el backup esperando para siempre y
# retendría la sesión sin poder detectar el fallo ni limpiar.
#
# El plazo es corto a propósito (60 s por defecto) y se puede subir con
# BACKUP_ESPERA_SNAPSHOT_SEGUNDOS si el host es lento. El conteo de filas,
# en cambio, no tiene plazo: ese sí depende del tamaño de la base.
ESPERA_SNAPSHOT_SEGUNDOS="${BACKUP_ESPERA_SNAPSHOT_SEGUNDOS:-60}"
case "$ESPERA_SNAPSHOT_SEGUNDOS" in
  ''|*[!0-9]*)
    echo "ERROR: BACKUP_ESPERA_SNAPSHOT_SEGUNDOS tiene que ser un número de segundos." >&2
    exit 1
    ;;
esac

SNAPSHOT=""
for _ in $(seq 1 "$ESPERA_SNAPSHOT_SEGUNDOS"); do
  SNAPSHOT="$(sed -n 's/^\([0-9A-F]\{8\}-[0-9A-F]\{8\}-[0-9A-F]*\)$/\1/p' \
    "$SALIDA_SNAPSHOT" | head -1)"
  [ -n "$SNAPSHOT" ] && break
  if ! kill -0 "$PID_SNAPSHOT" 2>/dev/null; then
    echo "ERROR: la sesión de psql terminó antes de exportar el snapshot." >&2
    sed -n '1,20p' "$SALIDA_SNAPSHOT" >&2
    exit 1
  fi
  sleep 1
done

if [ -z "$SNAPSHOT" ]; then
  echo "ERROR: PostgreSQL no exportó el snapshot del backup en $ESPERA_SNAPSHOT_SEGUNDOS s." >&2
  echo "       Sin snapshot no hay manifiesto coherente con el dump: se aborta." >&2
  echo "       Si el host es lento, subí BACKUP_ESPERA_SNAPSHOT_SEGUNDOS." >&2
  exit 1
fi

docker compose exec -T db pg_dump -U postgres -Fc --snapshot="$SNAPSHOT" licitdata \
  > "$CARPETA/licitdata.dump"
# El dump tiene que ser restaurable: un archivo corrupto que "pasa" el backup
# es un backup que no existe. pg_restore -l valida el formato del archivo.
docker compose exec -T db pg_restore -l < "$CARPETA/licitdata.dump" > /dev/null

# Manifiesto y metadatos: se leen de la misma transacción que el snapshot, así
# que describen exactamente lo que contiene el dump.
#
# El conteo exacto de todas las tablas son barridos completos de cada tabla:
# en una base grande puede tardar lo que la base necesite. Por eso el conteo
# NO tiene plazo propio: un backup sano no puede fallar porque la base es
# grande. La espera termina cuando la sesión termina.
#
# Se cierra la escritura del pipe: psql ejecuta lo que le queda, devuelve el
# control y la sesión termina sola. Después se la espera sin ponerle plazo.
# Si la base se cuelga en el medio, el backup queda esperando: el proceso del
# cron abierto es la señal, y se puede terminar a mano.
printf "select 'ALEMBIC=' || version_num from alembic_version;\nselect 'TABLAS=' || count(*) from information_schema.tables where table_schema='public';\nselect 'BASE=' || count(*) from information_schema.tables where table_schema='public' and table_type='BASE TABLE';\n%s;\ncommit;\nselect 'FIN=1';\n" \
  "$CONSULTAS_FILAS" >&3
exec 3>&-

if ! wait "$PID_SNAPSHOT"; then
  echo "ERROR: la sesión del snapshot terminó con error." >&2
  sed -n '1,20p' "$SALIDA_SNAPSHOT" >&2
  exit 1
fi

if ! grep -q '^FIN=1' "$SALIDA_SNAPSHOT"; then
  echo "ERROR: no se pudo leer el manifiesto de filas del snapshot." >&2
  echo "       El dump quedó escrito, pero este backup está incompleto: no se" >&2
  echo "       copia fuera del host ni se puede verificar." >&2
  exit 1
fi

sed -n 's/^ALEMBIC=//p' "$SALIDA_SNAPSHOT" > "$CARPETA/alembic_version.txt"
sed -n 's/^TABLAS=//p' "$SALIDA_SNAPSHOT" > "$CARPETA/tablas.txt"
# Las filas del manifiesto son las únicas líneas con "|": las marcas ALEMBIC=,
# TABLAS=, BASE= y FIN= usan "=" y quedan fuera. El patrón es estricto para
# no arrastrar ruido del aviso de la sesión de psql.
grep -E '^[^|]+\|[0-9]+$' "$SALIDA_SNAPSHOT" > "$CARPETA/filas.txt"

# El manifiesto tiene que tener una línea por cada tabla base. Si no, algo
# se leyó a medias y la prueba de restauración compararía contra un
# manifiesto incompleto.
TABLAS_BASE="$(sed -n 's/^BASE=//p' "$SALIDA_SNAPSHOT")"
FILAS_MANIFIESTO="$(wc -l < "$CARPETA/filas.txt")"
if [ -z "$TABLAS_BASE" ] || [ "$FILAS_MANIFIESTO" -ne "$TABLAS_BASE" ]; then
  echo "ERROR: el manifiesto tiene $FILAS_MANIFIESTO filas y el snapshot cuenta" >&2
  echo "       $TABLAS_BASE tablas base: el manifiesto está incompleto." >&2
  exit 1
fi

trap - EXIT
cerrar_sesion_snapshot

echo ">> Bucket $BUCKET"
docker compose run --rm --no-deps -T \
  --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD/$CARPETA/bucket:/destino" \
  -e BUCKET="$BUCKET" \
  --entrypoint sh minio-init -c \
  'mc alias set local http://minio:9000 "$S3_ACCESS_KEY" "$S3_SECRET_KEY" >/dev/null &&
   mc mirror --quiet "local/$BUCKET" /destino'

( cd "$CARPETA" && find bucket -type f | wc -l > objetos.txt )
# Cifrado en reposo: los dumps contienen datos personales y comerciales. Si
# se configura una copia externa, el cifrado es obligatorio: nunca se sube un
# dump en claro a otro host.
ARCHIVO_DUMP="licitdata.dump"
if [ "${BACKUP_CIFRADO:-false}" = "true" ]; then
  if ! command -v age >/dev/null 2>&1; then
    echo "ERROR: BACKUP_CIFRADO=true pero 'age' no está instalado." >&2
    echo "       Instalá age o desactivá el cifrado (no recomendado)." >&2
    exit 1
  fi
  if [ -z "${BACKUP_AGE_RECIPIENT:-}" ]; then
    echo "ERROR: BACKUP_CIFRADO=true requiere BACKUP_AGE_RECIPIENT (clave pública age)." >&2
    exit 1
  fi
  ( cd "$CARPETA" && age -r "$BACKUP_AGE_RECIPIENT" -o licitdata.dump.age licitdata.dump && rm licitdata.dump )
  ARCHIVO_DUMP="licitdata.dump.age"
fi
if [ -n "${BACKUP_REMOTE:-}" ] && [ "${BACKUP_CIFRADO:-false}" != "true" ]; then
  echo "ERROR: BACKUP_REMOTE está definido pero BACKUP_CIFRADO no es true." >&2
  echo "       No se sube un dump con datos personales sin cifrar." >&2
  exit 1
fi
( cd "$CARPETA" && sha256sum "$ARCHIVO_DUMP" > "$ARCHIVO_DUMP.sha256" )
chmod -R go-rwx "$CARPETA"

if [ -n "${BACKUP_REMOTE:-}" ]; then
  echo ">> Copia externa en $BACKUP_REMOTE/$SELLO"
  if ! command -v mc >/dev/null 2>&1; then
    echo "ERROR: BACKUP_REMOTE está definido pero 'mc' no está instalado en este host." >&2
    echo "       Instalá el cliente de MinIO o sacá BACKUP_REMOTE del .env." >&2
    exit 1
  fi
  mc mirror --quiet "$CARPETA" "$BACKUP_REMOTE/$SELLO"
fi

# Rotación local: conserva solo las carpetas más recientes que la retención.
find "$DESTINO" -mindepth 1 -maxdepth 1 -type d -mtime "+$RETENCION" -exec rm -rf {} +

echo "OK $CARPETA ($(du -sh "$CARPETA" | cut -f1))"
