#!/usr/bin/env bash
# Ensayo de TLS: levanta el stack de PRODUCCIÓN con un certificado autofirmado y
# comprueba que el overlay funciona antes de que el cliente entregue su dominio.
#
# Qué resuelve: hoy nadie sabe si el overlay de producción levanta con TLS, si la
# redirección 80→443 funciona y si las cabeceras de seguridad están. Este ensayo
# contesta eso con un certificado de un minuto, en el mismo host donde se va a
# desplegar.
#
# Uso:
#   scripts/rehearsal_tls.sh              # ensayo completo y limpieza al final
#   scripts/rehearsal_tls.sh --keep       # deja el stack levantado para inspeccionar
#   scripts/rehearsal_tls.sh --cert /ruta/fullchain.pem --key /ruta/privkey.pem
#
# No toca el stack de desarrollo: usa su propio proyecto de Compose
# (licitdata-rehearsal), sus propios volúmenes y los puertos 80 y 443.
set -euo pipefail

cd "$(dirname "$0")/.."
RAIZ="$(pwd)"

PROYECTO="licitdata-rehearsal"
SCRATCH="${TMPDIR:-/tmp}/licitdata-rehearsal-$$"
MANTENER=0
CERT_CLIENTE=""
KEY_CLIENTE=""

while [ $# -gt 0 ]; do
  case "$1" in
    --keep) MANTENER=1; shift ;;
    --cert) CERT_CLIENTE="$2"; shift 2 ;;
    --key) KEY_CLIENTE="$2"; shift 2 ;;
    -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
    *) echo "Opción desconocida: $1" >&2; exit 2 ;;
  esac
done

fallos=0
ok()     { printf '  OK    %s\n' "$1"; }
fail()   { printf '  FALLA %s\n' "$1"; fallos=$((fallos + 1)); }
titulo() { printf '\n== %s\n' "$1"; }

cleanup() {
  if [ "$MANTENER" -eq 0 ]; then
    docker compose -p "$PROYECTO" --env-file "$SCRATCH/.env" \
      -f docker-compose.yml -f docker-compose.prod.yml -f docker-compose.rehearsal.yml \
      down -v >/dev/null 2>&1 || true
    rm -rf "$SCRATCH"
  else
    echo "El stack de ensayo queda levantado (proyecto $PROYECTO). Para retirarlo:"
    echo "  docker compose -p $PROYECTO --env-file $SCRATCH/.env \\"
    echo "    -f docker-compose.yml -f docker-compose.prod.yml -f docker-compose.rehearsal.yml down -v"
  fi
}
trap cleanup EXIT

mkdir -p "$SCRATCH"
chmod 700 "$SCRATCH"

# ── 1. Certificado ──────────────────────────────────────────────────────────
titulo "Certificado"
if [ -n "$CERT_CLIENTE" ] && [ -n "$KEY_CLIENTE" ]; then
  CERT="$CERT_CLIENTE"
  KEY="$KEY_CLIENTE"
  ok "se usa el certificado del cliente: $CERT"
else
  CERT="$SCRATCH/fullchain.pem"
  KEY="$SCRATCH/privkey.pem"
  openssl req -x509 -newkey rsa:2048 -sha256 -days 30 -nodes \
    -keyout "$KEY" -out "$CERT" \
    -subj "/CN=localhost/O=LicitData rehearsal" \
    -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" >/dev/null 2>&1
  ok "certificado autofirmado de ensayo en $CERT"
fi
[ -f "$CERT" ] || { fail "no existe el certificado $CERT"; exit 1; }
[ -f "$KEY" ] || { fail "no existe la clave $KEY"; exit 1; }

# ── 2. Configuración de producción ──────────────────────────────────────────
titulo "Configuración de producción"
ENV_ENSYAYO="$SCRATCH/.env"
python3 - "$ENV_ENSYAYO" "$CERT" "$KEY" <<'PY'
import re
import secrets
import sys
from pathlib import Path

destino, cert, key = sys.argv[1], sys.argv[2], sys.argv[3]
valores = {
    "POSTGRES_PASSWORD": secrets.token_hex(24),
    "DB_APP_PASSWORD": secrets.token_hex(24),
    "DB_EXPORTER_PASSWORD": secrets.token_hex(24),
    "JWT_SECRET": secrets.token_hex(32),
    "SECRETS_KEY": secrets.token_hex(32),
    "S3_ACCESS_KEY": secrets.token_hex(8),
    "S3_SECRET_KEY": secrets.token_hex(20),
    "S3_APP_ACCESS_KEY": secrets.token_hex(8),
    "S3_APP_SECRET_KEY": secrets.token_hex(20),
    "GF_SECURITY_ADMIN_PASSWORD": secrets.token_urlsafe(24),
    "APP_PUBLIC_URL": "https://licitdata.example.com",
    "CORS_ALLOWED_ORIGINS": "https://licitdata.example.com",
    "TLS_CERT_PATH": cert,
    "TLS_KEY_PATH": key,
}
salida = []
for linea in Path("env.production.example").read_text(encoding="utf-8").splitlines():
    coincidencia = re.match(r"^([A-Z0-9_]+)=(.*)$", linea)
    if coincidencia and coincidencia.group(1) in valores:
        salida.append(f"{coincidencia.group(1)}={valores[coincidencia.group(1)]}")
    else:
        salida.append(linea)
Path(destino).write_text("\n".join(salida) + "\n", encoding="utf-8")
Path(destino).chmod(0o600)
PY
ok "se generó un .env de producción con secretos aleatorios en $ENV_ENSYAYO"

if python3 scripts/check_env_produccion.py "$ENV_ENSYAYO" > "$SCRATCH/env-check.log" 2>&1; then
  ok "el .env cumple los requisitos de producción"
else
  fail "el .env no cumple los requisitos: $(grep -A3 'ERRORES' "$SCRATCH/env-check.log" | tail -3 | tr '\n' ' ')"
fi

# ── 3. Stack de producción ─────────────────────────────────────────────────
titulo "Levantamiento del stack de producción"
COMPOSE=(docker compose -p "$PROYECTO" --env-file "$ENV_ENSYAYO"
         -f docker-compose.yml -f docker-compose.prod.yml -f docker-compose.rehearsal.yml)
"${COMPOSE[@]}" up -d --build migrate > "$SCRATCH/compose.log" 2>&1
"${COMPOSE[@]}" up -d api web worker analisis-worker >> "$SCRATCH/compose.log" 2>&1

espera=0
until curl -sk --max-time 5 https://127.0.0.1/health/ready >/dev/null 2>&1; do
  espera=$((espera + 1))
  if [ "$espera" -ge 60 ]; then
    fail "el stack no respondió en 60 s"
    tail -20 "$SCRATCH/compose.log" || true
    exit 1
  fi
  sleep 2
done
ok "el stack de producción responde"

# ── 4. TLS ──────────────────────────────────────────────────────────────────
titulo "TLS"
codigo="$(curl -sk -o /dev/null -w '%{http_code}' --max-time 10 https://127.0.0.1/)"
[ "$codigo" = "200" ] && ok "HTTPS responde 200" || fail "HTTPS respondió $codigo"

codigo="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 http://127.0.0.1/)"
[ "$codigo" = "301" ] && ok "HTTP redirige a HTTPS (301)" || fail "HTTP respondió $codigo (se esperaba 301)"

destino="$(curl -s -o /dev/null -w '%{redirect_url}' --max-time 10 http://127.0.0.1/licitaciones)"
case "$destino" in
  https://*) ok "la redirección apunta a https ($destino)" ;;
  *) fail "la redirección apunta a '$destino'" ;;
esac

cabeceras="$(curl -skI --max-time 10 https://127.0.0.1/ 2>/dev/null)"
for cabecera in "Strict-Transport-Security" "X-Content-Type-Options" "X-Frame-Options" "Content-Security-Policy" "Referrer-Policy"; do
  if printf '%s' "$cabeceras" | grep -qi "^$cabecera:"; then
    ok "cabecera $cabecera presente"
  else
    fail "falta la cabecera $cabecera"
  fi
done

for protocolo in tls1_2 tls1_3; do
  if openssl s_client -connect 127.0.0.1:443 -"$protocolo" </dev/null 2>/dev/null | grep -q "BEGIN CERTIFICATE"; then
    ok "protocolo $protocolo aceptado"
  else
    fail "el protocolo $protocolo no se negocia"
  fi
done
if openssl s_client -connect 127.0.0.1:443 -tls1_1 </dev/null 2>/dev/null | grep -q "BEGIN CERTIFICATE"; then
  fail "TLS 1.1 se negoció y el nginx lo debería rechazar"
else
  ok "TLS 1.1 rechazado (sin handshake)"
fi

# ── 5. Superficie de la API ────────────────────────────────────────────────
# La comprobación va DENTRO del contenedor de la API: en producción el puerto
# de la API no está publicado, y en la web cualquier ruta desconocida devuelve
# el index.html de la aplicación (200), no la documentación de la API.
titulo "Superficie de la API en producción"
codigo_api() {
  "${COMPOSE[@]}" exec -T api python - "$1" <<'PY' 2>/dev/null | tr -d '[:space:]'
import sys
import urllib.error
import urllib.request

ruta = sys.argv[1]
try:
    with urllib.request.urlopen(f"http://127.0.0.1:8000{ruta}", timeout=10) as respuesta:
        print(respuesta.status)
except urllib.error.HTTPError as error:
    print(error.code)
except Exception:
    print("000")
PY
}

codigo="$(codigo_api /api/v1/licitaciones)"
[ "$codigo" = "401" ] && ok "la API exige sesión (401)" || fail "la API respondió $codigo (se esperaba 401)"
codigo="$(codigo_api /docs)"
[ "$codigo" = "404" ] && ok "/docs está deshabilitado (404)" || fail "/docs respondió $codigo (se esperaba 404)"
codigo="$(codigo_api /openapi.json)"
[ "$codigo" = "404" ] && ok "/openapi.json está deshabilitado (404)" || fail "/openapi.json respondió $codigo"
codigo="$(codigo_api /health/ready)"
[ "$codigo" = "200" ] && ok "el health check responde 200" || fail "el health check respondió $codigo"

printf '\n== Resultado: %s\n' "$([ "$fallos" -eq 0 ] && echo 'todo OK' || echo "$fallos comprobaciones fallidas")"
exit $((fallos > 0 ? 1 : 0))
