#!/usr/bin/env bash
# Lectura del .env del despliegue para los scripts de operación.
#
# El .env es la configuración del despliegue: docker compose lo lee y ahí
# viven BACKUP_DIR, BACKUP_RETENCION_DIAS, STORAGE_BUCKET y BACKUP_REMOTE.
# Los scripts de backup necesitan lo mismo, porque el cron corre sin entorno:
# sin esto el backup programado no usaría el bucket configurado ni copiaría
# nada fuera del host.
#
# El archivo NO se evalúa como shell: se leen solo las claves declaradas
# abajo, sin ejecutar nada. Un valor con & o | no debe convertirse en un
# comando. El entorno ya exportado tiene prioridad sobre el archivo, incluso
# cuando su valor está vacío: BACKUP_REMOTE= en el entorno significa "sin
# copia externa" y el .env no debe volver a activarla.
#
# Lo que gana es el entorno heredado, no una variable cualquiera del shell:
# una variable local que no se exportó no llega a los procesos hijos, así que
# tampoco puede tapar el valor del .env.
#
# Uso:
#   . scripts/lib_entorno.sh
#   cargar_env_deploy /ruta/al/.env

# Variables que el backup usa del .env. Cualquier otra se ignora a propósito:
# este archivo no maneja secretos.
CLAVES_BACKUP="BACKUP_DIR BACKUP_RETENCION_DIAS BACKUP_REMOTE STORAGE_BUCKET BACKUP_ESPERA_SNAPSHOT_SEGUNDOS"

cargar_env_deploy() {
  local archivo="${1:-}"
  local linea clave valor

  [ -n "$archivo" ] && [ -f "$archivo" ] || return 0

  while IFS= read -r linea || [ -n "$linea" ]; do
    linea="${linea%$'\r'}"
    case "$linea" in ''|'#'*) continue ;; esac
    case "$linea" in *=*) ;; *) continue ;; esac

    clave="${linea%%=*}"
    valor="${linea#*=}"
    clave="${clave//[[:space:]]/}"

    # Quitar espacios de los extremos y comillas envolventes.
    valor="${valor#"${valor%%[![:space:]]*}"}"
    valor="${valor%"${valor##*[![:space:]]}"}"
    case "$valor" in
      \"*\") valor="${valor#\"}"; valor="${valor%\"}" ;;
      \'*\') valor="${valor#\'}"; valor="${valor%\'}" ;;
    esac

    case " $CLAVES_BACKUP " in
      *" $clave "*)
        # El entorno ya exportado gana: el .env no pisa lo que se pasó.
        # "${!clave+x}" distingue "no definida" de "definida y vacía": solo
        # en el primer caso manda el .env. Y "declare -x" distingue lo que
        # está exportado de una variable local del shell, que no llega a los
        # hijos y no debe tapar el .env.
        if [ -z "${!clave+x}" ] || ! declare -p "$clave" 2>/dev/null | grep -q '^declare -x'; then
          export "$clave=$valor"
        fi
        ;;
    esac
  done < "$archivo"
}
