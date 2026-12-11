#!/bin/sh
# Cuenta de servicio de MinIO acotada al bucket de la aplicación (T2.4).
#
# El compose usaba las mismas credenciales para la cuenta ROOT de MinIO y
# para la aplicación: `MINIO_ROOT_USER=${S3_ACCESS_KEY}` y
# `MINIO_ROOT_PASSWORD=${S3_SECRET_KEY}`. Quién se livia de la aplicación
# tenía, en el mismo hecho, la cuenta administradora del servidor de
# objetos: podía tocar cualquier bucket, borrar las políticas de ILM y
# fabricar credenciales nuevas.
#
# Este script deja las dos cosas separadas:
#
#   * la cuenta ROOT (S3_ACCESS_KEY / S3_SECRET_KEY) queda solo para
#     administrar MinIO: crear el bucket, versionado, ILM y backups;
#   * la aplicación entra con una cuenta de servicio (S3_APP_ACCESS_KEY /
#     S3_APP_SECRET_KEY) que solo puede leer y escribir en el bucket de la
#     aplicación (y en el prefijo que se le indique).
#
# Lo invoca el servicio `minio-init` del compose, con las credenciales root
# y después de que MinIO esté sano:
#
#   S3_ACCESS_KEY=... S3_SECRET_KEY=... \
#   S3_APP_ACCESS_KEY=... S3_APP_SECRET_KEY=... \
#   STORAGE_BUCKET=documentos-licitdata \
#   sh scripts/minio_service_account.sh
#
# Variables de entorno (todas obligatorias salvo las que tienen default):
#   MINIO_ROOT_USER, MINIO_ROOT_PASSWORD  credenciales root (administración)
#   S3_APP_ACCESS_KEY, S3_APP_SECRET_KEY  credenciales de la aplicación
#   STORAGE_BUCKET                        bucket de la aplicación
#   STORAGE_PREFIX                        prefijo acotado (default: ninguno)
#   MINIO_APP_USER                        usuario IAM padre (default: licitdata-app)
#   MINIO_APP_POLICY                      nombre de la política (default: licitdata-app-bucket)
#   MC_ALIAS, MC_URL                      alias y URL de mc (default: local, http://minio:9000)
set -eu

ALIAS="${MC_ALIAS:-local}"
MC_URL="${MC_URL:-http://minio:9000}"
APP_USER="${MINIO_APP_USER:-licitdata-app}"
POLICY="${MINIO_APP_POLICY:-licitdata-app-bucket}"
BUCKET="${STORAGE_BUCKET:-documentos-licitdata}"
PREFIX="${STORAGE_PREFIX:-}"

: "${MINIO_ROOT_USER:?MINIO_ROOT_USER es obligatorio (cuenta root de MinIO)}"
: "${MINIO_ROOT_PASSWORD:?MINIO_ROOT_PASSWORD es obligatorio (cuenta root de MinIO)}"
: "${S3_APP_ACCESS_KEY:?S3_APP_ACCESS_KEY es obligatorio (cuenta de servicio de la app)}"
: "${S3_APP_SECRET_KEY:?S3_APP_SECRET_KEY es obligatorio (cuenta de servicio de la app)}"

DIRECTORIO="$(mktemp -d)"
ARCHIVO_POLITICA="$DIRECTORIO/policy.json"
trap 'rm -rf "$DIRECTORIO"' EXIT INT TERM

echo ">> MinIO: se prepara la cuenta de servicio acotada al bucket $BUCKET"

mc alias set "$ALIAS" "$MC_URL" "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null

# La política concede lo justo sobre el bucket de la aplicación:
#   * a nivel de bucket: ver la ubicación y listar (con el prefijo);
#   * a nivel de objeto: leer, escribir y borrar (con el prefijo).
# El listado de objetos del bucket completo y la administración (ILM,
# versioning, otros buckets) quedan fuera del alcance de la aplicación.
cat > "$ARCHIVO_POLITICA" <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetBucketLocation",
        "s3:ListBucket",
        "s3:ListBucketMultipartUploads"
      ],
      "Resource": ["arn:aws:s3:::${BUCKET}"]
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:GetObjectVersion",
        "s3:PutObject",
        "s3:DeleteObject",
        "s3:DeleteObjectVersion",
        "s3:AbortMultipartUpload",
        "s3:ListMultipartUploadParts"
      ],
      "Resource": ["arn:aws:s3:::${BUCKET}/${PREFIX}*"]
    }
  ]
}
EOF

# Usuario IAM padre de la cuenta de servicio.
#
# La contraseña del usuario padre se genera ALEATORIA y EFÍMERA: no se
# deriva de la contraseña root (derivarla haría que quien tenga la root
# derivara también la credencial del padre, que tiene la política de la
# aplicación) y no se escribe en ningún fichero ni se imprime. El usuario
# padre es un usuario IAM sin login real: nadie se autentica con él; su
# cuenta de servicio es la que usa la aplicación.
generar_contrasena_efimera() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 24
  elif command -v od >/dev/null 2>&1; then
    od -An -tx1 -N24 /dev/urandom | tr -d ' \n'
  elif command -v base64 >/dev/null 2>&1; then
    head -c 32 /dev/urandom | base64 | tr -d '\n'
  else
    echo "ERROR: no hay ninguna fuente de aleatoriedad disponible (openssl, od o base64)." >&2
    return 1
  fi
}

CONTRASENA_PADRE="$(generar_contrasena_efimera)"

# Crear el usuario padre. Si `user add` falla puede ser porque el usuario ya
# existe (una corrida anterior): eso NO es un fallo y se sigue. Cualquier
# otro motivo (IAM caído, política padre inválida) es un fallo de verdad: si
# se silencia, el despliegue parece correcto y la aplicación se queda sin
# usuario al que colgar la cuenta de servicio.
if mc admin user add "$ALIAS" "$APP_USER" "$CONTRASENA_PADRE" >/dev/null 2>&1; then
  :
else
  if mc admin user info "$ALIAS" "$APP_USER" >/dev/null 2>&1; then
    echo "   el usuario IAM $APP_USER ya existía: se conserva"
  else
    echo "ERROR: no se pudo crear el usuario IAM $APP_USER (mc admin user add)." >&2
    echo "       Comprueba que la API de IAM de MinIO está disponible y que" >&2
    echo "       $APP_USER no está retenido por otra política." >&2
    exit 1
  fi
fi

# La contraseña del padre no se guarda en ningún sitio: solo hacía falta para
# esta creación.
unset CONTRASENA_PADRE

# `policy create` escribe la política aunque ya exista (la sobrescribe), así
# que tras este paso su contenido es siempre el acotado de arriba. Si falla,
# se aborta: aceptar una política existente sin escribirla dejaría adjuntar a
# la aplicación una política con permisos que nadie revisó.
if ! mc admin policy create "$ALIAS" "$POLICY" "$ARCHIVO_POLITICA" >/dev/null 2>&1; then
  echo "ERROR: no se pudo escribir la política $POLICY (mc admin policy create); no se adjunta una política existente sin revisar" >&2
  exit 1
fi

# Adjuntar la política al usuario padre: sin esto, la cuenta de servicio
# queda sin permisos sobre el bucket. Se reintenta una vez (puede ser un
# fallo transitorio) y, si vuelve a fallar, se aborta.
if ! mc admin policy attach "$ALIAS" "$POLICY" --user "$APP_USER" >/dev/null 2>&1; then
  echo "   no se pudo adjuntar la política $POLICY: se reintenta" >&2
  if ! mc admin policy attach "$ALIAS" "$POLICY" --user "$APP_USER" >/dev/null 2>&1; then
    echo "ERROR: no se pudo adjuntar la política $POLICY al usuario $APP_USER" >&2
    echo "       (mc admin policy attach): la cuenta de servicio se quedaría sin permisos." >&2
    exit 1
  fi
fi

# La cuenta de servicio hereda las políticas de su usuario padre (la
# acotada al bucket). Si la clave ya existía con otra contraseña, se
# alinean la clave y la política con lo que dice el entorno, sin borrarla:
# la clave del `.env` tiene que ser la que funciona.
if mc admin user svcacct add "$ALIAS" "$APP_USER" \
      --access-key "$S3_APP_ACCESS_KEY" \
      --secret-key "$S3_APP_SECRET_KEY" \
      --policy "$ARCHIVO_POLITICA" >/dev/null 2>&1; then
  echo "   cuenta de servicio creada para $APP_USER"
else
  # La clave ya existía (una corrida anterior, o una rotación): se alinean
  # la contraseña y la política con lo que dice el entorno, sin borrarla.
  if mc admin user svcacct edit "$ALIAS" "$S3_APP_ACCESS_KEY" \
      --secret-key "$S3_APP_SECRET_KEY" \
      --policy "$ARCHIVO_POLITICA" >/dev/null 2>&1; then
    echo "   cuenta de servicio actualizada para $APP_USER"
  else
    echo "ERROR: no se pudo crear ni actualizar la cuenta de servicio $S3_APP_ACCESS_KEY" >&2
    echo "       (mc admin user svcacct add / edit): la aplicación se queda" >&2
    echo "       sin credenciales válidas para $BUCKET." >&2
    exit 1
  fi
fi

if [ -n "$PREFIX" ]; then
  ALCANCE="$BUCKET/$PREFIX"
else
  ALCANCE="$BUCKET"
fi
echo "OK: la aplicación entra con una cuenta acotada a $ALCANCE"
