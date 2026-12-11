#!/usr/bin/env bash
# Agenda (o desagenda) el backup diario en el HOST.
#
#   scripts/instalar_cron_backup.sh            # instala la entrada de cron
#   scripts/instalar_cron_backup.sh --simular  # muestra lo que instalaria, sin tocar nada
#   scripts/instalar_cron_backup.sh --quitar   # desinstala la entrada
#   scripts/instalar_cron_backup.sh --listar   # muestra la entrada actual
#   scripts/instalar_cron_backup.sh --rotar    # rota el log (lo usa la propia entrada de cron)
#
# Variables:
#   BACKUP_CRON        programacion del cron (por defecto "17 2 * * *" = 02:17 diario)
#   BACKUP_DIR         carpeta de backups (por defecto "backups")
#   BACKUP_LOG_MAX_MB  tamaño máximo del log antes de rotarlo (por defecto 5)
#
# El backup programado lee la misma configuracion del .env del despliegue
# (BACKUP_REMOTE, STORAGE_BUCKET, BACKUP_DIR, BACKUP_RETENCION_DIAS), asi que
# la copia externa no depende de que alguien exporte variables a mano.
#
# Esto se instala en el HOST, no dentro de un contenedor: el backup usa
# `docker compose`, que necesita el socket de Docker del host y el directorio
# del repositorio.
set -euo pipefail

RAIZ_SCRIPT="$(cd "$(dirname "$0")" && pwd)"
cd "$RAIZ_SCRIPT/.."
RAIZ="$(pwd)"
# shellcheck source=scripts/lib_entorno.sh
. "$RAIZ_SCRIPT/lib_entorno.sh"

# La configuración del despliegue (BACKUP_DIR, BACKUP_REMOTE, ...) vive en el
# .env. El cron corre sin entorno: sin leerlo, el log y la carpeta de backups
# no serían los configurados.
cargar_env_deploy "$RAIZ/.env"

DESTINO="${BACKUP_DIR:-backups}"
LOG="$RAIZ/$DESTINO/cron.log"
PROGRAMACION="${BACKUP_CRON:-17 2 * * *}"
LOG_MAX_MB="${BACKUP_LOG_MAX_MB:-5}"
MARCA_INICIO="# BEGIN licitdata-backup"
MARCA_FIN="# END licitdata-backup"

ACCION="instalar"
for arg in "$@"; do
  case "$arg" in
    --quitar) ACCION="quitar" ;;
    --listar) ACCION="listar" ;;
    --simular|--dry-run) ACCION="simular" ;;
    --rotar) ACCION="rotar" ;;
    -h|--help)
      sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *) echo "Opción desconocida: $arg" >&2; exit 2 ;;
  esac
done

rotar_log() {
  mkdir -p "$(dirname "$LOG")"
  if [ -f "$LOG" ]; then
    tamano="$(wc -c < "$LOG")"
    maximo=$(( LOG_MAX_MB * 1024 * 1024 ))
    if [ "$tamano" -gt "$maximo" ]; then
      mv -f "$LOG" "$LOG.1"
      echo "log rotado: $LOG -> $LOG.1"
    fi
  fi
}

crontab_actual() {
  crontab -l 2>/dev/null || true
}

# Quita el bloque gestionado, dejando el resto del crontab intacto.
sin_bloque() {
  awk -v inicio="$MARCA_INICIO" -v fin="$MARCA_FIN" '
    $0 == inicio { saltando = 1; next }
    $0 == fin   { saltando = 0; next }
    !saltando  { print }
  '
}

bloque() {
  cat <<EOF
$MARCA_INICIO
# Gestionado por scripts/instalar_cron_backup.sh -- no editar a mano.
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
$PROGRAMACION cd $RAIZ && $RAIZ/scripts/instalar_cron_backup.sh --rotar >> $LOG 2>&1; $RAIZ/scripts/backup.sh >> $LOG 2>&1
$MARCA_FIN
EOF
}

case "$ACCION" in
  rotar)
    rotar_log
    exit 0
    ;;
  listar)
    actual="$(crontab_actual)"
    if printf '%s\n' "$actual" | grep -Fqx "$MARCA_INICIO"; then
      printf '%s\n' "$actual" | awk -v inicio="$MARCA_INICIO" -v fin="$MARCA_FIN" '
        $0 == inicio { dentro = 1 }
        dentro       { print }
        $0 == fin   { dentro = 0 }'
    else
      echo "No hay ninguna entrada de backup instalada."
    fi
    exit 0
    ;;
  quitar)
    actual="$(crontab_actual)"
    if ! printf '%s\n' "$actual" | grep -Fqx "$MARCA_INICIO"; then
      echo "No hay ninguna entrada de backup instalada: no hay nada que quitar."
      exit 0
    fi
    printf '%s\n' "$actual" | sin_bloque | sed '/^$/N;/^\n$/D' | crontab -
    echo "Entrada de backup quitada del crontab."
    exit 0
    ;;
esac

mkdir -p "$RAIZ/$DESTINO"

echo ">> Se va a instalar esta entrada en el crontab del usuario $(id -un):"
echo
bloque
echo
echo "   Backup:      $RAIZ/scripts/backup.sh"
echo "   Programación: $PROGRAMACION"
echo "   Log:         $LOG (rota al superar ${LOG_MAX_MB} MB)"

if [ "$ACCION" = "simular" ]; then
  echo
  echo "Simulación: no se modificó el crontab."
  exit 0
fi

actual="$(crontab_actual)"
nuevo="$(printf '%s\n' "$actual" | sin_bloque; bloque)"
printf '%s\n' "$nuevo" | sed '/^$/N;/^\n$/D' | crontab -

if printf '%s\n' "$actual" | grep -Fqx "$MARCA_INICIO"; then
  echo "Entrada de backup actualizada (la anterior fue reemplazada: no se duplica)."
else
  echo "Entrada de backup instalada."
fi
echo "Verificá el crontab con: crontab -l"
