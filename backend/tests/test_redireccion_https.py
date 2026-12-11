"""Pruebas de la redirección a HTTPS y de la ruta /.well-known/.

En producción el puerto 80 solo redirige: nada que lleve credenciales puede
seguir entrando en claro. El except se evalúa sobre ``$uri`` (la URI
normalizada) y no sobre ``$request_uri`` (la URI cruda): con la cruda una
ruta como ``/health/../api/v1/...`` esquivaba la redirección y llegaba a la
API por HTTP.

Estas pruebas fijan esa diferencia y la respuesta de ``/.well-known/`` en los
dos puertos, que es donde puede aparecer un desafío de certificado.
"""

from __future__ import annotations

import pathlib

import pytest

yaml = pytest.importorskip("yaml", reason="PyYAML hace falta para leer el compose")

RAIZ = pathlib.Path(__file__).resolve().parents[2]
COMPOSE_PROD = RAIZ / "docker-compose.prod.yml"
NGINX_DEV = RAIZ / "frontend" / "nginx.conf"

# En el archivo del compose los signos de dólar van escapados ($$) porque
# Compose los interpola; el regex del except también lleva el \$ del anchor.
EXCEPTO_ESPERADO = r'"^/(health$$|\.well-known/)"'


class _CargarCompose(yaml.SafeLoader):
    """Lee el compose sin fallar por las etiquetas propias de Compose.

    El archivo usa ``!reset`` (una etiqueta de Compose, no de YAML) para
    vaciar una lista de la base. No hace falta su valor: solo se leen los
    bloques de configuración de Nginx.
    """


_CargarCompose.add_multi_constructor("!", lambda loader, tag, node: None)


def _config_compose(nombre: str) -> str:
    datos = yaml.load(COMPOSE_PROD.read_text(encoding="utf-8"), Loader=_CargarCompose)
    return datos["configs"][nombre]["content"]


def _sin_comentarios(contenido: str) -> str:
    """Saca las líneas de comentario: explican, pero no son configuración."""
    return "\n".join(linea for linea in contenido.splitlines() if not linea.strip().startswith("#"))


def test_redireccion_usa_la_uri_normalizada() -> None:
    """El except se aplica sobre $uri, no sobre la URI cruda."""
    configuracion = _sin_comentarios(_config_compose("redireccion_https"))
    assert "$$uri" in configuracion
    assert "$$request_uri" not in configuracion


def test_redireccion_exceptua_solo_el_salud_y_el_desafio() -> None:
    """Solo /health y /.well-known/ quedan sin redirigir."""
    configuracion = _sin_comentarios(_config_compose("redireccion_https"))
    assert EXCEPTO_ESPERADO in configuracion


def test_la_redireccion_devuelve_https() -> None:
    configuracion = _sin_comentarios(_config_compose("redireccion_https"))
    assert "return 301 https://" in configuracion


def test_el_desafio_acme_no_devuelve_el_index_de_la_spa_en_tls() -> None:
    """En HTTPS, /.well-known/ responde 404 si no está el archivo del token."""
    contenido = _config_compose("nginx_tls")
    bloque = contenido.split("location /.well-known/", 1)[1].split("}", 1)[0]
    assert "=404" in bloque


def test_el_desafio_acme_no_devuelve_el_index_de_la_spa_en_el_puerto_80() -> None:
    """En el puerto 80, /.well-known/ responde 404 y no el index.html."""
    contenido = NGINX_DEV.read_text(encoding="utf-8")
    bloque = contenido.split("location /.well-known/", 1)[1].split("}", 1)[0]
    assert "=404" in bloque
