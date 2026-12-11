"""Integración real de oferentes."""
import os

import pytest
from psycopg_pool import ConnectionPool

from licitdata.modules.ofertas.infrastructure.repository import PostgresOfertasRepository

from .fakes.ofertas import oferente

URL = os.getenv("LICITDATA_TEST_DATABASE_URL")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not URL, reason="sin DB")]


@pytest.fixture(scope="module")
def pool():
    pool = ConnectionPool(URL, min_size=1, max_size=2, open=True)
    yield pool
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo = 'TEST-OF'")
    pool.close()


@pytest.fixture
def repo(pool):
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo = 'TEST-OF'")
        conn.execute(
            """
            INSERT INTO licitaciones (
                codigo_externo, nombre, estado_codigo, tipo_codigo, fecha_cierre
            ) VALUES ('TEST-OF', 'Proceso oferentes', 101, 'LIC-PUB',
                      now() + INTERVAL '5 days')
            """
        )
    return PostgresOfertasRepository(pool)


def test_upsert_listar_y_contadores(repo, pool):
    contexto = repo.contexto("TEST-OF")
    assert contexto is not None

    total = repo.upsert(contexto.licitacion_id, [oferente(), oferente(nit="900999", nombre="DOS")])
    assert total == 2

    oferentes = repo.listar(contexto.licitacion_id)
    assert len(oferentes) == 2

    repo.actualizar_contadores([contexto.licitacion_id])
    with pool.connection() as conn:
        contador = conn.execute(
            "SELECT oferentes_count FROM licitaciones WHERE codigo_externo = 'TEST-OF'"
        ).fetchone()[0]
    assert contador == 2


def test_alcance_incluye_abiertas(repo):
    assert "TEST-OF" in repo.codigos_alcance()


def test_contexto_inexistente(repo):
    assert repo.contexto("NO-EXISTE") is None
