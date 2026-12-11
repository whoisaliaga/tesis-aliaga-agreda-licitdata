#!/usr/bin/env python3
"""Valida el `.env` de producción antes de levantar el stack.

Uso:
    python3 scripts/check_env_produccion.py [ruta/al/.env]

Lee el archivo, revisa que todos los secretos estén definidos y que la
configuración sea segura para producción, y lista **todo** lo que falta (no
corta en el primer error). Devuelve código de salida 1 si hay errores y 0 si
todo está bien.

Es la primera barrera de la fase ODD 013 / S2: un `.env` incompleto tiene que
fallar antes de que `docker compose` intente levantar algo.
"""
from __future__ import annotations

import stat
import sys
from pathlib import Path

# Variables que el compose de producción exige (ver docker-compose.prod.yml).
# `REDIS_URL` no está: el compose la resuelve por defecto con el servicio
# `redis` del propio stack, así que no hace falta en el `.env` del operador.
VARIABLES_OBLIGATORIAS: tuple[str, ...] = (
    "POSTGRES_PASSWORD",
    "DB_APP_USER",
    "DB_APP_PASSWORD",
    "DB_EXPORTER_USER",
    "DB_EXPORTER_PASSWORD",
    "JWT_SECRET",
    "SECRETS_KEY",
    "S3_ACCESS_KEY",
    "S3_SECRET_KEY",
    "S3_APP_ACCESS_KEY",
    "S3_APP_SECRET_KEY",
    "STORAGE_BUCKET",
    "GF_SECURITY_ADMIN_USER",
    "GF_SECURITY_ADMIN_PASSWORD",
    "APP_PUBLIC_URL",
    "CORS_ALLOWED_ORIGINS",
    "COOKIE_SECURE",
    "EXPOSE_RESET_LINKS",
    "ENVIRONMENT",
    "TLS_CERT_PATH",
    "TLS_KEY_PATH",
    "MINIO_IMAGE",
)

# Valores publicados en env.example / docker-compose.yml. Reusarlos en
# producción es un error de configuración.
VALORES_DE_DESARROLLO: dict[str, tuple[str, ...]] = {
    "POSTGRES_PASSWORD": ("postgres",),
    "JWT_SECRET": ("dev-only-secret-change-me-0123456789abcdef0123456789",),
    "SECRETS_KEY": ("dev-secrets-key-change-me-0123456789abcdef",),
    "S3_ACCESS_KEY": ("minioadmin",),
    "S3_SECRET_KEY": ("minioadmin123",),
    # Roles de mínimo privilegio (T2.3) y cuenta de servicio de MinIO (T2.4).
    "DB_APP_PASSWORD": ("licitdata-app-local",),
    "DB_EXPORTER_PASSWORD": ("licitdata-exporter-local",),
    "S3_APP_ACCESS_KEY": ("licitdataapp",),
    "S3_APP_SECRET_KEY": ("licitdataapp-local-secret",),
}

# Entornos en los que la aplicación NO exige secretos reales.
ENTORNOS_LOCALES: tuple[str, ...] = ("local", "docker", "test", "ci")

LONGITUD_MINIMA_SECRETO = 32
# Las contraseñas de los roles y de la cuenta de MinIO: 16 caracteres como
# mínimo. No comparten el mínimo de 32 porque su comando de generación
# (`openssl rand -hex 24`) produce 24.
LONGITUD_MINIMA_PASSWORD = 16

# Caracteres que rompen la URL de conexión que arma el compose.
CARACTERES_INSEGUROS_EN_PASSWORD = "@:/?#&%"

COMO_GENERAR: dict[str, str] = {
    "POSTGRES_PASSWORD": "openssl rand -hex 24",
    "DB_APP_PASSWORD": "openssl rand -hex 24",
    "DB_EXPORTER_PASSWORD": "openssl rand -hex 24",
    "JWT_SECRET": "openssl rand -hex 32",
    "SECRETS_KEY": "openssl rand -hex 32",
    "S3_ACCESS_KEY": "openssl rand -hex 8",
    "S3_SECRET_KEY": "openssl rand -hex 20",
    "S3_APP_ACCESS_KEY": "openssl rand -hex 8",
    "S3_APP_SECRET_KEY": "openssl rand -hex 20",
    "GF_SECURITY_ADMIN_PASSWORD": "openssl rand -base64 24",
}


def leer_env(ruta: Path) -> dict[str, str]:
    """Devuelve las variables definidas en el archivo .env."""
    valores: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        texto = linea.strip()
        if not texto or texto.startswith("#"):
            continue
        if texto.startswith("export "):
            texto = texto[len("export ") :].strip()
        if "=" not in texto:
            continue
        clave, _, valor = texto.partition("=")
        clave = clave.strip()
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in ("'", '"'):
            valor = valor[1:-1]
        if clave:
            valores[clave] = valor
    return valores


def validar(variables: dict[str, str], ruta: Path) -> tuple[list[str], list[str]]:
    """Devuelve (errores, avisos) del .env de producción."""
    errores: list[str] = []
    avisos: list[str] = []

    def falta(nombre: str) -> bool:
        valor = variables.get(nombre, "").strip()
        if valor:
            return False
        como = COMO_GENERAR.get(nombre)
        detalle = f" Generá una con: {como}." if como else ""
        errores.append(f"{nombre}: falta o está vacía.{detalle}")
        return True

    for nombre in VARIABLES_OBLIGATORIAS:
        falta(nombre)

    # Secretos: longitud mínima y nada de valores de desarrollo.
    for nombre in ("JWT_SECRET", "SECRETS_KEY"):
        valor = variables.get(nombre, "").strip()
        if not valor:
            continue
        if len(valor) < LONGITUD_MINIMA_SECRETO:
            errores.append(
                f"{nombre}: tiene {len(valor)} caracteres y el mínimo es "
                f"{LONGITUD_MINIMA_SECRETO}. Generá una nueva con: "
                f"{COMO_GENERAR[nombre]}."
            )
        if valor in VALORES_DE_DESARROLLO[nombre]:
            errores.append(
                f"{nombre}: conserva el valor de desarrollo publicado. Definí "
                "uno propio antes de desplegar."
            )

    # Contraseñas de los roles de base de datos y de la cuenta de MinIO.
    for nombre in ("DB_APP_PASSWORD", "DB_EXPORTER_PASSWORD", "S3_APP_SECRET_KEY"):
        valor = variables.get(nombre, "").strip()
        if not valor:
            continue
        if len(valor) < LONGITUD_MINIMA_PASSWORD:
            # La búsqueda no puede lanzar KeyError: un validador que se cae
            # oculta el resto de los hallazgos y corta el despliegue.
            como_generar = COMO_GENERAR.get(nombre, "openssl rand -hex 24")
            errores.append(
                f"{nombre}: tiene {len(valor)} caracteres y el mínimo es "
                f"{LONGITUD_MINIMA_PASSWORD}. Generá una nueva con: "
                f"{como_generar}."
            )

    # Credenciales que no pueden ser las de desarrollo.
    for nombre, developed in VALORES_DE_DESARROLLO.items():
        if nombre in ("JWT_SECRET", "SECRETS_KEY"):
            continue
        valor = variables.get(nombre, "").strip()
        if valor and valor in developed:
            errores.append(
                f"{nombre}: conserva el valor de desarrollo "
                f"('{valor}'). Definí uno propio antes de desplegar."
            )

    # MinIO impone sus propios límites: la clave de acceso admite de 3 a 20
    # caracteres y el secreto de 8 a 40. Un valor fuera de ese rango hace
    # fallar la creación de la cuenta de servicio en el arranque, con un
    # error que no dice nada del `.env`.
    for nombre, minimo, maximo in (
        ("S3_ACCESS_KEY", 3, 20),
        ("S3_APP_ACCESS_KEY", 3, 20),
        ("S3_SECRET_KEY", 8, 40),
        ("S3_APP_SECRET_KEY", 8, 40),
    ):
        valor = variables.get(nombre, "").strip()
        if not valor:
            continue
        if not minimo <= len(valor) <= maximo:
            errores.append(
                f"{nombre}: tiene {len(valor)} caracteres y MinIO admite entre "
                f"{minimo} y {maximo}. Generá una nueva con: {COMO_GENERAR[nombre]}."
            )

    # La separación de credenciales que el despliegue con mínimo privilegio
    # necesita: si el rol de la aplicación es el superusuario, si la
    # aplicación entra con la cuenta root de MinIO o si el exporter comparte
    # rol con la aplicación, el aislamiento no existe.
    app_user = variables.get("DB_APP_USER", "").strip()
    exporter_user = variables.get("DB_EXPORTER_USER", "").strip()
    if app_user and app_user.lower() == "postgres":
        errores.append(
            "DB_APP_USER: la aplicación no puede entrar con el superusuario "
            "'postgres'. Definí un rol propio sin SUPERUSER."
        )
    if app_user and exporter_user and app_user == exporter_user:
        errores.append(
            f"DB_APP_USER y DB_EXPORTER_USER son el mismo rol ('{app_user}'). "
            "El exporter es de solo lectura: necesita su propio rol."
        )
    s3_app = variables.get("S3_APP_ACCESS_KEY", "").strip()
    s3_root = variables.get("S3_ACCESS_KEY", "").strip()
    if s3_app and s3_root and s3_app == s3_root:
        errores.append(
            "S3_APP_ACCESS_KEY es igual a S3_ACCESS_KEY: la aplicación "
            "entraría con la cuenta root de MinIO. Definí una cuenta de "
            "servicio propia."
        )

    # La contraseña de Postgres y las de los roles viajan dentro de una URL.
    for nombre in ("POSTGRES_PASSWORD", "DB_APP_PASSWORD", "DB_EXPORTER_PASSWORD"):
        password = variables.get(nombre, "")
        if not password:
            continue
        malos = sorted(set(password) & set(CARACTERES_INSEGUROS_EN_PASSWORD))
        if malos:
            errores.append(
                f"{nombre}: contiene caracteres que rompen la URL de "
                f"conexión ({', '.join(malos)}). Usá una contraseña alfanumérica, "
                f"por ejemplo: {COMO_GENERAR[nombre]}."
            )

    # Cookies y recuperación.
    cookie_secure = variables.get("COOKIE_SECURE", "").strip().lower()
    if cookie_secure and cookie_secure != "true":
        errores.append(
            "COOKIE_SECURE: debe ser true en producción (la cookie de sesión "
            f"requiere HTTPS). Valor actual: '{variables.get('COOKIE_SECURE', '')}'."
        )

    reset_links = variables.get("EXPOSE_RESET_LINKS", "").strip().lower()
    if reset_links and reset_links != "false":
        errores.append(
            "EXPOSE_RESET_LINKS: debe ser false en producción (los enlaces de "
            f"recuperación no se escriben en los logs). Valor actual: "
            f"'{variables.get('EXPOSE_RESET_LINKS', '')}'."
        )

    # URL pública.
    url = variables.get("APP_PUBLIC_URL", "").strip()
    if url and not url.lower().startswith("https://"):
        errores.append(
            f"APP_PUBLIC_URL: debe empezar con https:// (valor actual: '{url}')."
        )

    # Orígenes permitidos.
    origenes = variables.get("CORS_ALLOWED_ORIGINS", "").strip()
    if origenes:
        for origen in [o.strip() for o in origenes.split(",") if o.strip()]:
            if "localhost" in origen or "127.0.0.1" in origen or "0.0.0.0" in origen:
                errores.append(
                    f"CORS_ALLOWED_ORIGINS: '{origen}' apunta a la máquina "
                    "local. En producción solo va el dominio público."
                )
            if not origen.lower().startswith("https://"):
                errores.append(
                    f"CORS_ALLOWED_ORIGINS: '{origen}' debe empezar con https://."
                )

    # Entorno.
    entorno = variables.get("ENVIRONMENT", "").strip().lower()
    if entorno and entorno in ENTORNOS_LOCALES:
        errores.append(
            f"ENVIRONMENT: '{entorno}' es un entorno de desarrollo. En "
            "producción debe ser 'production' (o 'staging')."
        )
    elif entorno and entorno != "production":
        avisos.append(
            f"ENVIRONMENT: '{entorno}' no es 'production'. Confirmá que sea el "
            "entorno correcto antes de desplegar."
        )

    # TLS: las rutas tienen que estar; los archivos pueden llegar después.
    for nombre in ("TLS_CERT_PATH", "TLS_KEY_PATH"):
        valor = variables.get(nombre, "").strip()
        if not valor:
            continue
        # Ojo: esta variable no puede ser `ruta`, que es el archivo .env que
        # se revisa más abajo.
        ruta_tls = Path(valor)
        if ruta_tls.is_dir():
            errores.append(
                f"{nombre}: '{valor}' es un directorio. Docker montaría una "
                "carpeta vacía en ese lugar y nginx no arrancaría: apuntá al "
                "archivo real del certificado."
            )
        elif not ruta_tls.exists():
            avisos.append(
                f"{nombre}: el archivo '{valor}' todavía no existe en este "
                "servidor. El despliegue no va a levantar hasta que el "
                "cliente entregue el certificado."
            )

    # Imagen de MinIO: tiene que estar fijada y ser reproducible. El registro
    # público de MinIO exige autenticación, así que el despliegue declara la
    # imagen que puede descargar (un espejo o el registro propio del cliente).
    imagen = variables.get("MINIO_IMAGE", "").strip()
    if imagen:
        sin_digest = "@sha256:" not in imagen
        # La etiqueta es lo que va después de la última barra: `repo:tag`.
        etiqueta = imagen.rsplit("/", 1)[-1]
        if sin_digest and ":" not in etiqueta:
            errores.append(
                f"MINIO_IMAGE: '{imagen}' no está fijada. Sin digest y sin "
                "etiqueta, el runtime la resuelve como 'latest', que cambia de "
                "contenido entre despliegues. Usá el digest (@sha256:...) o una "
                "etiqueta de versión."
            )
        elif sin_digest and etiqueta.endswith(":latest"):
            errores.append(
                f"MINIO_IMAGE: '{imagen}' usa una etiqueta mutable. Fijá una "
                "versión o, mejor, un digest (@sha256:...)."
            )
        elif sin_digest:
            avisos.append(
                f"MINIO_IMAGE: '{imagen}' está fijada por etiqueta. Para que el "
                "despliegue sea reproducible, usá el digest "
                "(@sha256:...)."
            )

    # Permisos del archivo: contiene todos los secretos.
    try:
        modo = stat.S_IMODE(ruta.stat().st_mode)
        if modo & (stat.S_IRGRP | stat.S_IROTH):
            errores.append(
                f"{ruta.name}: permisos {modo:o}. Un .env con secretos no "
                "puede ser legible por otros usuarios: usá chmod 600."
            )
    except OSError:  # pragma: no cover - el archivo ya se leyó sin error
        pass

    return errores, avisos


def main(argv: list[str]) -> int:
    if len(argv) > 2:
        print(
            "Uso: python3 scripts/check_env_produccion.py [ruta/al/.env]\n"
            "Sin argumento revisa el .env del directorio actual.",
            file=sys.stderr,
        )
        return 2

    ruta = Path(argv[1]).expanduser() if len(argv) == 2 else Path(".env")
    print("== Validación del .env de producción ==")
    print(f"Archivo: {ruta.resolve()}")

    if not ruta.is_file():
        print()
        print("ERROR: el archivo no existe.")
        print(
            "  Generá uno desde la plantilla del repositorio:\n"
            "    cp env.production.example .env\n"
            "  y completá los secretos."
        )
        print()
        print("RESULTADO: NO APTO PARA PRODUCCIÓN (1 error)")
        return 1

    variables = leer_env(ruta)
    errores, avisos = validar(variables, ruta)

    if errores:
        print()
        print(f"ERRORES ({len(errores)}):")
        for numero, error in enumerate(errores, start=1):
            print(f"  {numero}. {error}")
    if avisos:
        print()
        print(f"AVISOS ({len(avisos)}):")
        for numero, aviso in enumerate(avisos, start=1):
            print(f"  {numero}. {aviso}")

    print()
    if errores:
        plural = "error" if len(errores) == 1 else "errores"
        print(
            f"RESULTADO: NO APTO PARA PRODUCCIÓN ({len(errores)} {plural}, "
            f"{len(avisos)} avisos)"
        )
        print(
            "Corregí lo anterior y volvé a correr el chequeo. El stack no "
            "debe levantarse con un .env incompleto."
        )
        return 1

    print("RESULTADO: OK — el .env cumple los requisitos de producción.")
    if avisos:
        print("Revisá los avisos: no impiden el despliegue.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
