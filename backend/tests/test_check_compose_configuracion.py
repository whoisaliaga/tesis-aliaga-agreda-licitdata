"""Pruebas del chequeo del compose de producción.

El chequeo (`scripts/check_compose_configuracion.py`) es la barrera que impide
desplegar un servicio al que le falta una variable obligatoria: el contenedor
arranca, la validación de configuración lo rechaza y entra en un bucle de
reinicio (la ingesta y el análisis quedan muertos sin avisar).

Dos cosas tienen que cumplirse:

1. El compose declara `REDIS_URL` en todos los servicios que validan la
   configuración, con un valor por defecto válido: el `redis` del propio stack.
   Sin ella el límite de regeneraciones quedaría por proceso.
2. El chequeo evalúa **solo** lo que declara el compose. Si leyera el `.env`
   del operador o el entorno del shell, una variable ausente quedaría tapada
   y el chequeo daría un falso "todo válido".

Las aserciones se hacen sobre el entorno PARSEADO (YAML con PyYAML o el JSON
que produce `docker compose config`), nunca sobre el texto: una búsqueda de
`REDIS_URL` en el bloque de un servicio pasa aunque la variable esté en un
comentario o en un campo YAML que no es el entorno.
"""

from __future__ import annotations

import importlib.util
import os
import re
import shutil
from pathlib import Path

import pytest
import yaml
from pydantic import Field

RAIZ = Path(__file__).resolve().parents[2]
RUTA_CHEQUEO = RAIZ / "scripts" / "check_compose_configuracion.py"
RUTA_COMPOSE = RAIZ / "docker-compose.yml"
RUTA_COMPOSE_PROD = RAIZ / "docker-compose.prod.yml"
SERVICIOS = ("api", "worker", "analisis-worker")


def _cargar_chequeo():
    spec = importlib.util.spec_from_file_location("check_compose_configuracion", RUTA_CHEQUEO)
    assert spec is not None and spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


chequeo = _cargar_chequeo()


class _CargadorConTagsIgnorados(yaml.SafeLoader):
    """Cargador que ignora los tags de Compose (`!reset`, `!override`)."""


_CargadorConTagsIgnorados.add_multi_constructor(
    "!", lambda loader, suffix, node: None
)


def _parsear(ruta: Path) -> dict:
    """Parsea un compose con PyYAML, ignorando los tags propios de Compose."""
    texto = ruta.read_text(encoding="utf-8")
    return yaml.load(texto, Loader=_CargadorConTagsIgnorados)  # noqa: S506


# Un entorno de servicio completo y seguro, salvo REDIS_URL, que es lo que se
# quiere probar.
ENTORNO_SIN_REDIS: dict[str, str] = {
    "ENVIRONMENT": "production",
    "EXIGIR_SECRETOS": "true",
    "JWT_SECRET": "j" * 48,
    "SECRETS_KEY": "k" * 48,
    "COOKIE_SECURE": "true",
    "APP_PUBLIC_URL": "https://licitdata.example.com",
    "ALLOWED_HOSTS": "licitdata.example.com",
    "S3_ACCESS_KEY": "appkey1234",
    "S3_SECRET_KEY": "s" * 48,
}


def _valor_redis(servicio: dict) -> str:
    """Devuelve el valor de REDIS_URL declarado por un servicio, ya parseado."""
    entorno = servicio.get("environment") or {}
    assert "REDIS_URL" in entorno, "el servicio no declara REDIS_URL"
    return str(entorno["REDIS_URL"])


@pytest.mark.parametrize("servicio", SERVICIOS)
def test_el_compose_base_declara_redis_con_valor(servicio):
    """El compose base declara REDIS_URL y no lo deja vacío."""
    datos = _parsear(RUTA_COMPOSE)

    valor = _valor_redis(datos["services"][servicio])

    assert valor.strip(), f"{servicio} declara REDIS_URL vacío en el compose base"


@pytest.mark.parametrize("servicio", SERVICIOS)
def test_el_compose_de_produccion_declara_redis_sin_exigirla(servicio):
    """Producción declara REDIS_URL y no la vuelve obligatoria para el operador.

    El servicio `redis` existe siempre en el compose y es alcanzable en la red
    interna: exigir la variable en el `.env` del operador impedía levantar el
    stack entero por una interpolación.
    """
    datos = _parsear(RUTA_COMPOSE_PROD)

    valor = _valor_redis(datos["services"][servicio])

    assert valor.strip(), f"{servicio} declara REDIS_URL vacío en producción"
    assert ":?" not in valor, (
        f"{servicio} exige REDIS_URL al operador: el stack no arranca sin ella"
    )


@pytest.mark.parametrize("servicio", SERVICIOS)
def test_los_servicios_dependen_del_servicio_redis(servicio):
    """La dependencia de Redis es explícita: si Redis cae, el servicio no arranca."""
    datos = _parsear(RUTA_COMPOSE)

    depende = (datos["services"][servicio].get("depends_on") or {}).get("redis")

    assert depende == {"condition": "service_healthy"}, (
        f"{servicio} no depende de redis: condition: service_healthy"
    )


def test_el_render_de_produccion_da_redis_a_los_tres_servicios():
    """El render JSON es lo que recibe el contenedor: ahí no puede faltar Redis."""
    config = chequeo.render()

    for servicio in SERVICIOS:
        entorno = config["services"][servicio]["environment"]
        assert str(entorno.get("REDIS_URL", "")).strip(), (
            f"{servicio} no recibe REDIS_URL en el compose renderizado"
        )


# ── Vigilancia y Telegram en el worker ────────────────────────────────────
# El worker lee VIGILANCIA_* y TELEGRAM_* al arrancar. Si el compose no las
# declara, el contenedor usa los defaults (todo apagado) aunque el operador
# las haya cargado en el `.env`: la vigilancia nunca envía y no falla nada.

VARIABLES_VIGILANCIA = (
    "VIGILANCIA_ENABLED",
    "VIGILANCIA_ZONA",
    "VIGILANCIA_HORA_INICIO",
    "VIGILANCIA_HORA_FIN",
    "VIGILANCIA_DIAS",
    "VIGILANCIA_INTERVALO_MINUTOS",
    "VIGILANCIA_MAX_SCREENINGS_DIA",
    "VIGILANCIA_LOTE",
    "VIGILANCIA_AREA_CODIGOS",
    "VIGILANCIA_KEYWORDS",
    "VIGILANCIA_MONTO_MINIMO",
    "VIGILANCIA_UMBRAL",
)

VARIABLES_TELEGRAM = (
    "TELEGRAM_ENABLED",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "TELEGRAM_MAX_INTENTOS",
)


@pytest.mark.parametrize(
    "ruta", [RUTA_COMPOSE, RUTA_COMPOSE_PROD], ids=["base", "produccion"]
)
@pytest.mark.parametrize("variable", VARIABLES_VIGILANCIA + VARIABLES_TELEGRAM)
def test_el_worker_declara_vigilancia_y_telegram(ruta, variable):
    """El worker recibe las variables de vigilancia y del canal de Telegram."""
    datos = _parsear(ruta)

    entorno = datos["services"]["worker"].get("environment") or {}

    assert variable in entorno, f"el worker no declara {variable} en {ruta.name}"


def test_el_chequeo_ignora_el_env_del_operador(tmp_path, monkeypatch):
    """El `.env` del repositorio no puede tapar una variable que falta."""
    (tmp_path / ".env").write_text(
        "REDIS_URL=redis://mentiroso:6379/0\n", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)

    settings = chequeo.configuracion_declarada(dict(ENTORNO_SIN_REDIS))

    assert settings.redis_url == ""
    errores = chequeo.errores_configuracion(settings)
    assert any("REDIS_URL" in error for error in errores), errores


def test_el_chequeo_ignora_el_entorno_del_shell(monkeypatch):
    """Una variable exportada en la shell tampoco puede tapar el hueco."""
    monkeypatch.setenv("REDIS_URL", "redis://mentiroso:6379/0")

    settings = chequeo.configuracion_declarada(dict(ENTORNO_SIN_REDIS))

    assert settings.redis_url == ""
    errores = chequeo.errores_configuracion(settings)
    assert any("REDIS_URL" in error for error in errores), errores


def test_el_chequeo_acepta_un_servicio_con_redis():
    """Con REDIS_URL declarada, la misma configuración pasa la validación."""
    settings = chequeo.configuracion_declarada(
        {**ENTORNO_SIN_REDIS, "REDIS_URL": "redis://redis:6379/0"}
    )

    assert settings.redis_url == "redis://redis:6379/0"
    assert chequeo.errores_configuracion(settings) == []


def test_el_chequeo_no_altera_el_entorno_del_shell(monkeypatch):
    """El chequeo no puede mutar el entorno del proceso.

    Retirar las variables mientras se construye la configuración y volver a
    ponerlas es una carrera: otro hilo que lea el entorno en ese instante ve
    un proceso sin `REDIS_URL`. El chequeo tiene que ser un lector.

    La observación es durante la construcción, no al final: una implementación
    que restaura el entorno en un `finally` deja el proceso igual al terminar
    y aun así tiene la carrera.
    """
    monkeypatch.setenv("REDIS_URL", "redis://mentiroso:6379/0")
    observado: list[str] = []

    pop_original = os.environ.pop

    def pop_espia(clave, *args, **kwargs):
        observado.append(clave)
        return pop_original(clave, *args, **kwargs)

    monkeypatch.setattr(os.environ, "pop", pop_espia)

    chequeo.configuracion_declarada(dict(ENTORNO_SIN_REDIS))

    assert observado == [], f"el chequeo retiró variables del entorno: {observado}"


def test_el_chequeo_no_lee_el_env_durante_la_construccion(monkeypatch):
    """La fuente de entorno queda fuera: solo valen los argumentos."""
    monkeypatch.setenv("REDIS_URL", "redis://mentiroso:6379/0")

    settings = chequeo.configuracion_declarada(dict(ENTORNO_SIN_REDIS))

    assert settings.redis_url == ""


def test_el_render_es_hermetico(tmp_path, monkeypatch):
    """El render no hereda el shell: si el `.env` no la tiene, el render falla.

    Con `${REDIS_URL:?...}` en producción, una `REDIS_URL` exportada en la
    shell satisfaría la interpolación y el chequeo daría "todo válido" con un
    despliegue que en realidad no arranca.
    """
    monkeypatch.setenv("REDIS_URL", "redis://mentiroso:6379/0")

    prod = tmp_path / "docker-compose.prod.yml"
    texto = RUTA_COMPOSE_PROD.read_text(encoding="utf-8")
    prod.write_text(
        texto.replace(
            "${REDIS_URL:-redis://redis:6379/0}",
            "${REDIS_URL:?REDIS_URL falta}",
        ),
        encoding="utf-8",
    )

    with pytest.raises(SystemExit) as excepcion:
        chequeo.render(compose_base=RUTA_COMPOSE, compose_prod=prod)

    assert excepcion.value.code == 1


def test_la_configuracion_del_chequeo_es_de_la_misma_familia():
    """La configuración evaluada es la del backend, no una copia."""
    assert issubclass(chequeo._SoloDeclarado, chequeo.Settings)


def test_las_variables_que_no_son_campos_se_listan():
    """Lo que el compose declara y `Settings` no conoce se informa, no se pierde."""
    desconocidas = chequeo.variables_desconocidas(
        {"POSTGRES_PASSWORD": "secreto", "REDIS_URL": "redis://redis:6379/0"}
    )

    assert "POSTGRES_PASSWORD" in desconocidas
    assert "REDIS_URL" not in desconocidas


def test_el_informe_de_las_variables_desconocidas_no_falla_el_chequeo(monkeypatch, capsys):
    """Una variable desconocida es información, no un error de despliegue."""

    def render_falso(*_args, **_kwargs):
        return {
            "services": {
                servicio: {
                    "environment": {
                        **ENTORNO_SIN_REDIS,
                        "REDIS_URL": "redis://redis:6379/0",
                        "POSTGRES_PASSWORD": "secreto",
                    }
                }
                for servicio in SERVICIOS
            }
        }

    monkeypatch.setattr(chequeo, "render", render_falso)

    codigo = chequeo.main()

    salida = capsys.readouterr().out
    assert codigo == 0, salida
    assert "POSTGRES_PASSWORD" in salida, salida


# ── El argumento de raíz ──────────────────────────────────────────────────
# El chequeo puede recibir la raíz del repositorio que hay que validar. Todo
# lo que hace tiene que ir contra ESA raíz: sus ficheros compose, el backend
# cuya validación juzga el compose renderizado y el directorio de trabajo de
# `docker compose`. Si una de esas tres cosas se queda en el repositorio del
# script, el chequeo da un "todo válido" de un despliegue que no se validó.


def _construir_raiz_alternativa(tmp_path: Path) -> Path:
    """Crea una raíz alternativa con sus propios compose y su propio backend."""
    raiz = tmp_path / "raiz-alternativa"
    (raiz / "backend" / "src" / "licitdata" / "shared").mkdir(parents=True)
    shutil.copyfile(RUTA_COMPOSE, raiz / "docker-compose.yml")
    shutil.copyfile(RUTA_COMPOSE_PROD, raiz / "docker-compose.prod.yml")
    shutil.copyfile(
        RAIZ / "backend" / "src" / "licitdata" / "shared" / "config.py",
        raiz / "backend" / "src" / "licitdata" / "shared" / "config.py",
    )
    return raiz


def _inyectar_error_exclusivo(raiz: Path) -> None:
    """El backend de la raíz alternativa exige algo que el del repo no exige."""
    config = raiz / "backend" / "src" / "licitdata" / "shared" / "config.py"
    texto = config.read_text(encoding="utf-8")
    ancla = "    if not settings.redis_url.strip():"
    assert ancla in texto, "el backend de ejemplo no tiene la regla esperada"
    texto = texto.replace(
        ancla,
        '    if (settings.environment.strip().lower() == "production"\n'
        '            and settings.app_public_url.endswith("otro")):\n'
        '        errores.append("CONFIG_EXCLUSIVA_DE_LA_RAIZ_ALTERNATIVA")\n'
        + ancla,
        1,
    )
    config.write_text(texto, encoding="utf-8")


def _fijar_url_publica(raiz: Path) -> None:
    """Deja la URL pública de la raíz alternativa con un valor reconocible."""
    prod = raiz / "docker-compose.prod.yml"
    texto = prod.read_text(encoding="utf-8")
    texto = re.sub(
        r'APP_PUBLIC_URL: "\$\{APP_PUBLIC_URL:\?[^"]*\}"',
        'APP_PUBLIC_URL: "https://otro"',
        texto,
    )
    prod.write_text(texto, encoding="utf-8")


def _quitar_redis(raiz: Path) -> None:
    """Deja los compose de la raíz alternativa sin declarar REDIS_URL."""
    for nombre in ("docker-compose.yml", "docker-compose.prod.yml"):
        ruta = raiz / nombre
        lineas = [
            linea
            for linea in ruta.read_text(encoding="utf-8").splitlines(keepends=True)
            if not linea.strip().startswith("REDIS_URL:")
        ]
        ruta.write_text("".join(lineas), encoding="utf-8")


def test_el_argumento_de_raiz_valida_el_backend_de_esa_raiz(tmp_path, capsys):
    """El backend que juzga el compose es el de la raíz pedida.

    El backend del repositorio del script es otro: valida cosas distintas.
    Si se usara el equivocado, una raíz con un error de configuración propio
    pasaría el chequeo como "todo válido".
    """
    raiz = _construir_raiz_alternativa(tmp_path)
    _inyectar_error_exclusivo(raiz)
    _fijar_url_publica(raiz)

    codigo = chequeo.main(str(raiz))

    salida = capsys.readouterr().out
    assert codigo == 1, salida
    assert "CONFIG_EXCLUSIVA_DE_LA_RAIZ_ALTERNATIVA" in salida, salida
    for servicio in SERVICIOS:
        assert (
            f"{servicio}: la configuración no pasa la validación de producción"
            in salida
        ), salida


def test_el_argumento_de_raiz_usa_el_compose_de_esa_raiz(tmp_path, capsys, monkeypatch):
    """El compose renderizado es el de la raíz pedida y se renderiza en ella.

    Los compose de la raíz alternativa no declaran `REDIS_URL`: si se
    renderizara el compose del repositorio del script, el chequeo daría
    "todo válido". El directorio de trabajo es el de esa raíz: las rutas
    relativas de los ficheros compose se resuelven contra ella.
    """
    raiz = _construir_raiz_alternativa(tmp_path)
    _quitar_redis(raiz)

    llamadas: list[dict] = []
    render_original = chequeo.render

    def render_espia(*args, **kwargs):
        llamadas.append(kwargs)
        return render_original(*args, **kwargs)

    monkeypatch.setattr(chequeo, "render", render_espia)

    codigo = chequeo.main(str(raiz))

    salida = capsys.readouterr().out
    assert codigo == 1, salida
    assert "REDIS_URL está vacío" in salida, salida
    assert salida.count("REDIS_URL está vacío") == len(SERVICIOS), salida
    assert llamadas, "main() no renderizó ningún compose"
    assert llamadas[0].get("cwd") == raiz, llamadas


def test_el_render_de_produccion_conserva_la_dependencia_de_redis():
    """El camino real de despliegue es el overlay fusionado: ahí manda.

    El compose base declara la dependencia, pero lo que llega al contenedor
    es el JSON renderizado. Si ahí se perdiera el `depends_on` de Redis, los
    servicios arrancarían sin esperar a que Redis esté sano.
    """
    config = chequeo.render()

    for servicio in SERVICIOS:
        depende = (config["services"][servicio].get("depends_on") or {}).get("redis")

        assert depende is not None, f"{servicio} no depende de redis en el render"
        assert depende.get("condition") == "service_healthy", depende
        assert depende.get("required", True) is True, depende


def test_sin_argumento_se_valida_el_propio_repositorio(capsys, monkeypatch):
    """Sin argumento, el compose y el backend son los del repositorio del script."""
    llamadas: list[dict] = []
    render_original = chequeo.render

    def render_espia(*args, **kwargs):
        llamadas.append(kwargs)
        return render_original(*args, **kwargs)

    monkeypatch.setattr(chequeo, "render", render_espia)

    codigo = chequeo.main()

    salida = capsys.readouterr().out
    assert codigo == 0, salida
    assert llamadas, "main() no renderizó ningún compose"
    assert llamadas[0].get("compose_base") == chequeo.RUTA_COMPOSE_BASE, llamadas
    assert llamadas[0].get("compose_prod") == chequeo.RUTA_COMPOSE_PROD, llamadas
    assert llamadas[0].get("cwd") == RAIZ, llamadas
    # Y el backend es el del propio repositorio: la configuración que se
    # evalúa es de su familia, no de otra raíz.
    assert isinstance(chequeo.configuracion_declarada({}), chequeo._SoloDeclarado)
    assert issubclass(chequeo._SoloDeclarado, chequeo.Settings)


def test_el_mapa_de_campos_incluye_los_alias():
    """Un campo con alias se puede mapear por ese alias, no solo por su nombre."""

    class _ConAlias(chequeo.Settings):
        redis_alias_url: str = Field(default="", alias="REDIS_CUSTOM_NAME")

    mapa = chequeo.mapa_campos(_ConAlias)

    assert mapa.get("redis_alias_url") == "redis_alias_url"
    assert mapa.get("redis_custom_name") == "redis_alias_url"
