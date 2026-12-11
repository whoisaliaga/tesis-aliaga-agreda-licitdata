"""Integración real del repositorio de análisis Presente."""
import os

import pytest
from psycopg_pool import ConnectionPool

from licitdata.modules.analisis.infrastructure.repository import (
    PostgresAnalisisRepository,
)

URL = os.getenv("LICITDATA_TEST_DATABASE_URL")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not URL, reason="sin DB")]


@pytest.fixture(scope="module")
def pool():
    pool = ConnectionPool(URL, min_size=1, max_size=2, open=True)
    yield pool
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo = 'TEST-ANA'")
    pool.close()


@pytest.fixture
def repo(pool) -> PostgresAnalisisRepository:
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo = 'TEST-ANA'")
        conn.execute(
            """
            INSERT INTO licitaciones (
                codigo_externo, nombre, estado_codigo, tipo_codigo,
                id_portafolio, fecha_publicacion
            ) VALUES ('TEST-ANA', 'Proceso de análisis', 101, 'LIC-PUB',
                      'CO1.BDOS.1', '2026-01-01')
            """
        )
    return PostgresAnalisisRepository(pool)


def test_preparar_reclama_una_sola_vez(repo):
    contexto = repo.licitacion("TEST-ANA")
    assert contexto is not None

    primero, reclamado = repo.preparar(contexto.id, None)
    assert reclamado is True
    assert primero.estado == "pendiente"

    segundo, reclamado_segundo = repo.preparar(contexto.id, None)
    assert reclamado_segundo is False
    assert segundo.id == primero.id

    repo.actualizar_estado(primero.id, "recopilando")
    _, reclamado_tercero = repo.preparar(contexto.id, None)
    assert reclamado_tercero is False

    repo.actualizar_estado(primero.id, "sin_ia")
    _, reclamado_cuarto = repo.preparar(contexto.id, None)
    assert reclamado_cuarto is True


def test_guarda_contexto_resultado_y_revision(repo, pool):
    contexto = repo.licitacion("TEST-ANA")
    assert contexto is not None
    analisis, _ = repo.preparar(contexto.id, None)

    repo.guardar_contexto(analisis.id, {"totales": {"documentos": 1}}, "hash-1")
    guardado = repo.obtener(contexto.id)
    assert guardado is not None
    assert guardado.input_hash == "hash-1"
    assert guardado.contexto == {"totales": {"documentos": 1}}

    repo.guardar_resultado(
        analisis.id,
        {"resumenEjecutivo": "Viable"},
        "Viable",
        "participar",
        80,
    )
    listo = repo.obtener(contexto.id)
    assert listo is not None
    assert listo.estado == "listo"
    assert listo.recomendacion == "participar"
    assert listo.confianza == 80
    assert listo.completed_at is not None

    repo.marcar_revisado(analisis.id, None, "Revisado")
    revisado = repo.obtener(contexto.id)
    assert revisado is not None
    assert revisado.notas_revision == "Revisado"
    assert revisado.revisado_en is not None


def test_hash_cambia_con_los_insumos(repo, pool):
    contexto = repo.licitacion("TEST-ANA")
    assert contexto is not None

    inicial = repo.hash_insumos(contexto.id)
    with pool.connection() as conn:
        conn.execute(
            """
            INSERT INTO licitaciones_documentos
                (licitacion_id, id_documento, nombre, url, estado)
            VALUES (%s, 'DOC-ANA-1', 'pliego.pdf', 'https://example.test/1', 'pendiente')
            """,
            (contexto.id,),
        )

    assert repo.hash_insumos(contexto.id) != inicial

    with pool.connection() as conn:
        conn.execute(
            "DELETE FROM licitaciones_documentos WHERE licitacion_id = %s",
            (contexto.id,),
        )


def test_textos_y_faltantes(repo, pool):
    contexto = repo.licitacion("TEST-ANA")
    assert contexto is not None
    with pool.connection() as conn:
        conn.execute(
            """
            INSERT INTO licitaciones_documentos
                (licitacion_id, id_documento, nombre, url, estado, texto,
                 texto_paginas, texto_metodo, texto_extraido_en)
            VALUES (%s, 'DOC-1', 'pliego.pdf', 'https://example.test/1', 'listo',
                    'texto del pliego', 3, 'pdf', now())
            """,
            (contexto.id,),
        )
        conn.execute(
            """
            INSERT INTO licitaciones_documentos
                (licitacion_id, id_documento, nombre, url, estado,
                 texto_metodo, texto_error)
            VALUES (%s, 'DOC-2', 'anexo.zip', 'https://example.test/2', 'error',
                    'error', 'ZIP cifrado')
            """,
            (contexto.id,),
        )

    textos = repo.textos(contexto.id)
    assert [texto.nombre for texto in textos] == ["pliego.pdf"]
    assert textos[0].paginas == 3

    faltantes = repo.faltantes(contexto.id)
    assert [fila["nombre"] for fila in faltantes] == ["anexo.zip"]

    with pool.connection() as conn:
        conn.execute(
            "DELETE FROM licitaciones_documentos WHERE licitacion_id = %s",
            (contexto.id,),
        )


def test_servicios_catalogo_sembrados(repo):
    servicios = repo.servicios_catalogo()

    assert len(servicios) == 37
    assert any(servicio["nombre"] == "SOC" for servicio in servicios)
