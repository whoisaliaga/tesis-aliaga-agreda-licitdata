"""Pruebas del validador del `.env` de producción.

El validador (`scripts/check_env_produccion.py`) es la primera barrera del
despliegue: un `.env` incompleto tiene que fallar antes de que `docker
compose` levante nada.

En la segunda mitad del fichero están las pruebas de la otra mitad del
despliegue de la que depende el validador: la cuenta de servicio de MinIO
(`scripts/minio_service_account.sh`) y la superficie que el compose deja
expuesta a través del proxy del socket de Docker.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[2]
RUTA_VALIDADOR = RAIZ / "scripts" / "check_env_produccion.py"
RUTA_SCRIPT_MINIO = RAIZ / "scripts" / "minio_service_account.sh"
RUTA_COMPOSE = RAIZ / "docker-compose.yml"
RUTA_COMPOSE_PROD = RAIZ / "docker-compose.prod.yml"
RUTA_ALLOY = RAIZ / "observability" / "alloy" / "config.alloy"


def _cargar_validador():
    spec = importlib.util.spec_from_file_location("check_env_produccion", RUTA_VALIDADOR)
    assert spec is not None and spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


validador = _cargar_validador()

# Un .env completo y seguro: los secretos tienen la longitud mínima y no
# repiten los valores publicados de desarrollo.
BASE_VALIDA: dict[str, str] = {
    "POSTGRES_PASSWORD": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6",
    "JWT_SECRET": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
    "SECRETS_KEY": "fedcba9876543210fedcba9876543210fedcba9876543210fedcba9876543210",
    "S3_ACCESS_KEY": "minioadm",
    "S3_SECRET_KEY": "minioadmin1234567890abcdef",
    # Rol de mínimo privilegio de la aplicación y del exporter (T2.3), y
    # cuenta de servicio de MinIO acotada al bucket (T2.4).
    "DB_APP_USER": "licitdata_app",
    "DB_APP_PASSWORD": "b1c2d3e4f5a6b1c2d3e4f5a6b1c2d3e4f5a6b1c2d3e4f5a6b1c2",
    "DB_EXPORTER_USER": "licitdata_exporter",
    "DB_EXPORTER_PASSWORD": "c1d2e3f4a5b6c1d2e3f4a5b6c1d2e3f4a5b6c1d2e3f4a5b6c1d2",
    "S3_APP_ACCESS_KEY": "licitdataapp01",
    "S3_APP_SECRET_KEY": "d1e2f3a4b5c6d1e2f3a4b5c6d1e2f3a4b5c6d1e2",
    "STORAGE_BUCKET": "documentos-licitdata",
    "GF_SECURITY_ADMIN_USER": "admin",
    "GF_SECURITY_ADMIN_PASSWORD": "GrafanaLocal2026Temporal",
    "APP_PUBLIC_URL": "https://licitdata.example.com",
    "CORS_ALLOWED_ORIGINS": "https://licitdata.example.com",
    "COOKIE_SECURE": "true",
    "EXPOSE_RESET_LINKS": "false",
    "ENVIRONMENT": "production",
    # La imagen de MinIO tiene que estar fijada: el registro público de MinIO
    # exige autenticación y una etiqueta mutable no es reproducible.
    "MINIO_IMAGE": "ghcr.io/coollabsio/minio@sha256:69b55a1c1c5dc285ce04db96689f5b2102317fc77a50680a1874ca6efd1c87f9",
    # Redis es obligatorio en producción: sin él el límite de regeneraciones
    # queda por proceso y se multiplica por el número de réplicas.
    "REDIS_URL": "redis://redis:6379/0",
}


def _archivo_env(tmp_path: Path, **extra: str) -> Path:
    variables = dict(BASE_VALIDA)
    variables.update(extra)
    ruta = tmp_path / ".env"
    ruta.write_text(
        "\n".join(f"{clave}={valor}" for clave, valor in variables.items()) + "\n",
        encoding="utf-8",
    )
    # Un .env con secretos no debería ser legible por otros usuarios.
    ruta.chmod(0o600)
    return ruta


def _certificados(tmp_path: Path) -> tuple[str, str]:
    cert = tmp_path / "fullchain.pem"
    key = tmp_path / "privkey.pem"
    cert.write_text("cert", encoding="utf-8")
    key.write_text("key", encoding="utf-8")
    return str(cert), str(key)


def test_env_completo_no_tiene_errores(tmp_path: Path) -> None:
    cert, key = _certificados(tmp_path)
    ruta = _archivo_env(tmp_path, TLS_CERT_PATH=cert, TLS_KEY_PATH=key)

    errores, avisos = validador.validar(validador.leer_env(ruta), ruta)

    assert errores == []
    assert avisos == []


def test_tls_es_obligatorio(tmp_path: Path) -> None:
    """Sin rutas de TLS el despliegue no puede levantar: tiene que ser error."""
    ruta = _archivo_env(tmp_path)

    errores, _ = validador.validar(validador.leer_env(ruta), ruta)

    assert any("TLS_CERT_PATH" in error for error in errores)
    assert any("TLS_KEY_PATH" in error for error in errores)


def test_certificado_inexistente_es_aviso_con_consecuencia(tmp_path: Path) -> None:
    """El certificado puede llegar después, pero el aviso dice que no levanta."""
    ruta = _archivo_env(
        tmp_path,
        TLS_CERT_PATH="/etc/letsencrypt/live/licitdata.example.com/fullchain.pem",
        TLS_KEY_PATH="/etc/letsencrypt/live/licitdata.example.com/privkey.pem",
    )

    errores, avisos = validador.validar(validador.leer_env(ruta), ruta)

    assert errores == []
    assert len(avisos) == 2
    assert all("no va a levantar" in aviso for aviso in avisos)


def test_certificado_que_es_un_directorio_es_error(tmp_path: Path) -> None:
    """Si la ruta es una carpeta, docker monta una carpeta vacía y nginx no arranca."""
    carpeta = tmp_path / "certificados"
    carpeta.mkdir()
    ruta = _archivo_env(tmp_path, TLS_CERT_PATH=str(carpeta), TLS_KEY_PATH=str(carpeta))

    errores, _ = validador.validar(validador.leer_env(ruta), ruta)

    assert any("es un directorio" in error for error in errores)


def test_imagen_de_minio_es_obligatoria(tmp_path: Path) -> None:
    """Sin imagen fijada el despliegue no puede descargar MinIO: tiene que ser error."""
    cert, key = _certificados(tmp_path)
    variables = dict(BASE_VALIDA)
    variables.pop("MINIO_IMAGE")
    ruta = tmp_path / ".env"
    ruta.write_text(
        "\n".join(f"{clave}={valor}" for clave, valor in variables.items()) + "\n",
        encoding="utf-8",
    )
    ruta.chmod(0o600)

    errores, _ = validador.validar(validador.leer_env(ruta), ruta)

    assert any("MINIO_IMAGE" in error for error in errores)


def test_imagen_de_minio_no_puede_ser_una_etiqueta_mutable(tmp_path: Path) -> None:
    """`:latest` cambia de contenido entre despliegues: no es reproducible."""
    cert, key = _certificados(tmp_path)
    ruta = _archivo_env(
        tmp_path, TLS_CERT_PATH=cert, TLS_KEY_PATH=key, MINIO_IMAGE="ghcr.io/x/minio:latest"
    )

    errores, _ = validador.validar(validador.leer_env(ruta), ruta)

    assert any("MINIO_IMAGE" in error and "latest" in error for error in errores)


def test_imagen_de_minio_sin_etiqueta_es_error(tmp_path: Path) -> None:
    """Sin etiqueta ni digest, el runtime la toma como `latest`."""
    cert, key = _certificados(tmp_path)
    ruta = _archivo_env(
        tmp_path, TLS_CERT_PATH=cert, TLS_KEY_PATH=key, MINIO_IMAGE="ghcr.io/coollabsio/minio"
    )

    errores, _ = validador.validar(validador.leer_env(ruta), ruta)

    assert any("MINIO_IMAGE" in error and "fijada" in error for error in errores)


def test_imagen_de_minio_sin_digest_avisa_de_reproducibilidad(tmp_path: Path) -> None:
    """Una etiqueta versionada funciona; el digest es lo que la hace reproducible."""
    cert, key = _certificados(tmp_path)
    ruta = _archivo_env(
        tmp_path,
        TLS_CERT_PATH=cert,
        TLS_KEY_PATH=key,
        MINIO_IMAGE="ghcr.io/coollabsio/minio:RELEASE.2025-10-15T17-29-55Z",
    )

    errores, avisos = validador.validar(validador.leer_env(ruta), ruta)

    assert errores == []
    assert any("MINIO_IMAGE" in aviso for aviso in avisos)


def test_leer_env_salta_comentarios_y_acepta_export(tmp_path: Path) -> None:
    ruta = tmp_path / ".env"
    ruta.write_text(
        "# comentario\n"
        "\n"
        "export POSTGRES_PASSWORD=con-comillas\n"
        'CORS_ALLOWED_ORIGINS="https://a.example.com,https://b.example.com"\n'
        "sin_igual\n",
        encoding="utf-8",
    )

    valores = validador.leer_env(ruta)

    assert valores["POSTGRES_PASSWORD"] == "con-comillas"
    assert valores["CORS_ALLOWED_ORIGINS"] == "https://a.example.com,https://b.example.com"
    assert "sin_igual" not in valores


def test_redis_es_opcional_en_el_env(tmp_path: Path) -> None:
    """El compose aporta el Redis del propio stack: no hace falta en el `.env`.

    Exigirla en el `.env` y en el compose eran dos fuentes de verdad para lo
    mismo: el operador tenía que definir una variable que el stack ya
    resolvía por defecto.
    """
    variables = dict(BASE_VALIDA)
    variables.pop("REDIS_URL")
    ruta = tmp_path / ".env"
    ruta.write_text(
        "\n".join(f"{clave}={valor}" for clave, valor in variables.items()) + "\n",
        encoding="utf-8",
    )
    ruta.chmod(0o600)

    errores, _ = validador.validar(validador.leer_env(ruta), ruta)

    assert not any("REDIS_URL" in error for error in errores), errores


def test_permisos_del_env_son_obligatorios(tmp_path: Path) -> None:
    """El .env guarda todos los secretos: legible por el grupo es un error."""
    cert, key = _certificados(tmp_path)
    ruta = _archivo_env(tmp_path, TLS_CERT_PATH=cert, TLS_KEY_PATH=key)
    ruta.chmod(0o644)

    errores, avisos = validador.validar(validador.leer_env(ruta), ruta)

    assert any("chmod 600" in error for error in errores)
    assert not any("chmod 600" in aviso for aviso in avisos)


def test_rol_de_aplicacion_no_puede_ser_superusuario(tmp_path: Path) -> None:
    """Si la aplicación entra como `postgres`, el mínimo privilegio no existe."""
    cert, key = _certificados(tmp_path)
    ruta = _archivo_env(tmp_path, TLS_CERT_PATH=cert, TLS_KEY_PATH=key, DB_APP_USER="postgres")

    errores, _ = validador.validar(validador.leer_env(ruta), ruta)

    assert any("DB_APP_USER" in error and "superusuario" in error for error in errores)


def test_exporter_no_comparte_rol_con_la_aplicacion(tmp_path: Path) -> None:
    """El exporter es de solo lectura: necesita un rol propio."""
    cert, key = _certificados(tmp_path)
    ruta = _archivo_env(
        tmp_path, TLS_CERT_PATH=cert, TLS_KEY_PATH=key, DB_EXPORTER_USER="licitdata_app"
    )

    errores, _ = validador.validar(validador.leer_env(ruta), ruta)

    assert any("DB_EXPORTER_USER" in error for error in errores)


def test_aplicacion_no_usa_la_credencial_root_de_minio(tmp_path: Path) -> None:
    """Con la clave root, la cuenta de servicio acotada al bucket no sirve de nada."""
    cert, key = _certificados(tmp_path)
    ruta = _archivo_env(
        tmp_path, TLS_CERT_PATH=cert, TLS_KEY_PATH=key, S3_APP_ACCESS_KEY="minioadm"
    )

    errores, _ = validador.validar(validador.leer_env(ruta), ruta)

    assert any("S3_APP_ACCESS_KEY" in error for error in errores)


def test_contrasena_corta_es_error(tmp_path: Path) -> None:
    """Una contraseña de un carácter no es una contraseña."""
    cert, key = _certificados(tmp_path)
    ruta = _archivo_env(tmp_path, TLS_CERT_PATH=cert, TLS_KEY_PATH=key, DB_APP_PASSWORD="corta")

    errores, _ = validador.validar(validador.leer_env(ruta), ruta)

    assert any("DB_APP_PASSWORD" in error and "mínimo" in error for error in errores)


def test_contrasena_corta_no_rompe_el_validador_si_falta_la_pista(monkeypatch, tmp_path):
    """Una pista de generación ausente no puede tirar el validador.

    El validador se usa como puerta del despliegue: si se cae por una clave
    ausente, el resto de los hallazgos no se ven y el despliegue se corta sin
    explicación.
    """
    cert, key = _certificados(tmp_path)
    ruta = _archivo_env(tmp_path, TLS_CERT_PATH=cert, TLS_KEY_PATH=key, DB_APP_PASSWORD="corta")
    pistas = dict(validador.COMO_GENERAR)
    pistas.pop("DB_APP_PASSWORD", None)
    monkeypatch.setattr(validador, "COMO_GENERAR", pistas)

    errores, _ = validador.validar(validador.leer_env(ruta), ruta)

    assert any("DB_APP_PASSWORD" in error and "mínimo" in error for error in errores)


def test_secreto_de_minio_mas_largo_de_lo_que_admite_es_error(tmp_path: Path) -> None:
    """MinIO acepta hasta 40 caracteres: más largo hace fallar la cuenta de servicio."""
    cert, key = _certificados(tmp_path)
    ruta = _archivo_env(
        tmp_path, TLS_CERT_PATH=cert, TLS_KEY_PATH=key, S3_APP_SECRET_KEY="a" * 41
    )

    errores, _ = validador.validar(validador.leer_env(ruta), ruta)

    assert any("S3_APP_SECRET_KEY" in error and "MinIO" in error for error in errores)


# ── La cuenta de servicio de MinIO ─────────────────────────────────────────
# El script `scripts/minio_service_account.sh` deja la cuenta root de MinIO
# solo para administrar el servidor de objetos y da a la aplicación una cuenta
# de servicio acotada al bucket. Ese script es una barrera: si deja pasar un
# fallo, el despliegue parece correcto y la aplicación no puede tocar los
# objetos.
#
# Las pruebas lo ejecutan con un `mc` falso (un binario en un directorio
# temporal que va al principio del PATH) que registra cada invocación y
# puede fallar donde el script le ordene. Así se comprueba lo que el script
# hace de verdad: qué comandos ejecuta, qué imprime y con qué código sale.

# Un `mc` falso: registra la invocación y falla según lo que digan las
# variables MC_FALLA_*.
MC_FALSO = """#!/bin/sh
printf '%s\\n' "$*" >> "$MC_LOG"
if [ "$1" = "admin" ] && [ "$2" = "user" ]; then
  case "$3" in
    add)
      [ "${MC_FALLA_USER_ADD:-0}" = "1" ] && exit 1
      exit 0
      ;;
    info)
      [ "${MC_USUARIO_EXISTE:-0}" = "1" ] && exit 0
      exit 1
      ;;
    svcacct)
      case "$4" in
        add)
          [ "${MC_FALLA_SVCACCT_ADD:-0}" = "1" ] && exit 1
          exit 0
          ;;
        edit)
          [ "${MC_FALLA_SVCACCT_EDIT:-0}" = "1" ] && exit 1
          exit 0
          ;;
      esac
      ;;
  esac
fi
if [ "$1" = "admin" ] && [ "$2" = "policy" ]; then
  case "$3" in
    create)
      [ "${MC_FALLA_POLICY_CREATE:-0}" = "1" ] && exit 1
      exit 0
      ;;
    info)
      [ "${MC_FALLA_POLICY_INFO:-0}" = "1" ] && exit 1
      exit 0
      ;;
    attach)
      [ "${MC_FALLA_POLICY_ATTACH:-0}" = "1" ] && exit 1
      exit 0
      ;;
  esac
fi
exit 0
"""

CONTRASENA_ROOT = "root-secreto-de-prueba-1234"
SECRETO_CUENTA_SERVICIO = "secreto-de-la-cuenta-de-servicio"


def _ejecutar_script_minio(tmp_path: Path, **variables: str) -> tuple[subprocess.CompletedProcess, Path]:
    """Ejecuta el script con un `mc` falso y devuelve el resultado y el registro."""
    binario = tmp_path / "bin"
    binario.mkdir(parents=True)
    registro = tmp_path / "mc.log"
    mc = binario / "mc"
    mc.write_text(MC_FALSO, encoding="utf-8")
    mc.chmod(0o755)

    entorno = os.environ.copy()
    entorno.update(
        {
            "PATH": f"{binario}{os.pathsep}{entorno['PATH']}",
            "MC_LOG": str(registro),
            "MINIO_ROOT_USER": "minioadm",
            "MINIO_ROOT_PASSWORD": CONTRASENA_ROOT,
            "S3_APP_ACCESS_KEY": "licitdataapp01",
            "S3_APP_SECRET_KEY": SECRETO_CUENTA_SERVICIO,
            "STORAGE_BUCKET": "documentos-licitdata",
        }
    )
    entorno.update(variables)

    resultado = subprocess.run(  # noqa: S603
        ["/bin/sh", str(RUTA_SCRIPT_MINIO)],
        env=entorno,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return resultado, registro


def _invocaciones(registro: Path) -> list[str]:
    if not registro.exists():
        return []
    return [linea for linea in registro.read_text(encoding="utf-8").splitlines() if linea]


def _contrasena_del_usuario_padre(registro: Path) -> str:
    """La contraseña con la que se creó el usuario IAM padre."""
    for linea in _invocaciones(registro):
        partes = linea.split()
        if partes[:3] == ["admin", "user", "add"]:
            return partes[5]
    raise AssertionError(f"el script no creó el usuario IAM padre: {_invocaciones(registro)}")


def test_la_contrasena_del_usuario_padre_no_se_deriva_de_la_root(tmp_path: Path) -> None:
    """La contraseña del usuario padre no puede derivarse de la contraseña root.

    La cuenta root es administrativa: quien la tiene administra MinIO. Si la
    contraseña del usuario padre se derivara de ella, quien tuviera la root
    derivaría una credencial más y entraría con la política de la aplicación.
    """
    resultado, registro = _ejecutar_script_minio(tmp_path)

    assert resultado.returncode == 0, resultado.stderr
    contrasena = _contrasena_del_usuario_padre(registro)
    assert contrasena != CONTRASENA_ROOT
    assert contrasena not in CONTRASENA_ROOT
    assert f"{CONTRASENA_ROOT}.parent" not in contrasena


def test_la_contrasena_del_usuario_padre_es_aleatoria(tmp_path: Path) -> None:
    """Dos corridas dan dos contraseñas: no hay nada fijo que adivinar."""
    primera, registro_uno = _ejecutar_script_minio(tmp_path / "uno")
    segunda, registro_dos = _ejecutar_script_minio(tmp_path / "dos")

    assert primera.returncode == 0, primera.stderr
    assert segunda.returncode == 0, segunda.stderr
    assert _contrasena_del_usuario_padre(registro_uno) != _contrasena_del_usuario_padre(
        registro_dos
    )


def test_el_script_no_imprime_ninguna_contrasena(tmp_path: Path) -> None:
    """Ni la contraseña root ni la del usuario padre salen por la salida."""
    resultado, registro = _ejecutar_script_minio(tmp_path)

    assert resultado.returncode == 0, resultado.stderr
    salida = resultado.stdout + resultado.stderr
    assert CONTRASENA_ROOT not in salida, salida
    assert SECRETO_CUENTA_SERVICIO not in salida, salida
    assert _contrasena_del_usuario_padre(registro) not in salida, salida


def test_el_script_aborta_si_no_se_puede_crear_el_usuario_padre(tmp_path: Path) -> None:
    """Si el usuario IAM no se puede crear (IAM caído), el script tiene que fallar.

    Un `|| true` a secas convertía un fallo real en un despliegue que parecía
    bueno con una cuenta de servicio inservible.
    """
    resultado, _ = _ejecutar_script_minio(
        tmp_path, MC_FALLA_USER_ADD="1", MC_USUARIO_EXISTE="0"
    )

    assert resultado.returncode != 0, "el script no puede salir en verde sin usuario IAM"
    assert "ERROR" in resultado.stderr, resultado.stderr
    assert "user add" in resultado.stderr, resultado.stderr


def test_el_script_continua_si_el_usuario_padre_ya_existe(tmp_path: Path) -> None:
    """Si el usuario ya existe, se sigue: no es un fallo, es idempotencia."""
    resultado, _ = _ejecutar_script_minio(
        tmp_path, MC_FALLA_USER_ADD="1", MC_USUARIO_EXISTE="1"
    )

    assert resultado.returncode == 0, resultado.stderr


def test_el_script_aborta_si_no_se_puede_adjuntar_la_politica(tmp_path: Path) -> None:
    """Sin política adjunta, la cuenta de servicio no puede tocar el bucket."""
    resultado, _ = _ejecutar_script_minio(tmp_path, MC_FALLA_POLICY_ATTACH="1")

    assert resultado.returncode != 0, "el script no puede salir en verde sin política"
    assert "ERROR" in resultado.stderr, resultado.stderr
    assert "policy attach" in resultado.stderr, resultado.stderr


def test_el_script_aborta_si_la_cuenta_de_servicio_no_se_puede_crear_ni_actualizar(
    tmp_path: Path,
) -> None:
    """Si ni `add` ni `edit` funcionan, la aplicación se queda sin credenciales."""
    resultado, _ = _ejecutar_script_minio(
        tmp_path, MC_FALLA_SVCACCT_ADD="1", MC_FALLA_SVCACCT_EDIT="1"
    )

    assert resultado.returncode != 0, "el script no puede salir en verde sin cuenta de servicio"
    assert "ERROR" in resultado.stderr, resultado.stderr


def test_el_script_actualiza_la_cuenta_de_servicio_si_la_clave_ya_existe(
    tmp_path: Path,
) -> None:
    """La clave que viene del `.env` tiene que ser la que funciona."""
    resultado, registro = _ejecutar_script_minio(tmp_path, MC_FALLA_SVCACCT_ADD="1")

    assert resultado.returncode == 0, resultado.stderr
    invocaciones = _invocaciones(registro)
    assert any(linea.startswith("admin user svcacct edit") for linea in invocaciones), invocaciones


def test_el_script_no_tiene_traza_de_shell() -> None:
    """Con `set -x`, la contraseña del usuario padre queda en los logs."""
    codigo = RUTA_SCRIPT_MINIO.read_text(encoding="utf-8")

    assert "set -x" not in codigo


# ── La superficie que deja el compose a través del proxy del socket ─────────
# Alloy usa el proxy para descubrir contenedores y leer sus logs. La API de
# redes también queda abierta porque el descubrimiento de contenedores de
# Docker la necesita para calcular las etiquetas de red de cada objetivo
# (verificado en runtime: con NETWORKS=0 el descubrimiento falla con 403 y
# no se recoge ningún stream). El resto de la API de Docker no se usa y no
# tiene que quedar expuesta.


class _CargadorSinTags(yaml.SafeLoader):
    """Cargador que ignora los tags de Compose (`!reset`, `!override`)."""


_CargadorSinTags.add_multi_constructor("!", lambda loader, suffix, node: None)


def _parsear_compose(ruta: Path) -> dict:
    return yaml.load(ruta.read_text(encoding="utf-8"), Loader=_CargadorSinTags)  # noqa: S506


def _entorno_del_proxy(ruta: Path) -> dict:
    compose = _parsear_compose(ruta)
    entorno = compose["services"]["socket-proxy"]["environment"]
    return {clave: str(valor) for clave, valor in entorno.items()}


def test_el_proxy_solo_expone_la_api_que_necesita_el_colector() -> None:
    """Quedan abiertas la de contenedores y la de redes; el resto, cerrada.

    La de redes la necesita el descubrimiento de contenedores de Docker para
    etiquetar sus objetivos: con `NETWORKS=0` el descubrimiento falla con
    403 y los logs dejan de llegar.
    """
    entorno = _entorno_del_proxy(RUTA_COMPOSE)

    assert entorno["CONTAINERS"] == "1", entorno
    assert entorno["NETWORKS"] == "1", entorno
    for api in ("EVENTS", "INFO", "SERVICES", "VOLUMES", "IMAGES", "POST"):
        assert entorno[api] == "0", f"{api} no debería estar expuesta: {entorno}"


def test_el_proxy_de_produccion_coincide_con_el_base() -> None:
    """El overlay de producción no puede ampliar (ni reducir en silencio) la API."""
    base = _entorno_del_proxy(RUTA_COMPOSE)
    produccion = _entorno_del_proxy(RUTA_COMPOSE_PROD)

    assert produccion == base, f"producción: {produccion} / base: {base}"


def test_alloy_no_consulta_la_api_de_redes_directamente() -> None:
    """La configuración de Alloy no pide redes: solo las usa el descubrimiento.

    La API de redes la consulta internamente el descubrimiento de contenedores
    de Docker para calcular las etiquetas de red, no la configuración de Alloy.
    """
    configuracion = RUTA_ALLOY.read_text(encoding="utf-8")

    assert "/networks" not in configuracion, configuracion


def test_el_comentario_del_proxy_describe_lo_que_queda_expuesto() -> None:
    """El comentario del compose tiene que decir la verdad sobre la superficie."""
    lineas = RUTA_COMPOSE.read_text(encoding="utf-8").splitlines()
    indice = lineas.index("  socket-proxy:")

    comentario = []
    for linea in reversed(lineas[:indice]):
        if not linea.strip().startswith("#"):
            break
        comentario.append(linea)

    texto = "\n".join(reversed(comentario)).lower()
    assert texto, "el servicio socket-proxy no tiene comentario"
    assert "contenedores" in texto, texto
    assert "logs" in texto, texto
    # El comentario tiene que decir la verdad sobre las redes: si quedan
    # abiertas, tiene que explicar por qué.
    if _entorno_del_proxy(RUTA_COMPOSE).get("NETWORKS") == "1":
        assert "redes" in texto, texto


# ── La política de MinIO nunca se adjunta sin escribirla ───────────────────
# `mc admin policy create` sobrescribe la política si ya existe. Si no puede
# escribirla, el script no puede aceptar la que ya hubiera: podría tener
# permisos más amplios que el bucket de la aplicación.


def test_una_politica_que_no_se_puede_escribir_no_se_adjunta(tmp_path: Path) -> None:
    resultado, registro = _ejecutar_script_minio(tmp_path, MC_FALLA_POLICY_CREATE="1")

    assert resultado.returncode == 1, resultado.stdout + resultado.stderr
    assert "policy create" in resultado.stderr, resultado.stderr
    assert not any("policy attach" in linea for linea in _invocaciones(registro))


def test_la_politica_se_escribe_en_cada_corrida(tmp_path: Path) -> None:
    """Re-ejecutar es idempotente: la política se reescribe con nuestro contenido."""
    primera, registro_uno = _ejecutar_script_minio(tmp_path / "uno")
    segunda, registro_dos = _ejecutar_script_minio(tmp_path / "dos")

    assert primera.returncode == 0, primera.stderr
    assert segunda.returncode == 0, segunda.stderr
    for registro in (registro_uno, registro_dos):
        assert any("policy create" in linea for linea in _invocaciones(registro))
        assert not any("policy info" in linea for linea in _invocaciones(registro))


# ── La allowlist real del proxy del socket ─────────────────────────────────

RUTA_CHECK_PROXY = RAIZ / "scripts" / "check_socket_proxy.sh"


def _revisar_proxy(entorno: dict[str, str]) -> subprocess.CompletedProcess:
    lineas = "".join(f"{clave}={valor}\n" for clave, valor in entorno.items())
    return subprocess.run(  # noqa: S603
        ["/bin/sh", str(RUTA_CHECK_PROXY)],
        input=lineas,
        capture_output=True,
        text=True,
        timeout=10,
    )


def test_el_chequeo_del_proxy_acepta_la_allowlist_del_compose() -> None:
    resultado = _revisar_proxy(_entorno_del_proxy(RUTA_COMPOSE))

    assert resultado.returncode == 0, resultado.stdout
    assert "NETWORKS" in resultado.stdout, resultado.stdout


@pytest.mark.parametrize("api", ["POST", "ALLOW_START", "ALLOW_STOP", "ALLOW_RESTARTS", "EXEC", "SECRETS"])
def test_el_chequeo_del_proxy_rechaza_escritura_y_apis_sensibles(api: str) -> None:
    entorno = {**_entorno_del_proxy(RUTA_COMPOSE), api: "1"}

    resultado = _revisar_proxy(entorno)

    assert resultado.returncode == 1, resultado.stdout
    assert api in resultado.stdout, resultado.stdout


def test_el_chequeo_del_proxy_exige_la_api_de_contenedores() -> None:
    entorno = {**_entorno_del_proxy(RUTA_COMPOSE), "CONTAINERS": "0"}

    resultado = _revisar_proxy(entorno)

    assert resultado.returncode == 1, resultado.stdout
    assert "CONTAINERS" in resultado.stdout, resultado.stdout


def test_el_chequeo_del_proxy_rechaza_apis_que_no_conoce() -> None:
    """Es una lista blanca: una API nueva de la imagen no pasa por omisión."""
    entorno = {**_entorno_del_proxy(RUTA_COMPOSE), "API_FUTURA": "1"}

    resultado = _revisar_proxy(entorno)

    assert resultado.returncode == 1, resultado.stdout
    assert "API_FUTURA" in resultado.stdout, resultado.stdout


def test_el_chequeo_del_proxy_rechaza_claves_repetidas_con_valores_distintos() -> None:
    lineas = "".join(f"{c}={v}\n" for c, v in _entorno_del_proxy(RUTA_COMPOSE).items())
    lineas += "POST=1\n"  # el compose declara POST=0: ahora aparece dos veces

    resultado = subprocess.run(  # noqa: S603
        ["/bin/sh", str(RUTA_CHECK_PROXY)], input=lineas, capture_output=True, text=True, timeout=10
    )

    assert resultado.returncode == 1, resultado.stdout
    assert "POST aparece con valores distintos" in resultado.stdout, resultado.stdout


def test_el_chequeo_del_proxy_falla_sin_entrada() -> None:
    """Si `docker inspect` falla no llega nada: eso no es un proxy válido."""
    resultado = _revisar_proxy({})

    assert resultado.returncode == 1, resultado.stdout
    assert "no se recibió el entorno" in resultado.stdout, resultado.stdout
