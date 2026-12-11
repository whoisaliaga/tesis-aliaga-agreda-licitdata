"""Los índices de rendimiento existen en la base migrada (0025)."""
import os

import pytest
from psycopg_pool import ConnectionPool

URL = os.getenv("LICITDATA_TEST_DATABASE_URL")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not URL, reason="sin DB")]

ESPERADOS = (
    "ix_lic_codigo_trgm",
    "ix_lic_nit_entidad",
    "ix_lic_fecha_ultima_publicacion",
    "ix_documentos_lic_estado",
    "ix_notificaciones_usuario_created",
)


@pytest.fixture(scope="module")
def pool():
    pool = ConnectionPool(URL, min_size=1, max_size=2, open=True)
    yield pool
    pool.close()


def test_los_indices_de_rendimiento_existen(pool):
    with pool.connection() as conn:
        filas = conn.execute(
            "SELECT indexname FROM pg_indexes WHERE indexname = ANY(%s)",
            (list(ESPERADOS),),
        ).fetchall()

    nombres = {fila[0] for fila in filas}
    assert set(ESPERADOS) <= nombres


def test_el_indice_de_codigo_es_trigram(pool):
    with pool.connection() as conn:
        definicion = conn.execute(
            "SELECT indexdef FROM pg_indexes WHERE indexname = 'ix_lic_codigo_trgm'"
        ).fetchone()

    assert definicion is not None
    assert "gin_trgm_ops" in definicion[0]


def test_el_indice_de_similitud_cubre_el_nombre_sin_acentos(pool):
    """La búsqueda por similitud tiene que ser indexable.

    El índice es sobre la expresión `f_unaccent(nombre)`: es el único que
    puede servir el operador `%` con acentos. Sobre el dataset de producción
    (5.837 licitaciones) el plan es un `Bitmap Index Scan` sobre este índice;
    en el conjunto de prueba, que es minúsculo, el planificador no lo elige
    por costo, así que aquí se fija la definición del índice.
    """
    with pool.connection() as conn:
        definicion = conn.execute(
            "SELECT indexdef FROM pg_indexes WHERE indexname = 'ix_lic_nombre_trgm'"
        ).fetchone()

    assert definicion is not None
    assert "gin_trgm_ops" in definicion[0]
    assert "f_unaccent((nombre)::text)" in definicion[0]


def test_el_indice_de_notificaciones_ordena_por_fecha(pool):
    with pool.connection() as conn:
        definicion = conn.execute(
            "SELECT indexdef FROM pg_indexes "
            "WHERE indexname = 'ix_notificaciones_usuario_created'"
        ).fetchone()

    assert definicion is not None
    assert "created_at DESC" in definicion[0]
    assert "leida" not in definicion[0]


def test_el_indice_de_documentos_incluye_la_fecha_de_extraccion(pool):
    with pool.connection() as conn:
        definicion = conn.execute(
            "SELECT indexdef FROM pg_indexes "
            "WHERE indexname = 'ix_documentos_lic_estado'"
        ).fetchone()

    assert definicion is not None
    assert "(licitacion_id, estado)" in definicion[0]
    assert "texto_extraido_en" in definicion[0]
