"""La cuota de regeneraciones contra Redis real: el script Lua decide.

El camino Redis es el que corre en producción y el único que reparte el cupo
entre réplicas. Sin ejercitarlo, una edición del script (un `PEXPIRE` que
desaparece, un TTL que no se renueva, un `ZCARD` que corre fuera de la
ventana) pasaría la suite en verde mientras el cupo deja de expirar o de ser
atómico.

Estas pruebas necesitan un Redis alcanzable: si no lo hay, se omiten.
"""
import os
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import pytest
import redis

from licitdata.shared import ratelimit
from licitdata.shared.ratelimit import CuotaLlamadas

URL = os.getenv("LICITDATA_TEST_REDIS_URL")


def _redis_alcanzable() -> bool:
    if not URL:
        return False
    parsed = urlparse(URL)
    try:
        with socket.create_connection(
            (parsed.hostname or "localhost", parsed.port or 6379), 1
        ):
            return True
    except OSError:
        return False


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not _redis_alcanzable(), reason="sin Redis"),
]


@pytest.fixture
def cliente(monkeypatch) -> redis.Redis:
    """Cliente propio: la cuota usa este Redis, no el de la aplicación."""
    conexion = redis.Redis.from_url(URL, decode_responses=True)
    monkeypatch.setattr(ratelimit, "get_redis", lambda: conexion)
    return conexion


@pytest.fixture
def cuota() -> CuotaLlamadas:
    instancia = CuotaLlamadas("prueba_redis", maximo=3, window_seconds=60)
    instancia.reiniciar()
    yield instancia
    instancia.reiniciar()


def test_la_cuota_con_redis_es_atomica(cuota: CuotaLlamadas):
    """Ninguna ráfaga concurrente se salta el cupo."""
    with ThreadPoolExecutor(max_workers=16) as pool:
        resultados = list(pool.map(lambda _: cuota.consumir("ana"), range(30)))

    assert sum(1 for resultado in resultados if resultado.permitido) == 3


def test_la_cuota_con_redis_rechaza_con_espera(cuota: CuotaLlamadas):
    """El cupo es 3 (el de la fixture): la cuarta consumption se rechaza."""
    assert cuota.consumir("ana").permitido is True
    assert cuota.consumir("ana").permitido is True
    assert cuota.consumir("ana").permitido is True

    cuarta = cuota.consumir("ana")

    assert cuarta.permitido is False
    assert cuarta.espera_s > 0


def test_la_cuota_con_redis_siempre_deja_caducidad(
    cuota: CuotaLlamadas, cliente: redis.Redis
):
    """Una clave sin TTL dejaría el cupo bloqueado para siempre."""
    clave = "quota:prueba_redis:ana"

    cuota.consumir("ana")

    assert cliente.ttl(clave) > 0


def test_la_cuota_con_redis_repara_una_clave_sin_caducidad(
    cuota: CuotaLlamadas, cliente: redis.Redis
):
    """Una clave heredada sin TTL se repara en el siguiente consumo."""
    clave = "quota:prueba_redis:ana"
    cliente.zadd(clave, {"miembro": 1})
    assert cliente.ttl(clave) == -1

    cuota.consumir("ana")

    assert cliente.ttl(clave) > 0


def test_la_cuota_con_redis_repara_una_clave_del_formato_anterior(
    cuota: CuotaLlamadas, cliente: redis.Redis
):
    """Las claves del contador simple (INCR) no bloquean la cuota.

    El despliegue actual usa un contador de ventana deslizante: si quedaran
    claves del formato anterior, la operación fallaría por tipo de clave.
    """
    clave = "quota:prueba_redis:ana"
    cliente.set(clave, "3")

    assert cuota.consumir("ana").permitido is True


def test_devolver_libera_la_unidad_en_redis(cuota: CuotaLlamadas):
    """Si el trabajo no se hizo, la unidad vuelve al cupo."""
    assert cuota.consumir("ana").permitido is True
    cuota.devolver("ana")

    assert cuota.consumir("ana").permitido is True


def test_el_reembolso_devuelve_una_unidad_por_consumo(
    cuota: CuotaLlamadas, cliente: redis.Redis
):
    """Cada devolución descuenta una unidad, aunque la clave sea la misma.

    Con un solo identificador por clave, dos peticiones concurrentes del mismo
    usuario se pisaban: la que sí hizo trabajo quedaba cobrada y la que no lo
    hizo conservaba el cargo.
    """
    clave = "quota:prueba_redis:ana"

    assert cuota.consumir("ana").permitido is True
    assert cuota.consumir("ana").permitido is True
    assert cliente.zcard(clave) == 2

    cuota.devolver("ana")
    assert cliente.zcard(clave) == 1

    cuota.devolver("ana")
    assert cliente.zcard(clave) == 0


def test_un_reembolso_de_mas_no_toca_entradas_ajenas(
    cuota: CuotaLlamadas, cliente: redis.Redis
):
    """Devolver de más no borra nada: no hay otra unidad que devolver."""
    assert cuota.consumir("ana").permitido is True
    assert cuota.consumir("bruno").permitido is True

    cuota.devolver("ana")
    cuota.devolver("ana")

    assert cliente.zcard("quota:prueba_redis:ana") == 0
    assert cliente.zcard("quota:prueba_redis:bruno") == 1


def test_el_rechazo_cuenta_pero_no_se_reembolsa(cliente: redis.Redis):
    """El rechazo cuenta en la ventana, pero no se puede reembolsar.

    Los intentos rechazados cuentan a propósito (reintentar no reinicia la
    ventana), pero su identificador no puede ser el que un reembolso quite:
    el reembolso tiene que devolver el trabajo que sí se hizo.
    """
    cuota = CuotaLlamadas("prueba_redis_rechazo", maximo=2, window_seconds=60)
    cuota.reiniciar()
    clave = "quota:prueba_redis_rechazo:ana"
    try:
        assert cuota.consumir("ana").permitido is True
        time.sleep(0.01)
        assert cuota.consumir("ana").permitido is True
        time.sleep(0.01)
        assert cuota.consumir("ana").permitido is False
        assert cliente.zcard(clave) == 3

        miembros = dict(cliente.zrange(clave, 0, -1, withscores=True))
        rechazado = max(miembros, key=lambda miembro: miembros[miembro])

        cuota.devolver("ana")

        assert cliente.zcard(clave) == 2
        restantes = dict(cliente.zrange(clave, 0, -1, withscores=True))
        # El miembro del rechazo sigue dentro: se quitó un intento permitido.
        assert rechazado in restantes
        assert len(restantes) == 2
    finally:
        cuota.reiniciar()


def test_la_ventana_deslizante_no_libera_el_cupo_de_golpe(cliente: redis.Redis):
    """Las consumiciones viejas salen una a una, no todas a la vez."""
    instancia = CuotaLlamadas("prueba_redis_deslizante", maximo=2, window_seconds=1)
    instancia.reiniciar()
    try:
        assert instancia.consumir("ana").permitido is True
        time.sleep(0.5)
        assert instancia.consumir("ana").permitido is True

        time.sleep(0.7)
        assert instancia.consumir("ana").permitido is True
        assert instancia.consumir("ana").permitido is False
    finally:
        instancia.reiniciar()
