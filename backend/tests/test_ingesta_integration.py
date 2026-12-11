"""Integración real de ingesta contra PostgreSQL."""
import os
from datetime import date

import pytest
from psycopg_pool import ConnectionPool

from licitdata.modules.ingesta.domain.errors import SincronizacionEnCurso
from licitdata.modules.ingesta.infrastructure.repository import PostgresIngestaRepository

from .fakes.ingesta import proceso

URL = os.getenv("LICITDATA_TEST_DATABASE_URL")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not URL, reason="sin DB")]


@pytest.fixture(scope="module")
def pool():
    pool = ConnectionPool(URL, min_size=1, max_size=3, open=True)
    yield pool
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo LIKE 'TEST-ING-%'")
    pool.close()


@pytest.fixture
def repo(pool) -> PostgresIngestaRepository:
    with pool.connection() as conn:
        base = conn.execute(
            "SELECT COALESCE(MAX(id), 0) FROM sincronizaciones"
        ).fetchone()[0]
        # Libera un bloqueo residual de una corrida anterior de tests.
        conn.execute(
            "UPDATE sincronizaciones SET estado = 'error', fin = now() "
            "WHERE estado = 'en_curso'"
        )
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo LIKE 'TEST-ING-%'")

    yield PostgresIngestaRepository(pool)

    with pool.connection() as conn:
        conn.execute("DELETE FROM sincronizaciones WHERE id > %s", (base,))
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo LIKE 'TEST-ING-%'")


def test_ciclo_de_sincronizacion(repo):
    iniciada = repo.iniciar(date(2026, 1, 1), date(2026, 1, 2))

    assert iniciada.estado == "en_curso"
    assert iniciada.id > 0

    with pytest.raises(SincronizacionEnCurso):
        repo.iniciar(date(2026, 1, 1), date(2026, 1, 2))

    repo.finalizar(
        iniciada.id,
        estado="ok",
        leidas=10,
        insertadas=8,
        actualizadas=2,
        errores=0,
    )

    finalizada = repo.obtener(iniciada.id)
    assert finalizada is not None
    assert finalizada.estado == "ok"
    assert finalizada.filas_leidas == 10
    assert finalizada.filas_insertadas == 8
    assert finalizada.filas_actualizadas == 2
    assert finalizada.fin is not None


def test_sincronizacion_colgada_se_marca_error(repo, pool):
    with pool.connection() as conn:
        colgada = conn.execute(
            "INSERT INTO sincronizaciones (estado, inicio) "
            "VALUES ('en_curso', now() - INTERVAL '3 hours') RETURNING id"
        ).fetchone()[0]

    nueva = repo.iniciar(date(2026, 1, 1), date(2026, 1, 2))

    assert nueva.id != colgada
    assert repo.obtener(colgada).estado == "error"
    repo.finalizar(
        nueva.id, estado="ok", leidas=0, insertadas=0, actualizadas=0, errores=0
    )


def test_upsert_idempotente_y_preserva_contadores(repo, pool):
    primero = proceso("TEST-ING-1")
    assert repo.upsert([primero]) == (1, 0)

    with pool.connection() as conn:
        conn.execute(
            "UPDATE licitaciones SET oferentes_count = 2, "
            "deleted_at = now() WHERE codigo_externo = 'TEST-ING-1'"
        )

    actualizado = proceso("TEST-ING-1", nombre="Servicios de nube actualizado")
    from dataclasses import replace

    actualizado = replace(actualizado, area_codigos=[1, 2])

    assert repo.upsert([actualizado]) == (0, 1)

    with pool.connection() as conn:
        fila = conn.execute(
            "SELECT nombre, oferentes_count, area_codigos, deleted_at, "
            "search_vector @@ plainto_tsquery('spanish', 'nube') "
            "FROM licitaciones WHERE codigo_externo = 'TEST-ING-1'"
        ).fetchone()

    assert fila[0] == "Servicios de nube actualizado"
    assert fila[1] == 2
    assert list(fila[2]) == [1, 2]
    assert fila[3] is None
    assert fila[4] is True


def test_upsert_deduplica_codigos(repo):
    a = proceso("TEST-ING-2", nombre="Uno")
    b = proceso("TEST-ING-2", nombre="Dos")

    assert repo.upsert([a, b]) == (1, 0)

    with repo._pool.connection() as conn:
        nombre = conn.execute(
            "SELECT nombre FROM licitaciones WHERE codigo_externo = 'TEST-ING-2'"
        ).fetchone()[0]
    assert nombre == "Dos"


def test_listar_sincronizaciones(repo):
    with repo._pool.connection() as conn:
        antes = conn.execute("SELECT count(*) FROM sincronizaciones").fetchone()[0]

    for _ in range(2):
        iniciada = repo.iniciar(date(2026, 1, 1), date(2026, 1, 2))
        repo.finalizar(
            iniciada.id, estado="ok", leidas=1, insertadas=1, actualizadas=0, errores=0
        )

    items, total = repo.listar(offset=0, limit=10)

    assert total == antes + 2
    assert items[0].id > items[1].id


def test_catalogos_de_apoyo(repo):
    departamentos = repo.cargar_departamentos()
    areas = repo.cargar_areas()

    assert departamentos.get("antioquia") == "05"
    assert len(areas) == 6


def test_estado_terminado_libera_el_bloqueo(repo):
    primera = repo.iniciar(date(2026, 1, 1), date(2026, 1, 2))
    repo.finalizar(
        primera.id, estado="error", leidas=0, insertadas=0, actualizadas=0, errores=1,
        mensaje="fallo simulado",
    )

    segunda = repo.iniciar(date(2026, 1, 1), date(2026, 1, 2))
    assert segunda.id != primera.id
    repo.finalizar(
        segunda.id, estado="ok", leidas=0, insertadas=0, actualizadas=0, errores=0
    )


def test_marcar_participacion(repo, pool):
    repo.upsert([proceso("TEST-ING-3")])

    assert repo.marcar_participacion(["TEST-ING-3", "NO-EXISTE"]) == 1

    with pool.connection() as conn:
        participa = conn.execute(
            "SELECT participamos FROM licitaciones WHERE codigo_externo = 'TEST-ING-3'"
        ).fetchone()[0]
    assert participa is True
    assert repo.marcar_participacion(["TEST-ING-3"]) == 0


def test_retencion_soft_no_toca_participadas(repo, pool):
    with pool.connection() as conn:
        conn.execute(
            """
            INSERT INTO licitaciones (
                codigo_externo, nombre, estado_codigo, tipo_codigo, fecha_cierre,
                updated_at
            ) VALUES
                ('TEST-ING-RET', 'Cerrada vieja', 105, 'LIC-PUB', now() - INTERVAL '3 years', now() - INTERVAL '3 years'),
                ('TEST-ING-RET-P', 'Cerrada participada', 105, 'LIC-PUB', now() - INTERVAL '3 years', now() - INTERVAL '3 years')
            ON CONFLICT (codigo_externo) DO NOTHING
            """
        )
        conn.execute(
            "UPDATE licitaciones SET participamos = TRUE, updated_at = now() "
            "WHERE codigo_externo = 'TEST-ING-RET-P'"
        )

    retenidas = repo.retener_cerradas(24)

    with pool.connection() as conn:
        vieja = conn.execute(
            "SELECT deleted_at FROM licitaciones WHERE codigo_externo = 'TEST-ING-RET'"
        ).fetchone()[0]
        participada = conn.execute(
            "SELECT deleted_at FROM licitaciones WHERE codigo_externo = 'TEST-ING-RET-P'"
        ).fetchone()[0]
    assert retenidas >= 1
    assert vieja is not None
    assert participada is None


def test_el_upsert_no_mueve_la_marca_de_agua_sin_cambios(repo, pool):
    """Una fila idéntica no se reescribe: `updated_at` sirve de marca de agua."""
    original = proceso("TEST-ING-MARCA")
    repo.upsert([original])

    with pool.connection() as conn:
        primera = conn.execute(
            "SELECT updated_at FROM licitaciones WHERE codigo_externo = 'TEST-ING-MARCA'"
        ).fetchone()[0]

    repo.upsert([original])

    with pool.connection() as conn:
        segunda = conn.execute(
            "SELECT updated_at FROM licitaciones WHERE codigo_externo = 'TEST-ING-MARCA'"
        ).fetchone()[0]

    assert segunda == primera


def test_el_upsert_mueve_la_marca_de_agua_cuando_cambia(repo, pool):
    from dataclasses import replace

    original = proceso("TEST-ING-CAMBIO")
    repo.upsert([original])

    with pool.connection() as conn:
        primera = conn.execute(
            "SELECT updated_at FROM licitaciones WHERE codigo_externo = 'TEST-ING-CAMBIO'"
        ).fetchone()[0]

    repo.upsert([replace(original, nombre="Nombre distinto")])

    with pool.connection() as conn:
        segunda = conn.execute(
            "SELECT updated_at FROM licitaciones WHERE codigo_externo = 'TEST-ING-CAMBIO'"
        ).fetchone()[0]
        nombre = conn.execute(
            "SELECT nombre FROM licitaciones WHERE codigo_externo = 'TEST-ING-CAMBIO'"
        ).fetchone()[0]

    assert segunda > primera
    assert nombre == "Nombre distinto"


def test_el_upsert_resucita_una_fila_borrada_logicamente(repo, pool):
    original = proceso("TEST-ING-RESUCITA")
    repo.upsert([original])
    with pool.connection() as conn:
        conn.execute(
            "UPDATE licitaciones SET deleted_at = now() "
            "WHERE codigo_externo = 'TEST-ING-RESUCITA'"
        )

    repo.upsert([original])

    with pool.connection() as conn:
        borrada = conn.execute(
            "SELECT deleted_at FROM licitaciones WHERE codigo_externo = 'TEST-ING-RESUCITA'"
        ).fetchone()[0]

    assert borrada is None
