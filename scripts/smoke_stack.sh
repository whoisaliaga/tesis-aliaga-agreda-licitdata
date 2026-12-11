#!/usr/bin/env bash
# Verificación de humo del stack endurecido (T0 + T2).
#
# Comprueba, contra el stack levantado, los invariantes que el hardening
# tendría que garantizar:
#
#   1. los puertos de datos y observabilidad solo escuchan en loopback;
#   2. la API responde y está detrás de nginx sin fugas de cabeceras;
#   3. el límite de subida coincide con el del backend (no hay 413 de nginx);
#   4. el rate limit por IP real no se puede esquivar con X-Forwarded-For;
#   5. Prometheus no expone el lifecycle y scrapea los servicios;
#   6. Alloy no monta el socket de Docker y Loki recibe los logs;
#   7. la aplicación entra a Postgres con un rol sin superusuario;
#   8. los tokens de recuperación no llegan a los logs.
#
# Uso:  scripts/smoke_stack.sh [API_URL] [WEB_URL]
# Por omisión usa http://127.0.0.1:5099 y http://127.0.0.1:8183.
#
# No modifica datos: solo lee, hace login con una credencial de humo
# descartable y sube un archivo temporal de 2 MB al endpoint de documentos.
#
# OJO: la comprobación del rate limit deja la IP del host limitada durante
# cinco minutos (es el comportamiento que se quiere verificar), así que
# corre al final y no se puede repetir enseguida.
set -uo pipefail

API="${1:-http://127.0.0.1:5099}"
WEB="${2:-http://127.0.0.1:8183}"
SMOKE_EMAIL="smoke-$(date +%s)@invalid.test"
SMOKE_PASSWORD="SmokeClave2026!"
ARCHIVO="$(mktemp /tmp/smoke-upload-XXXXXX.bin)"
trap 'rm -f "$ARCHIVO"' EXIT

fallos=0
ok()     { printf '  OK   %s\n' "$1"; }
aviso()  { printf '  AVISO %s\n' "$1"; }
fail()   { printf '  FALLA %s\n' "$1"; fallos=$((fallos + 1)); }
titulo() { printf '\n== %s\n' "$1"; }
id_de() { docker compose ps -q "$1" 2>/dev/null | head -1; }

# ── 1. Puertos publicados ────────────────────────────────────────────────
titulo "Puertos publicados"
puertos_esperados="5435:127.0.0.1 9200:127.0.0.1 9201:127.0.0.1 5099:127.0.0.1 9090:127.0.0.1 3000:127.0.0.1 8183:0.0.0.0"
publicados="$(docker ps --format '{{.Ports}}' 2>/dev/null | tr ',' '\n')"
for par in $puertos_esperados; do
  puerto="${par%%:*}"; esperado="${par##*:}"
  direcciones="$(printf '%s\n' "$publicados" | grep -E ":${puerto}->" | sed -E "s/:${puerto}->.*//" | tr -d '[]' | sort -u | tr '\n' ' ')"
  if [ -z "$direcciones" ]; then
    fail "puerto $puerto no está publicado"
  elif [ "$esperado" = "127.0.0.1" ] && [ -n "$(printf '%s\n' "$direcciones" | tr ' ' '\n' | sed '/^$/d' | grep -v '^127\.0\.0\.1$' | tr '\n' ' ')" ]; then
    fail "puerto $puerto escucha fuera de loopback: $direcciones"
  else
    ok "puerto $puerto en $direcciones"
  fi
done

# ── 2. Salud de la API y de la web ──────────────────────────────────────
titulo "Salud"
for ruta in /health /health/ready; do
  codigo="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$API$ruta")"
  [ "$codigo" = "200" ] && ok "$ruta responde 200" || fail "$ruta respondió $codigo"
done
codigo_web="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$WEB/")"
[ "$codigo_web" = "200" ] && ok "la web responde 200" || fail "la web respondió $codigo_web"

# ── 3. Credenciales ──────────────────────────────────────────────────────
titulo "Autenticación"
login_ok="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 -X POST "$API/api/v1/auth/login" \
  -H 'Content-Type: application/json' \
  -d '{"email":"qa-admin@licitdata.test","password":"QaClave2026!"}')"
[ "$login_ok" = "200" ] && ok "login con credenciales válidas" || fail "login válido respondió $login_ok"
login_malo="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 -X POST "$API/api/v1/auth/login" \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$SMOKE_EMAIL\",\"password\":\"incorrecta\"}")"
[ "$login_malo" = "401" ] && ok "login inválido responde 401" || fail "login inválido respondió $login_malo"

# ── 4. Subida por encima de 1 MB ────────────────────────────────────────
titulo "Subida de documentos"
head -c 2097152 /dev/urandom > "$ARCHIVO"
token="$(curl -s --max-time 10 -X POST "$API/api/v1/auth/login" -H 'Content-Type: application/json' \
  -d '{"email":"qa-admin@licitdata.test","password":"QaClave2026!"}' \
  | python3 -c 'import json,sys;print(json.load(sys.stdin).get("accessToken",""))' 2>/dev/null)"
if [ -n "$token" ]; then
  codigo_upload="$(curl -s -o /dev/null -w '%{http_code}' --max-time 60 -X POST "$WEB/api/v1/documentos" \
    -H "Authorization: Bearer $token" -F "archivo=@$ARCHIVO;filename=humo.bin" -F "licitacionId=00000000-0000-0000-0000-000000000000")"
  case "$codigo_upload" in
    413) fail "la API devolvió 413: el límite de nginx quedó en 1 MB" ;;
    401|403|404|422) ok "la subida de 2 MB no la corta nginx (respondió $codigo_upload)" ;;
    *) fail "la subida de 2 MB respondió $codigo_upload" ;;
  esac
else
  fail "no se pudo obtener el token para probar la subida"
fi

# ── 5. Búsqueda y análisis ───────────────────────────────────────────────
# Cubre los dos flujos que faltaban del checklist de release: una búsqueda
# real contra el índice y la lectura de un análisis ya procesado. No dispara
# IA: el smoke no debe gastar tokens ni depender del proveedor.
titulo "Búsqueda y análisis"
# El proceso sembrado por `backend/scripts/qa_seed.py`: un solo lugar lo nombra.
CODIGO_QA="QA-OPEN-001"
TERMINO_QA="QA-OPEN"
if [ -n "$token" ]; then
  busqueda="$(curl -s --max-time 15 -H "Authorization: Bearer $token" \
    "$API/api/v1/licitaciones?search=$TERMINO_QA&pageSize=5")"
  total_busqueda="$(printf '%s' "$busqueda" | python3 -c 'import json,sys;d=json.load(sys.stdin);print(d.get("totalRecords",0))' 2>/dev/null || echo 0)"
  if printf '%s' "$busqueda" | grep -q "$CODIGO_QA" && [ "${total_busqueda:-0}" -ge 1 ]; then
    ok "la búsqueda devuelve el proceso sembrado ($total_busqueda registros)"
  else
    fail "la búsqueda no devolvió $CODIGO_QA (total=$total_busqueda)"
  fi
  analisis="$(curl -s --max-time 15 -H "Authorization: Bearer $token" \
    "$API/api/v1/analisis/presente/$CODIGO_QA")"
  estado_analisis="$(printf '%s' "$analisis" | python3 -c 'import json,sys;d=json.load(sys.stdin);print(d.get("estado",""))' 2>/dev/null || echo "")"
  if [ "$estado_analisis" = "listo" ]; then
    ok "el análisis sembrado de $CODIGO_QA está listo"
  else
    fail "el análisis de $CODIGO_QA respondió estado '${estado_analisis:-sin respuesta}'"
  fi
else
  fail "no se pudo obtener el token para probar búsqueda y análisis"
fi

# ── 6. Prometheus ────────────────────────────────────────────────────────
titulo "Prometheus"
codigo_quit="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 -X POST "http://127.0.0.1:9090/-/quit")"
[ "$codigo_quit" = "403" ] && ok "el lifecycle de Prometheus está cerrado (403)" || fail "/-/quit respondió $codigo_quit"
targets="$(curl -s --max-time 10 "http://127.0.0.1:9090/api/v1/targets?state=active" 2>/dev/null)"
activos="$(printf '%s' "$targets" | python3 -c 'import json,sys;d=json.load(sys.stdin);print(sum(1 for t in d["data"]["activeTargets"] if t["health"]=="up"))' 2>/dev/null || echo 0)"
total="$(printf '%s' "$targets" | python3 -c 'import json,sys;d=json.load(sys.stdin);print(len(d["data"]["activeTargets"]))' 2>/dev/null || echo 0)"
[ "${activos:-0}" -gt 0 ] && ok "targets activos: $activos/$total" || fail "Prometheus no tiene targets arriba"

# ── 7. Alloy, socket de Docker y Loki ───────────────────────────────────
titulo "Observabilidad"
id_alloy="$(id_de alloy)"
if [ -z "$id_alloy" ]; then
  fail "el contenedor de Alloy no está corriendo: la comprobación no se pudo hacer"
elif docker inspect "$id_alloy" --format '{{range .Mounts}}{{.Source}} {{end}}' 2>/dev/null | grep -q "docker.sock"; then
  fail "Alloy vuelve a montar el socket de Docker"
else
  ok "Alloy no monta el socket de Docker"
fi
id_proxy="$(id_de socket-proxy)"
if [ -z "$id_proxy" ]; then
  fail "el socket-proxy no está corriendo: la comprobación no se pudo hacer"
else
  # La regla vive en su propio script para poder probarla sin Docker: exige la
  # API de contenedores, rechaza toda API de escritura o sensible e informa
  # las de lectura que quedan abiertas (redes, para el descubrimiento).
  if veredicto="$(docker inspect "$id_proxy" --format '{{range .Config.Env}}{{println .}}{{end}}' 2>/dev/null \
      | sh "$(dirname "$0")/check_socket_proxy.sh")"; then
    ok "el proxy del socket: ${veredicto#OK }"
  else
    fail "el proxy del socket no cumple la allowlist: $(printf '%s' "$veredicto" | tr '\n' ';')"
  fi
fi
streams="$(docker compose exec -T api python -c "
import json,urllib.request
q='http://loki:3100/loki/api/v1/query_range?query=%7Bservicio%3D~%22.%2B%22%7D&limit=1&direction=backward'
d=json.load(urllib.request.urlopen(q,timeout=10))
print(len(d.get('data',{}).get('result',[])))" 2>/dev/null | tr -d '[:space:]')"
[ "${streams:-0}" -gt 0 ] && ok "Loki tiene streams activos" || fail "Loki no recibió logs"

# ── 8. El rol de la aplicación no es superusuario ────────────────────────
titulo "Rol de base de datos"
rol="$(docker compose exec -T db psql -U postgres -d licitdata -t -A -c "select rolname from pg_roles where rolname='licitdata_app';" 2>/dev/null | tr -d '[:space:]')"
if [ "$rol" = "licitdata_app" ]; then
  ok "existe el rol licitdata_app"
  superusuario="$(docker compose exec -T db psql -U postgres -d licitdata -t -A -c "select rolsuper from pg_roles where rolname='licitdata_app';" 2>/dev/null | tr -d '[:space:]')"
  [ "$superusuario" = "f" ] && ok "licitdata_app no es superusuario" || fail "licitdata_app es superusuario"
  escritura="$(docker compose exec -T db psql -U postgres -d licitdata -t -A -c "select rolcreatedb, rolcreaterole from pg_roles where rolname='licitdata_app';" 2>/dev/null | tr -d '[:space:]')"
  [ "$escritura" = "f|f" ] && ok "licitdata_app no crea bases ni roles" || fail "licitdata_app tiene privilegios de administración ($escritura)"
else
  fail "no existe el rol licitdata_app (el .env local necesita DB_APP_USER/DB_APP_PASSWORD)"
fi

# ── 9. Los tokens de recuperación no van a los logs ─────────────────────
titulo "Recuperación de contraseña"
con_tokens="$(docker compose logs --since 30m api 2>/dev/null | grep -c "reset-password?token=" || true)"
[ "${con_tokens:-0}" = "0" ] && ok "ningún token de recuperación en los logs" || fail "$con_tokens tokens de recuperación en los logs"

# ── 10. El rate limit se aplica a la IP real ─────────────────────────────
# Va último a propósito: deja la IP del host limitada durante cinco minutos.
# Los intentos van por nginx (el puerto de la web), no contra la API directa:
# el invariante es que nginx sobrescribe X-Forwarded-For, así que probarlo
# contra la API lo esquivaría. Cada intento usa un correo distinto para que
# el límite por IP+correo (5 intentos) no sea el que se dispare: con un
# correo nuevo por intento, el único contador que puede crecer es el de la
# IP (20 intentos). Si el límite fuera por la IP declarada, ninguna
# respuesta sería 429.
titulo "Rate limit por IP real"
# El límite por IP es de 20 intentos cada 5 minutos. Una ejecución previa deja
# la IP del host ya bloqueada: entonces la comprobación no puede arrancar desde
# cero y se avisa en vez de reprobar algo que no está roto.
previa="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 -X POST "$WEB/api/v1/auth/login" \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"previa-$SMOKE_EMAIL\",\"password\":\"incorrecta\"}")"
if [ "$previa" = "429" ]; then
  aviso "la IP del host ya estaba limitada por una ejecución previa (ventana de 5 minutos): se omite la prueba hasta que expire"
else
  spoof_429=0
  primeros_401=0
  intentos=0
  for intento in $(seq 1 24); do
    ip="10.99.0.$((intento % 250))"
    correo="spoof-$intento-$SMOKE_EMAIL"
    codigo="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 -X POST "$WEB/api/v1/auth/login" \
      -H 'Content-Type: application/json' -H "X-Forwarded-For: $ip" \
      -d "{\"email\":\"$correo\",\"password\":\"incorrecta\"}")"
    intentos=$((intentos + 1))
    [ "$codigo" = "429" ] && spoof_429=$((spoof_429 + 1))
    [ "$codigo" = "401" ] && primeros_401=$((primeros_401 + 1))
  done
  if [ "$spoof_429" -gt 0 ] && [ "$primeros_401" -gt 0 ]; then
    ok "el límite se aplicó a la IP real ($spoof_429 de $intentos respuestas 429 con IP inventada, $primeros_401 respuestas 401 previas)"
  else
    fail "el rate limit no se aplicó a la IP real ($intentos intentos, $spoof_429 respuestas 429, $primeros_401 respuestas 401)"
  fi
fi

printf '\n== Resultado: %s\n' "$([ "$fallos" -eq 0 ] && echo 'todo OK' || echo "$fallos comprobaciones fallidas")"
exit $((fallos > 0 ? 1 : 0))
