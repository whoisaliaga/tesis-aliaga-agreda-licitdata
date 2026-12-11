#!/usr/bin/env python3
"""Renderiza el compose de producción y comprueba que cada servicio pueda operar.

Este chequeo existe porque el overlay de producción ya no inyecta el `.env`
completo en los contenedores: cada servicio declara lo que necesita. Un
servicio al que le falta una variable no falla al arrancar de forma visible,
sigue el `fail-closed` de la configuración y el contenedor entra en un bucle
de reinicio (la ingesta y el análisis quedan muertos sin avisar).

El script renderiza el compose de producción con valores de descarte y
comprueba, para cada servicio que valida la configuración, que la validación
del backend no devuelve errores. También comprueba que el overlay no publica
puertos de datos ni deja el socket de Docker en otro servicio.

El render es **hermético**: no hereda el entorno del shell ni el `.env` del
directorio del proyecto. Si los heredara, una `REDIS_URL` (u otra variable)
exportada en la shell satisfaría la interpolación de Compose y el chequeo
daría "todo válido" con un despliegue que en realidad no arranca.

Uso:  make check-prod-compose [ROOT=raíz-del-repo]
      cd backend && uv run python ../scripts/check_compose_configuracion.py [raíz-del-repo]

El script importa la validación del backend, así que necesita sus dependencias
(pydantic-settings): `python3` a secas falla con ModuleNotFoundError.

La raíz que se pase por argumento es la que se valida DE TODO: sus ficheros
compose, el backend cuya `errores_configuracion` juzga el compose renderizado
y el directorio de trabajo de `docker compose` (las rutas relativas de los
ficheros compose se resuelven contra esa raíz). Sin argumento, se valida el
repositorio donde vive el script.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType

RAIZ = Path(__file__).resolve().parent.parent
RUTA_COMPOSE_BASE = RAIZ / "docker-compose.yml"
RUTA_COMPOSE_PROD = RAIZ / "docker-compose.prod.yml"

# Valores de descarte: solo tienen que ser válidos para que la interpolated
# del compose no falle; la validación que importa es la del backend.
# Ninguna variable de la aplicación va aquí: si el compose la exige, el
# chequeo tiene que fallar, no tapar el hueco con un valor inventado.
VALORES_DESARTE = {
    "DOMAIN": "licitdata.example.com",
    "TLS_CERT_PATH": "/tmp/cert.pem",
    "TLS_KEY_PATH": "/tmp/key.pem",
    "POSTGRES_PASSWORD": "p" * 48,
    "JWT_SECRET": "j" * 48,
    "SECRETS_KEY": "k" * 48,
    "S3_ACCESS_KEY": "rootkey1234",
    "S3_SECRET_KEY": "s" * 48,
    "S3_APP_ACCESS_KEY": "appkey1234",
    "S3_APP_SECRET_KEY": "a" * 48,
    "DB_APP_USER": "licitdata_app",
    "DB_APP_PASSWORD": "d" * 48,
    "DB_EXPORTER_USER": "licitdata_exporter",
    "DB_EXPORTER_PASSWORD": "e" * 48,
    "GF_SECURITY_ADMIN_USER": "admin",
    "GF_SECURITY_ADMIN_PASSWORD": "g" * 48,
    "STORAGE_BUCKET": "documentos-licitdata",
    "APP_PUBLIC_URL": "https://licitdata.example.com",
    "CORS_ALLOWED_ORIGINS": "https://licitdata.example.com",
    "ALLOWED_HOSTS": "licitdata.example.com,localhost,127.0.0.1,api,api-front,api-obs",
    "COOKIE_SECURE": "true",
    "EXPOSE_RESET_LINKS": "false",
    "ENVIRONMENT": "production",
    "MINIO_IMAGE": "ghcr.io/coollabsio/minio@sha256:69b55a1c1c5dc285ce04db96689f5b2102317fc77a50680a1874ca6efd1c87f9",
}

# Variables del entorno del proceso que `docker compose` necesita para
# funcionar. Todo lo demás queda fuera: heredar el shell entero haría que
# una variable exportada por el operador satisfaga una interpolación que en
# el servidor real no se cumple.
VARIABLES_DE_SISTEMA = (
    "PATH",
    "HOME",
    "DOCKER_HOST",
    "DOCKER_CONTEXT",
    "DOCKER_TLS_VERIFY",
)

# Servicios que validan la configuración antes de operar.
SERVICIOS_QUE_VALIDAN = ("api", "worker", "analisis-worker")

fallos: list[str] = []

# La configuración del backend es la que se valida. Se importa al inicio para
# que las funciones de este módulo puedan usarla sin depender de `main`.
sys.path.insert(0, str(RAIZ / "backend" / "src"))
from pydantic import AliasChoices, AliasPath
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

try:
    from licitdata.shared.config import Settings, errores_configuracion
except Exception as _exc_import:  # noqa: BLE001 - se informa y se corta
    Settings = None  # type: ignore[assignment,misc]
    errores_configuracion = None  # type: ignore[assignment]
    ERROR_DE_IMPORTACION = _exc_import
else:
    ERROR_DE_IMPORTACION = None


_DOC_SOLO_DECLARADO = """Configuración que lee únicamente lo que se le pasa como argumento.

`Settings` combina tres fuentes: los argumentos de construcción, el entorno
del shell y el archivo `.env`. Para el chequeo solo vale la primera: si se
leyera el entorno o el `.env`, una variable que el compose no declara
quedaría tapada y el chequeo daría un falso "todo válido".

Se usa una subclase que deja la fuente de entorno fuera en vez de tocar
`os.environ`: mutar el entorno del proceso es una carrera si algo más lo
lee al mismo tiempo.
"""


def _fuente_solo_init(
    cls: type[BaseSettings],
    settings_cls: type[BaseSettings],
    init_settings: PydanticBaseSettingsSource,
    env_settings: PydanticBaseSettingsSource,
    dotenv_settings: PydanticBaseSettingsSource,
    file_secret_settings: PydanticBaseSettingsSource,
) -> tuple[PydanticBaseSettingsSource, ...]:
    """Deja la fuente de entorno y de `.env` fuera: solo valen los argumentos."""
    return (init_settings,)


def _crear_solo_declarado(base: type[BaseSettings]) -> type[BaseSettings]:
    """Crea la subclase "solo lo declarado" sobre un `Settings` concreto.

    Se construye con `type()` porque la clase tiene que poder nacerse sobre
    cualquier `Settings`: el del repositorio del script o el de otra raíz que
    el operador pase por argumento.
    """
    return type(
        "_SoloDeclarado",
        (base,),
        {
            "__doc__": _DOC_SOLO_DECLARADO,
            "__module__": __name__,
            "model_config": SettingsConfigDict(env_file=None, extra="ignore"),
            "settings_customise_sources": classmethod(_fuente_solo_init),
        },
    )


class _Backend:
    """El backend que juzga el compose renderizado.

    `settings` es la clase `Settings` del backend, `errores_configuracion` su
    validador y `solo_declarado` la subclase que lee únicamente lo que
    declara el compose.
    """

    def __init__(
        self,
        raiz: Path,
        settings: type[BaseSettings],
        errores: object,
        solo_declarado: type[BaseSettings],
    ) -> None:
        self.raiz = raiz
        self.settings = settings
        self.errores_configuracion = errores
        self.solo_declarado = solo_declarado


def _cargar_modulo_por_ruta(
    ruta: Path,
    nombre: str,
    raiz_backend: Path | None = None,
) -> ModuleType:
    """Carga un módulo de Python desde su fichero, sin tocar el `sys.path`.

    El módulo se registra en `sys.modules` con un nombre propio (derivado de
    la ruta) para que no pise al `licitdata` del repositorio del script: el
    backend de otra raíz y el de aquí son dos módulos distintos.
    """
    if nombre in sys.modules:
        return sys.modules[nombre]
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    if spec is None or spec.loader is None:
        raise ImportError(f"no se pudo cargar el módulo de configuración desde {ruta}")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    inserted = False
    try:
        if raiz_backend is not None and str(raiz_backend) not in sys.path:
            # Solo mientras se ejecuta el módulo: un `import` absoluto del
            # propio paquete (`from licitdata.shared.x import y`) tiene que
            # resolverse contra la raíz que se está validando.
            sys.path.insert(0, str(raiz_backend))
            inserted = True
        spec.loader.exec_module(modulo)
    except BaseException:
        sys.modules.pop(nombre, None)
        raise
    finally:
        if inserted:
            with contextlib.suppress(ValueError):
                sys.path.remove(str(raiz_backend))
    return modulo


def _cargar_backend_de_raiz(raiz: Path) -> _Backend:
    """Carga el backend de otra raíz por ruta, sin usar el `sys.path` global.

    Importar el backend con `import licitdata.shared.config` traería el del
    repositorio del script: el `sys.path` del proceso es del script, no de la
    raíz que se pidió. Por eso el módulo se carga desde su fichero.
    """
    ruta = raiz / "backend" / "src" / "licitdata" / "shared" / "config.py"
    if not ruta.is_file():
        raise FileNotFoundError(
            f"no se encontró la configuración del backend en {ruta}"
        )
    nombre = "licitdata_shared_config_" + hashlib.sha256(
        str(ruta).encode("utf-8")
    ).hexdigest()[:12]
    modulo = _cargar_modulo_por_ruta(
        ruta, nombre, raiz_backend=raiz / "backend" / "src"
    )
    settings = getattr(modulo, "Settings", None)
    errores = getattr(modulo, "errores_configuracion", None)
    if settings is None or errores is None:
        raise ImportError(
            f"la configuración de {ruta} no expone Settings ni errores_configuracion"
        )
    return _Backend(raiz, settings, errores, _crear_solo_declarado(settings))


if Settings is not None and errores_configuracion is not None:
    _SoloDeclarado = _crear_solo_declarado(Settings)  # type: ignore[assignment]
    _BACKEND_POR_DEFECTO = _Backend(RAIZ, Settings, errores_configuracion, _SoloDeclarado)
else:  # pragma: no cover - la importación ya falló antes
    _SoloDeclarado = None  # type: ignore[assignment]
    _BACKEND_POR_DEFECTO = None  # type: ignore[assignment]


def _backend_para(raiz: Path) -> _Backend:
    """Devuelve el backend que corresponde a la raíz que se está validando."""
    if raiz == RAIZ:
        if _BACKEND_POR_DEFECTO is None:
            raise RuntimeError(
                f"no se pudo importar la configuración del backend: {ERROR_DE_IMPORTACION}"
            )
        return _BACKEND_POR_DEFECTO
    return _cargar_backend_de_raiz(raiz)


def entorno_hermetico() -> dict[str, str]:
    """Construye el entorno del subprocess: nada de la aplicación del operador.

    Solo viajan las variables que `docker compose` necesita para funcionar
    (PATH, HOME, la configuración del contexto de Docker y las `XDG_*`) más
    los valores de descarte del propio chequeo. Ninguna variable de la
    aplicación: si el compose exige una, el render tiene que fallar.
    """
    entorno: dict[str, str] = {}
    for clave in VARIABLES_DE_SISTEMA:
        valor = os.environ.get(clave)
        if valor:
            entorno[clave] = valor
    for clave, valor in os.environ.items():
        if clave.startswith("XDG_"):
            entorno[clave] = valor
    entorno.update(VALORES_DESARTE)
    return entorno


def render(
    compose_base: Path | None = None,
    compose_prod: Path | None = None,
    cwd: Path | None = None,
) -> dict:
    """Renderiza el compose de producción y devuelve su JSON.

    El `.env` del directorio del proyecto se ignora: se pasa un `--env-file`
    vacío para que la interpolación use solo el entorno del subprocess (los
    valores de descarte) y el `.env` real del servidor no tape nada.

    `cwd` es el directorio de trabajo de `docker compose`: las rutas
    relativas de los ficheros compose (contextos de build, volúmenes) se
    resuelven contra él, así que tiene que ser la raíz que se valida.
    """
    base = Path(compose_base) if compose_base is not None else RUTA_COMPOSE_BASE
    prod = Path(compose_prod) if compose_prod is not None else RUTA_COMPOSE_PROD
    directorio = Path(cwd) if cwd is not None else RAIZ
    with tempfile.TemporaryDirectory(prefix="check-compose-") as temporal:
        env_file = Path(temporal) / "env.descarte"
        env_file.write_text("", encoding="utf-8")
        proceso = subprocess.run(
            [
                "docker",
                "compose",
                "--env-file",
                str(env_file),
                "-f",
                str(base),
                "-f",
                str(prod),
                "config",
                "--format",
                "json",
            ],
            capture_output=True,
            text=True,
            env=entorno_hermetico(),
            cwd=str(directorio),
            check=False,
        )
    if proceso.returncode != 0:
        print("No se pudo renderizar el compose de producción:")
        print(proceso.stderr or proceso.stdout)
        sys.exit(1)
    return json.loads(proceso.stdout)


def _claves_de_alias(alias: object) -> list[str]:
    """Devuelve los nombres de variable de entorno de un alias de pydantic."""
    if isinstance(alias, str):
        return [alias]
    if isinstance(alias, AliasChoices):
        return [opcion for opcion in alias.choices if isinstance(opcion, str)]
    # Un `AliasPath` no es un nombre de variable de entorno: no se puede mapear.
    if isinstance(alias, AliasPath):
        return []
    return []


def mapa_campos(clase: type[BaseSettings] | None = None) -> dict[str, str]:
    """Mapea nombres de variable de entorno (en minúsculas) a campos de `Settings`.

    Incluye los alias de cada campo: hoy `Settings` no tiene ninguno, pero un
    campo con alias se declarado en el compose con ese nombre tiene que
    seguir llegando a su campo.
    """
    destino = clase if clase is not None else Settings
    if destino is None:  # pragma: no cover - la importación ya falló antes
        return {}
    mapa: dict[str, str] = {}
    for nombre, campo in destino.model_fields.items():
        mapa.setdefault(nombre.lower(), nombre)
        for alias in (campo.alias, campo.validation_alias):
            for clave in _claves_de_alias(alias):
                mapa.setdefault(clave.lower(), nombre)
    return mapa


def variables_desconocidas(
    entorno: dict[str, object],
    clase: type[BaseSettings] | None = None,
) -> list[str]:
    """Devuelve las claves del entorno que no corresponden a ningún campo.

    No es un error: el compose declara variables que no son de `Settings`
    (por ejemplo `POSTGRES_PASSWORD`, que es del servicio de base de datos).
    Se listan para que no se pierdan en silencio.
    """
    mapa = mapa_campos(clase)
    return sorted(
        clave
        for clave in entorno
        if str(clave).lower() not in mapa
    )


def configuracion_declarada(
    entorno: dict[str, object],
    backend: _Backend | None = None,
) -> "BaseSettings":
    """Construye la configuración tal cual la declara el compose.

    El chequeo tiene que ver solo lo que el compose declara: ni el `.env` del
    repositorio ni el entorno del shell, que taparían una variable ausente.

    `backend` permite que la configuración se construya con la clase del
    backend de la raíz que se está validando (por defecto, el del script).
    """
    activo = backend if backend is not None else _BACKEND_POR_DEFECTO
    if activo is None:  # pragma: no cover - la importación ya falló antes
        raise RuntimeError(
            f"no se pudo importar la configuración del backend: {ERROR_DE_IMPORTACION}"
        )
    mapa = mapa_campos(activo.settings)
    valores: dict[str, object] = {}
    for clave, valor in entorno.items():
        campo = mapa.get(str(clave).lower())
        if campo:
            valores[campo] = valor
    return activo.solo_declarado(**valores)


def main(ruta_raiz: str | None = None) -> int:
    fallos.clear()
    if ruta_raiz:
        raiz = Path(ruta_raiz).expanduser()
        try:
            raiz = raiz.resolve()
        except OSError as exc:  # pragma: no cover - rutas raramente inválidas
            print(f"No se pudo resolver la raíz {ruta_raiz}: {exc}")
            return 1
    else:
        raiz = RAIZ

    try:
        backend = _backend_para(raiz)
    except Exception as exc:  # noqa: BLE001 - se informa y se corta
        print(f"No se pudo preparar el chequeo de {raiz}: {exc}")
        return 1

    base = raiz / "docker-compose.yml"
    prod = raiz / "docker-compose.prod.yml"
    faltan = [ruta for ruta in (base, prod) if not ruta.is_file()]
    if faltan:
        print(f"No se encontraron los ficheros compose en {raiz}:")
        for ruta in faltan:
            print(f"  - {ruta}")
        return 1

    config = render(compose_base=base, compose_prod=prod, cwd=raiz)
    servicios = config.get("services", {})

    for nombre in SERVICIOS_QUE_VALIDAN:
        servicio = servicios.get(nombre)
        if servicio is None:
            fallos.append(f"{nombre}: no está en el compose de producción")
            continue
        entorno = servicio.get("environment") or {}
        errores = backend.errores_configuracion(  # type: ignore[operator]
            configuracion_declarada(entorno, backend)
        )
        if errores:
            fallos.append(
                f"{nombre}: la configuración no pasa la validación de producción: "
                + "; ".join(errores)
            )
        else:
            print(f"  OK   {nombre}: la configuración es válida para producción")
        desconocidas = variables_desconocidas(entorno, backend.settings)
        if desconocidas:
            print(
                f"  INFO {nombre}: variables del compose que no son campos de "
                f"la configuración: {', '.join(desconocidas)}"
            )

    # En producción solo el frontend queda publicado.
    for nombre, servicio in servicios.items():
        puertos = servicio.get("ports") or []
        if puertos and nombre != "web":
            fallos.append(f"{nombre}: publica puertos en producción: {puertos}")

    # El socket de Docker solo lo monta el proxy de solo lectura.
    for nombre, servicio in servicios.items():
        for volumen in servicio.get("volumes") or []:
            origen = volumen if isinstance(volumen, str) else str(volumen.get("source", ""))
            if "docker.sock" in origen and nombre != "socket-proxy":
                fallos.append(f"{nombre}: monta el socket de Docker")

    if fallos:
        print("\nERRORES:")
        for fallo in fallos:
            print(f"  - {fallo}")
        return 1
    print(
        "\nEl compose de producción es coherente con la configuración del "
        "backend: todo válido."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else None))
