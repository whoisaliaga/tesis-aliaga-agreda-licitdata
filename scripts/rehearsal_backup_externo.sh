#!/usr/bin/env bash
# Ensayo del destino externo de backups (O-02).
#
# Qué resuelve: el backup admite `BACKUP_REMOTE=alias/bucket` y sube la copia
# con `mc`. Hoy nadie lo probó contra un destino de verdad: si el alias está mal
# o el destino no acepta la copia, el backup "sale bien" y no hay copia externa.
#
# Este ensayo levanta un segundo MinIO que hace de destino remoto, configura el
# alias, corre el backup con `BACKUP_REMOTE`, comprueba que la copia llegó y
# verifica que el dump remoto se puede restaurar. Al terminar borra el destino
# de ensayo.
#
# Uso:
#   scripts/rehearsal_backup_externo.sh
#   scripts/rehearsal_backup_externo.sh --keep
#
# No toca el stack de desarrollo ni los backups reales: el destino de ensayo
# vive en un contenedor aparte y los backups de ensayo en un directorio temporal.
set -euo pipefail

cd "$(dirname "$0")/.."
RAIZ="$(pwd)"

CONTENEDOR="licitdata-backup-remoto"
IMAGEN_MINIO="${IMAGEN_MINIO:-ghcr.io/coollabsio/minio:RELEASE.2025-10-15T17-29-55Z}"
PUERTO_REMOTO="${PUERTO_REMOTO:-9021}"
USUARIO_REMOTO="rehearsal"
CLAVE_REMOTO="RehearsalClave2026!"
SCRATCH="${TMPDIR:-/tmp}/backup-rehearsal-$$"
MANTENER=0

while [ $# -gt 0 ]; do
  case "$1" in
    --keep) MANTENER=1; shift ;;
    -h|--help) sed -n '2,18p' "$0"; exit 0 ;;
    *) echo "Opción desconocida: $1" >&2; exit 2 ;;
  esac
done

fallos=0
ok()     { printf '  OK    %s\n' "$1"; }
fail()   { printf '  FALLA %s\n' "$1"; fallos=$((fallos + 1)); }
titulo() { printf '\n== %s\n' "$1"; }

cleanup() {
  if [ "$MANTENER" -eq 0 ]; then
    docker rm -f -v "$CONTENEDOR" >/dev/null 2>&1 || true
    chmod -R u+w "$SCRATCH" 2>/dev/null || true
    rm -rf "$SCRATCH" 2>/dev/null || true
  else
    echo "El destino de ensayo queda arriba ($CONTENEDOR). Para retirarlo:"
    echo "  docker rm -f -v $CONTENEDOR"
  fi
}
trap cleanup EXIT

mkdir -p "$SCRATCH"
export MC_CONFIG_DIR="$SCRATCH/mc-config"
mkdir -p "$MC_CONFIG_DIR"

# ── 1. Destino remoto de ensayo ─────────────────────────────────────────────
titulo "Destino remoto de ensayo"
docker rm -f -v "$CONTENEDOR" >/dev/null 2>&1 || true
docker run -d --name "$CONTENEDOR" \
  -p "127.0.0.1:${PUERTO_REMOTO}:9000" \
  -e "MINIO_ROOT_USER=${USUARIO_REMOTO}" \
  -e "MINIO_ROOT_PASSWORD=${CLAVE_REMOTO}" \
  "$IMAGEN_MINIO" server /data >/dev/null

espera=0
until docker run --rm --network host --entrypoint mc "$IMAGEN_MINIO" \
      alias set rehearsal "http://127.0.0.1:${PUERTO_REMOTO}" \
      "$USUARIO_REMOTO" "$CLAVE_REMOTO" >/dev/null 2>&1; do
  espera=$((espera + 1))
  if [ "$espera" -ge 30 ]; then
    fail "el MinIO de ensayo no respondió"
    exit 1
  fi
  sleep 2
done
ok "el MinIO de ensayo responde en 127.0.0.1:${PUERTO_REMOTO}"

# ── 2. mc disponible ────────────────────────────────────────────────────────
titulo "Cliente de MinIO"
if command -v mc >/dev/null 2>&1; then
  MC="mc"
  ok "mc está instalado en el host ($(mc --version 2>/dev/null | head -1))"
else
  # El ensayo usa el mismo cliente que trae la imagen de MinIO: se ejecuta en
  # un contenedor con la red del host y con el directorio de trabajo montado en
  # la misma ruta, para que las rutas de los argumentos no cambien.
  cat > "$SCRATCH/mc" <<SHIM
#!/usr/bin/env bash
exec docker run --rm --network host \
  -e MC_CONFIG_DIR=/root/.mc \
  -v "$MC_CONFIG_DIR:/root/.mc" \
  -v "$RAIZ:$RAIZ" -v "$SCRATCH:$SCRATCH" -w "$PWD" \
  --entrypoint mc "$IMAGEN_MINIO" "\$@"
SHIM
  chmod +x "$SCRATCH/mc"
  MC="$SCRATCH/mc"
  ok "mc no está en el host: el ensayo lo ejecuta con la imagen de MinIO"
fi

"$MC" alias set rehearsal "http://127.0.0.1:${PUERTO_REMOTO}" \
  "$USUARIO_REMOTO" "$CLAVE_REMOTO" >/dev/null 2>&1 || true
"$MC" mb --ignore-existing "rehearsal/backups" >/dev/null 2>&1
ok "bucket remoto rehearsals/backups creado"

# ── 3. Backup con copia externa ─────────────────────────────────────────────
titulo "Backup con copia externa"
PATH="$SCRATCH:$PATH" BACKUP_DIR="$SCRATCH/backups" BACKUP_REMOTE="rehearsal/backups" \
  bash scripts/backup.sh > "$SCRATCH/backup.log" 2>&1 || {
  fail "el backup falló: $(tail -5 "$SCRATCH/backup.log" | tr '\n' ' ')"
  exit 1
}
ok "el backup terminó con copia externa"

CARPETA="$(ls -d "$SCRATCH"/backups/*/ 2>/dev/null | sort -r | head -1)"
[ -n "$CARPETA" ] || { fail "el backup no dejó carpeta"; exit 1; }
SELLO="$(basename "$CARPETA")"

# ── 4. La copia llegó al destino ────────────────────────────────────────────
titulo "Copia externa"
REMOTO="$("$MC" ls --recursive "rehearsal/backups/${SELLO}" 2>/dev/null | wc -l)"
LOCAL="$(find "$CARPETA" -type f | wc -l)"
if [ "$REMOTO" -ge 1 ]; then
  ok "la copia externa tiene $REMOTO objetos (el backup local tiene $LOCAL archivos)"
else
  fail "la copia externa está vacía"
fi

for archivo in licitdata.dump licitdata.dump.sha256 filas.txt; do
  if "$MC" stat "rehearsal/backups/${SELLO}/${archivo}" >/dev/null 2>&1; then
    ok "el remoto tiene $archivo"
  else
    fail "el remoto no tiene $archivo"
  fi
done

# ── 5. El dump remoto se puede restaurar ───────────────────────────────────
titulo "Restauración desde la copia externa"
DUMP_REMOTO="$SCRATCH/licitdata.dump"
"$MC" cp "rehearsal/backups/${SELLO}/licitdata.dump" "$DUMP_REMOTO" >/dev/null 2>&1
if docker compose exec -T db pg_restore -l < "$DUMP_REMOTO" >/dev/null 2>&1; then
  ok "el dump descargado del remoto es un dump válido de PostgreSQL"
else
  fail "el dump descargado del remoto no es un dump válido"
fi

ESPERADO="$(cut -d' ' -f1 < "$CARPETA/licitdata.dump.sha256")"
OBTENIDO="$(sha256sum "$DUMP_REMOTO" | cut -d' ' -f1)"
if [ "$ESPERADO" = "$OBTENIDO" ]; then
  ok "el checksum del dump remoto coincide con el del backup"
else
  fail "el checksum del dump remoto no coincide ($OBTENIDO != $ESPERADO)"
fi

printf '\n== Resultado: %s\n' "$([ "$fallos" -eq 0 ] && echo 'todo OK' || echo "$fallos comprobaciones fallidas")"
printf '== Cuando el cliente entregue su bucket, el comando es:\n'
printf '   BACKUP_REMOTE=<alias>/<bucket> scripts/backup.sh\n'
exit $((fallos > 0 ? 1 : 0))
