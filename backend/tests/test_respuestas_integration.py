"""Integración real del historial de respuestas contra PostgreSQL.

La tabla de respuestas guarda una sola versión por pregunta. Estas pruebas
comprueban que cada versión anterior queda registrada con su autor y su
fecha, y que la respuesta vigente sigue siendo la última.
"""
import os
from uuid import uuid4

import pytest
from psycopg_pool import ConnectionPool

from licitdata.modules.analisis.infrastructure.respuestas import (
    RespuestasRepository,
    hash_pregunta,
)

URL = os.getenv("LICITDATA_TEST_DATABASE_URL")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not URL, reason="sin DB")]

_PREGUNTA = "¿Cuál es el objeto del contrato?"


@pytest.fixture(scope="module")
def pool():
    pool = ConnectionPool(URL, min_size=1, max_size=3, open=True)
    yield pool
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo LIKE 'TEST-RESP-%'")
        conn.execute("DELETE FROM usuarios WHERE email LIKE 'resp-test-%@licitdata.test'")
    pool.close()


@pytest.fixture(scope="module")
def datos(pool):
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo LIKE 'TEST-RESP-%'")
        licitacion = conn.execute(
            "INSERT INTO licitaciones (codigo_externo, nombre, organismo, estado_codigo, tipo_codigo) "
            "VALUES (%s, %s, 'ALCALDIA DE PRUEBA', %s, %s) RETURNING id",
            ("TEST-RESP-001", "Licitación de prueba", 101, "LIC-PUB"),
        ).fetchone()[0]
        autores = []
        for nombre in ("Ana", "Beto"):
            autor = conn.execute(
                "INSERT INTO usuarios (email, nombre, password_hash, rol) "
                "VALUES (%s, %s, 'h', 'analista') RETURNING id",
                (f"resp-test-{nombre.lower()}-{uuid4().hex[:6]}@licitdata.test", nombre),
            ).fetchone()[0]
            autores.append(autor)
    return licitacion, autores


@pytest.fixture
def repo(pool, datos):
    """Repositorio limpio: sin respuestas ni historial."""
    licitacion_id, _autores = datos
    with pool.connection() as conn:
        conn.execute(
            "DELETE FROM analisis_respuestas_historial WHERE licitacion_id = %s",
            (licitacion_id,),
        )
        conn.execute(
            "DELETE FROM analisis_respuestas WHERE licitacion_id = %s", (licitacion_id,)
        )
    return RespuestasRepository(pool)


def test_primera_respuesta_no_genera_historial(repo, datos):
    licitacion_id, autores = datos

    repo.guardar(licitacion_id, _PREGUNTA, "Prestación de servicios", autores[0])

    assert repo.listar_historial(licitacion_id) == []


def test_la_respuesta_que_se_sobrescribe_queda_en_el_historial(repo, datos):
    licitacion_id, autores = datos

    repo.guardar(licitacion_id, _PREGUNTA, "Respuesta de Ana", autores[0])
    repo.guardar(licitacion_id, _PREGUNTA, "Respuesta de Beto", autores[1])

    historial = repo.listar_historial(licitacion_id)

    assert len(historial) == 1
    assert historial[0]["respuesta"] == "Respuesta de Ana"
    assert historial[0]["respondido_por"] == "Ana"
    assert historial[0]["hash"] == hash_pregunta(_PREGUNTA)
    assert historial[0]["version"] == 1

    # La respuesta vigente sigue siendo la última: la colaboración no cambia.
    vigente = repo.listar(licitacion_id)[hash_pregunta(_PREGUNTA)]
    assert vigente["respuesta"] == "Respuesta de Beto"
    assert vigente["respondido_por"] == "Beto"


def test_cada_sobrescritura_agrega_una_versio(repo, datos):
    licitacion_id, autores = datos

    repo.guardar(licitacion_id, _PREGUNTA, "Primera", autores[0])
    repo.guardar(licitacion_id, _PREGUNTA, "Segunda", autores[1])
    repo.guardar(licitacion_id, _PREGUNTA, "Tercera", autores[0])

    historial = repo.listar_historial(licitacion_id)

    assert [fila["version"] for fila in historial] == [1, 2]
    assert [fila["respuesta"] for fila in historial] == ["Primera", "Segunda"]


def test_borrar_deja_la_respuesta_en_el_historial(repo, datos):
    licitacion_id, autores = datos

    repo.guardar(licitacion_id, _PREGUNTA, "Respuesta que se borra", autores[0])
    repo.borrar(licitacion_id, hash_pregunta(_PREGUNTA))

    historial = repo.listar_historial(licitacion_id)

    assert len(historial) == 1
    assert historial[0]["respuesta"] == "Respuesta que se borra"
    assert repo.listar(licitacion_id) == {}


def test_el_historial_no_mezcla_licitaciones(repo, datos, pool):
    """Cada licitación tiene su propio historial."""
    licitacion_id, autores = datos
    with pool.connection() as conn:
        otra = conn.execute(
            "INSERT INTO licitaciones (codigo_externo, nombre, organismo, estado_codigo, tipo_codigo) "
            "VALUES (%s, %s, 'ALCALDIA DE PRUEBA', %s, %s) RETURNING id",
            ("TEST-RESP-002", "Otra licitación", 101, "LIC-PUB"),
        ).fetchone()[0]

    repo.guardar(licitacion_id, _PREGUNTA, "De la primera", autores[0])
    repo.guardar(otra, _PREGUNTA, "De la segunda", autores[1])
    repo.guardar(otra, _PREGUNTA, "De la segunda, versión 2", autores[0])

    assert len(repo.listar_historial(licitacion_id)) == 0
    assert len(repo.listar_historial(otra)) == 1

    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE id = %s", (otra,))
