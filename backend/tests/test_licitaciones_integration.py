"""Integración real del read model de licitaciones contra PostgreSQL."""
import os
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from licitdata.modules.licitaciones.domain.models import FiltrosLicitacion
from licitdata.modules.licitaciones.infrastructure.repository import (
    PostgresLicitacionesRepository,
)

URL = os.getenv("LICITDATA_TEST_DATABASE_URL")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not URL, reason="sin DB")]

_CODIGOS = ("TEST-001", "TEST-002", "TEST-003")


@pytest.fixture(scope="module")
def pool():
    pool = ConnectionPool(URL, min_size=1, max_size=3, open=True)
    yield pool
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo LIKE 'TEST-%'")
        conn.execute("DELETE FROM usuarios WHERE email LIKE 'lic-test-%@licitdata.test'")
    pool.close()


@pytest.fixture(scope="module")
def usuario_id(pool) -> UUID:
    with pool.connection() as conn:
        fila = conn.execute(
            "INSERT INTO usuarios (email, nombre, password_hash, rol) "
            "VALUES (%s, 'Test Licitaciones', 'h', 'analista') RETURNING id",
            (f"lic-test-{uuid4().hex[:8]}@licitdata.test",),
        ).fetchone()
        return fila[0]


@pytest.fixture(scope="module")
def datos(pool, usuario_id):
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo LIKE 'TEST-%'")
        filas = [
            (
                "TEST-001",
                "Servicios de nube para la entidad",
                101,
                "LIC-PUB",
                Decimal("100.00"),
                datetime(2026, 1, 1, tzinfo=UTC),
                datetime(2026, 2, 1, tzinfo=UTC),
                [1],
            ),
            (
                "TEST-002",
                "Compra de equipos de cómputo",
                105,
                "MIN-C",
                Decimal("5000.00"),
                datetime(2026, 3, 1, tzinfo=UTC),
                None,
                [],
            ),
            (
                "TEST-003",
                "Consultoría de seguridad informática",
                105,
                "C-DIR",
                Decimal("500.00"),
                datetime(2026, 2, 1, tzinfo=UTC),
                datetime(2026, 4, 1, tzinfo=UTC),
                [2],
            ),
        ]
        for codigo, nombre, estado, tipo, monto, publicacion, cierre, areas in filas:
            conn.execute(
                """
                INSERT INTO licitaciones (
                    codigo_externo, nombre, organismo, nit_entidad, estado_codigo,
                    tipo_codigo, moneda_iso, monto_estimado, fecha_publicacion,
                    fecha_cierre, departamento_codigo, ciudad, area_codigos,
                    oferentes_count
                ) VALUES (%s, %s, 'ALCALDIA DE PRUEBA', '900123', %s, %s, 'COP', %s,
                          %s, %s, '05', 'Medellín', %s, 3)
                """,
                (codigo, nombre, estado, tipo, monto, publicacion, cierre, areas),
            )


    yield
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo LIKE 'TEST-%'")


@pytest.fixture
def repo(pool) -> PostgresLicitacionesRepository:
    return PostgresLicitacionesRepository(pool)


def _buscar(repo, usuario_id, **kwargs):
    return repo.listar(
        FiltrosLicitacion(organismo="ALCALDIA DE PRUEBA", **kwargs), usuario_id
    )


def test_listado_orden_por_defecto(repo, usuario_id, datos):
    items, total = _buscar(repo, usuario_id)

    assert total == 3
    assert [item.codigo_externo for item in items] == ["TEST-002", "TEST-003", "TEST-001"]


def test_filtro_por_estado(repo, usuario_id, datos):
    items, total = _buscar(repo, usuario_id, estados=(105,))

    assert total == 2
    assert {item.codigo_externo for item in items} == {"TEST-002", "TEST-003"}


def test_filtro_por_monto(repo, usuario_id, datos):
    items, total = _buscar(
        repo, usuario_id, monto_desde=Decimal("200"), monto_hasta=Decimal("1000")
    )

    assert total == 1
    assert items[0].codigo_externo == "TEST-003"


def test_filtro_por_area(repo, usuario_id, datos):
    items, total = _buscar(repo, usuario_id, area=1)

    assert total == 1
    assert items[0].codigo_externo == "TEST-001"


def test_filtro_sin_clasificar(repo, usuario_id, datos):
    items, total = _buscar(repo, usuario_id, sin_clasificar=True)

    assert total == 1
    assert items[0].codigo_externo == "TEST-002"


def test_orden_por_monto_ascendente(repo, usuario_id, datos):
    items, _ = _buscar(repo, usuario_id, sort_by="monto_estimado", sort_dir="asc")

    assert [item.codigo_externo for item in items] == ["TEST-001", "TEST-003", "TEST-002"]


def test_busqueda_full_text(repo, usuario_id, datos):
    items, total = repo.listar(
        FiltrosLicitacion(search="nube", organismo="ALCALDIA DE PRUEBA"), usuario_id
    )

    assert total == 1
    assert items[0].codigo_externo == "TEST-001"


def test_busqueda_no_inyecta(repo, usuario_id, datos):
    items, total = repo.listar(
        FiltrosLicitacion(search="' OR 1=1 --", organismo="ALCALDIA DE PRUEBA"),
        usuario_id,
    )

    assert total == 0
    assert items == []


def test_paginacion(repo, usuario_id, datos):
    items, total = _buscar(repo, usuario_id, page=2, page_size=2)

    assert total == 3
    assert len(items) == 1
    assert items[0].codigo_externo == "TEST-001"


def test_detalle(repo, usuario_id, datos):
    detalle = repo.obtener("TEST-001", usuario_id)

    assert detalle is not None
    assert detalle.departamento_nombre == "Antioquia"
    assert detalle.area_codigos == [1]


def test_detalle_inexistente(repo, usuario_id, datos):
    assert repo.obtener("NO-EXISTE", usuario_id) is None


def test_seguimiento(repo, usuario_id, datos):
    assert repo.seguir(usuario_id, "TEST-001") is True
    assert repo.seguir(usuario_id, "TEST-001") is True  # idempotente

    items, total = repo.listar(
        FiltrosLicitacion(solo_seguidas=True), usuario_id
    )
    assert total == 1
    assert items[0].seguida is True

    assert repo.dejar_de_seguir(usuario_id, "TEST-001") is True
    _, total = repo.listar(FiltrosLicitacion(solo_seguidas=True), usuario_id)
    assert total == 0


def test_seguimiento_inexistente(repo, usuario_id, datos):
    assert repo.seguir(usuario_id, "NO-EXISTE") is False
    assert repo.dejar_de_seguir(usuario_id, "NO-EXISTE") is False


def test_estadisticas_por_area(repo, datos):
    conteos = repo.estadisticas(area=1, sin_clasificar=None)
    por_codigo = {conteo.codigo: conteo.total for conteo in conteos}

    assert por_codigo.get(101, 0) >= 1


def test_filtro_solo_abiertas(repo, usuario_id, datos, pool):
    with pool.connection() as conn:
        conn.execute(
            """
            INSERT INTO licitaciones (
                codigo_externo, nombre, organismo, estado_codigo, tipo_codigo,
                fecha_cierre
            ) VALUES ('TEST-OPEN', 'Proceso abierto', 'ALCALDIA DE PRUEBA', 101,
                      'LIC-PUB', now() + INTERVAL '5 days')
            ON CONFLICT (codigo_externo) DO NOTHING
            """
        )

    items, total = repo.listar(
        FiltrosLicitacion(organismo="ALCALDIA DE PRUEBA", solo_abiertas=True),
        usuario_id,
    )

    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo = 'TEST-OPEN'")

    assert total == 1
    assert items[0].codigo_externo == "TEST-OPEN"
    assert items[0].abierta is True


@pytest.fixture
def otro_usuario_id(pool) -> UUID:
    with pool.connection() as conn:
        fila = conn.execute(
            "INSERT INTO usuarios (email, nombre, password_hash, rol) "
            "VALUES (%s, 'Otro Test', 'h', 'analista') RETURNING id",
            (f"lic-test-{uuid4().hex[:8]}@licitdata.test",),
        ).fetchone()
        return fila[0]


def test_seguimiento_aislado_entre_usuarios(repo, usuario_id, otro_usuario_id, datos):
    repo.seguir(usuario_id, "TEST-001")
    try:
        _, propios = repo.listar(FiltrosLicitacion(solo_seguidas=True), usuario_id)
        _, ajenos = repo.listar(FiltrosLicitacion(solo_seguidas=True), otro_usuario_id)

        assert propios == 1
        assert ajenos == 0
    finally:
        repo.dejar_de_seguir(usuario_id, "TEST-001")


def test_conteo_con_pagina_de_un_elemento_devuelve_el_total(repo, usuario_id, datos):
    items, total = repo.listar(FiltrosLicitacion(page=1, page_size=1), usuario_id)

    assert len(items) == 1
    assert total >= 3


def test_el_conteo_coincide_con_las_filas_de_la_pagina(repo, pool, usuario_id, datos):
    """El total del listado tiene que ser el mismo conjunto que devuelve la página.

    El conteo dejó de hacer `JOIN` con `estados_licitacion` (la FK no
    admite huérfanas): si el total y la página no coincidieran, el frontend
    mostraría una página vacía en la última.
    """
    filtros = FiltrosLicitacion(search="contrato", page=1, page_size=20)
    filas, total = repo.listar(filtros, usuario_id)

    with pool.connection() as conn:
        join, where, params = repo._build(filtros, usuario_id)
        con_join = conn.execute(
            "SELECT count(*) FROM licitaciones l "
            "JOIN estados_licitacion e ON e.codigo = l.estado_codigo "
            f"{join} WHERE {where}",
            params,
        ).fetchone()[0]

    assert total == con_join
    assert total >= len(filas)


def test_vistas_combinadas_no_fallan_y_son_subconjunto(repo, usuario_id, datos):
    _, todas = repo.listar(FiltrosLicitacion(), usuario_id)
    _, combinadas = repo.listar(
        FiltrosLicitacion(solo_seguidas=True, solo_participadas=True), usuario_id
    )

    assert combinadas <= todas


def test_la_pagina_en_dos_pasos_devuelve_las_mismas_filas_en_el_mismo_orden(
    repo, pool, usuario_id
):
    """La página se ordena por identificadores y después trae las filas.

    El resultado tiene que ser idéntico al de la consulta de una sola vez, con
    la proyección ancha: mismo conjunto de filas, mismo orden, mismo total.
    """
    filtros = FiltrosLicitacion(search="contrato", page=1, page_size=20)
    with pool.connection() as conn:
        conn.execute("SET LOCAL pg_trgm.similarity_threshold = 0.5")
        join, where, params = repo._build(filtros, usuario_id)
        relevancia, params_orden = repo._relevancia(filtros)
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                "SELECT l.id FROM licitaciones l "
                "JOIN estados_licitacion e ON e.codigo = l.estado_codigo "
                f"{join} WHERE {where} "
                f"ORDER BY {relevancia}l.fecha_publicacion DESC NULLS LAST, l.id DESC "
                "LIMIT %s OFFSET %s",
                [*params, *params_orden, 20, 0],
            )
            ids_previos = [fila["id"] for fila in cur.fetchall()]

    filas, _ = repo.listar(filtros, usuario_id)
    assert [fila.id for fila in filas] == ids_previos


def test_la_pagina_en_dos_pasos_respeta_la_paginacion_y_el_filtro_de_seguidas(
    repo, pool, usuario_id
):
    """La segunda página y el filtro de seguidas dan lo mismo que antes."""
    filtros = FiltrosLicitacion(search="contrato", page=2, page_size=5, solo_seguidas=True)
    with pool.connection() as conn:
        conn.execute("SET LOCAL pg_trgm.similarity_threshold = 0.5")
        join, where, params = repo._build(filtros, usuario_id)
        relevancia, params_orden = repo._relevancia(filtros)
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                "SELECT l.id FROM licitaciones l "
                "JOIN estados_licitacion e ON e.codigo = l.estado_codigo "
                f"{join} WHERE {where} "
                f"ORDER BY {relevancia}l.fecha_publicacion DESC NULLS LAST, l.id DESC "
                "LIMIT %s OFFSET %s",
                [*params, *params_orden, 5, 5],
            )
            ids_previos = [fila["id"] for fila in cur.fetchall()]

    filas, _ = repo.listar(filtros, usuario_id)
    assert [fila.id for fila in filas] == ids_previos
