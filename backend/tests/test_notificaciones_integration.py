"""Integración real de alertas de cierre."""
import os
from uuid import uuid4

import pytest
from psycopg_pool import ConnectionPool

from licitdata.modules.notificaciones.application.service import NotificacionesService
from licitdata.modules.notificaciones.infrastructure.repository import (
    PostgresNotificacionesRepository,
)

URL = os.getenv("LICITDATA_TEST_DATABASE_URL")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not URL, reason="sin DB")]


@pytest.fixture(scope="module")
def pool():
    pool = ConnectionPool(URL, min_size=1, max_size=2, open=True)
    yield pool
    with pool.connection() as conn:
        conn.execute("DELETE FROM usuarios WHERE email LIKE 'notif-%@licitdata.test'")
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo = 'TEST-NOTIF-LIC'")
    pool.close()


@pytest.fixture
def datos(pool):
    usuario_id = uuid4()
    with pool.connection() as conn:
        conn.execute(
            "INSERT INTO usuarios (id, email, nombre, password_hash, rol) "
            "VALUES (%s, %s, 'Notif', 'h', 'analista')",
            (usuario_id, f"notif-{usuario_id.hex[:8]}@licitdata.test"),
        )
        conn.execute(
            "INSERT INTO preferencias_alerta_cierre (usuario_id, dias_antes, alcance) "
            "VALUES (%s, '{5}', 'ambas') ON CONFLICT (usuario_id) DO NOTHING",
            (usuario_id,),
        )
        conn.execute(
            """
            INSERT INTO licitaciones (
                codigo_externo, nombre, estado_codigo, tipo_codigo,
                fecha_cierre, participamos
            ) VALUES (
                'TEST-NOTIF-LIC', 'Proceso alerta', 101, 'LIC-PUB',
                ((now() AT TIME ZONE 'America/Bogota')::date + 5)::timestamp
                    AT TIME ZONE 'America/Bogota',
                TRUE
            )
            ON CONFLICT (codigo_externo) DO NOTHING
            """
        )
    yield usuario_id
    with pool.connection() as conn:
        conn.execute("DELETE FROM notificaciones WHERE usuario_id = %s", (usuario_id,))
        conn.execute("DELETE FROM usuarios WHERE id = %s", (usuario_id,))
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo = 'TEST-NOTIF-LIC'")


def test_genera_deduplica_y_marca(datos, pool):
    repo = PostgresNotificacionesRepository(pool)
    servicio = NotificacionesService(repo)

    generadas = servicio.generar_alertas()
    assert generadas >= 1

    items, total, no_leidas = repo.listar(datos, 0, 50)
    propias = [item for item in items if item.licitacion_codigo == "TEST-NOTIF-LIC"]
    assert len(propias) == 1
    assert no_leidas >= 1

    servicio.generar_alertas()
    items, _, _ = repo.listar(datos, 0, 50)
    assert len([i for i in items if i.licitacion_codigo == "TEST-NOTIF-LIC"]) == 1

    assert repo.marcar_todas(datos) >= 1
    assert repo.contar_no_leidas(datos) == 0


def _crear_usuario(pool, etiqueta: str):
    usuario_id = uuid4()
    with pool.connection() as conn:
        conn.execute(
            "INSERT INTO usuarios (id, email, nombre, password_hash, rol) "
            "VALUES (%s, %s, %s, 'h', 'analista')",
            (usuario_id, f"notif-{etiqueta}-{usuario_id.hex[:8]}@licitdata.test", etiqueta),
        )
    return usuario_id


def _crear_licitacion(pool, codigo: str, *, dias: int, participamos: bool) -> int:
    with pool.connection() as conn:
        fila = conn.execute(
            """
            INSERT INTO licitaciones (
                codigo_externo, nombre, estado_codigo, tipo_codigo,
                fecha_cierre, participamos
            ) VALUES (
                %s, %s, 101, 'LIC-PUB',
                ((now() AT TIME ZONE 'America/Bogota')::date + %s)::timestamp
                    AT TIME ZONE 'America/Bogota',
                %s
            )
            ON CONFLICT (codigo_externo) DO UPDATE SET
                fecha_cierre = EXCLUDED.fecha_cierre,
                participamos = EXCLUDED.participamos
            RETURNING id
            """,
            (codigo, f"Proceso {codigo}", dias, participamos),
        ).fetchone()
        return fila[0]


def test_preferencia_por_defecto_y_persistencia(pool):
    usuario_id = _crear_usuario(pool, "pref")
    try:
        servicio = NotificacionesService(PostgresNotificacionesRepository(pool))

        inicial = servicio.preferencia(usuario_id)
        assert inicial.dias_antes == [5, 3, 1]
        assert inicial.alcance == "ambas"
        assert inicial.canal == "in-app"

        guardada = servicio.actualizar_preferencia(
            usuario_id, dias_antes=[7, 3], alcance="seguidas"
        )
        assert guardada.dias_antes == [7, 3]
        assert servicio.preferencia(usuario_id).alcance == "seguidas"
    finally:
        with pool.connection() as conn:
            conn.execute(
                "DELETE FROM preferencias_alerta_cierre WHERE usuario_id = %s",
                (usuario_id,),
            )
            conn.execute("DELETE FROM usuarios WHERE id = %s", (usuario_id,))
            conn.execute("DELETE FROM licitaciones WHERE codigo_externo = 'TEST-NOTIF-PREF'")


def test_alcance_seguidas_y_participadas(pool):
    usuario = _crear_usuario(pool, "alcance")
    seguida = _crear_licitacion(pool, "TEST-NOTIF-SEG", dias=5, participamos=False)
    participada = _crear_licitacion(pool, "TEST-NOTIF-PAR", dias=5, participamos=True)
    try:
        repo = PostgresNotificacionesRepository(pool)
        servicio = NotificacionesService(repo)
        with pool.connection() as conn:
            conn.execute(
                "INSERT INTO licitaciones_seguidas (usuario_id, licitacion_id) "
                "VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (usuario, seguida),
            )

        servicio.actualizar_preferencia(usuario, dias_antes=[5], alcance="seguidas")
        seguidas = repo.licitaciones_para_alerta(usuario, 5, "seguidas")
        assert {item.codigo for item in seguidas} == {"TEST-NOTIF-SEG"}

        servicio.actualizar_preferencia(usuario, dias_antes=[5], alcance="participadas")
        participadas = repo.licitaciones_para_alerta(usuario, 5, "participadas")
        assert {item.codigo for item in participadas} == {"TEST-NOTIF-PAR"}

        servicio.actualizar_preferencia(usuario, dias_antes=[5], alcance="ambas")
        ambas = repo.licitaciones_para_alerta(usuario, 5, "ambas")
        assert {"TEST-NOTIF-SEG", "TEST-NOTIF-PAR"} <= {item.codigo for item in ambas}
        assert participada
    finally:
        with pool.connection() as conn:
            conn.execute(
                "DELETE FROM notificaciones WHERE usuario_id = %s", (usuario,)
            )
            conn.execute(
                "DELETE FROM alertas_cierre_enviadas WHERE usuario_id = %s", (usuario,)
            )
            conn.execute(
                "DELETE FROM licitaciones_seguidas WHERE usuario_id = %s", (usuario,)
            )
            conn.execute(
                "DELETE FROM preferencias_alerta_cierre WHERE usuario_id = %s", (usuario,)
            )
            conn.execute("DELETE FROM usuarios WHERE id = %s", (usuario,))
            conn.execute(
                "DELETE FROM licitaciones WHERE codigo_externo IN "
                "('TEST-NOTIF-SEG', 'TEST-NOTIF-PAR')"
            )


def test_listado_paginacion_y_marcar_una(pool):
    usuario = _crear_usuario(pool, "lista")
    repo = PostgresNotificacionesRepository(pool)
    try:
        for indice in range(3):
            repo.crear_notificacion(
                usuario_id=usuario,
                licitacion_id=None,
                licitacion_codigo=None,
                titulo=f"Aviso {indice}",
                mensaje="detalle",
            )

        items, total, no_leidas = repo.listar(usuario, 0, 2)
        assert (total, no_leidas) == (3, 3)
        assert len(items) == 2

        assert repo.marcar_leida(usuario, items[0].id) is True
        # Marcar de nuevo es idempotente y no altera el conteo.
        assert repo.marcar_leida(usuario, items[0].id) is True
        assert repo.contar_no_leidas(usuario) == 2

        _, _, no_leidas = repo.listar(usuario, 0, 10)
        assert no_leidas == 2

        assert repo.marcar_leida(usuario, 999999) is False
    finally:
        with pool.connection() as conn:
            conn.execute(
                "DELETE FROM notificaciones WHERE usuario_id = %s", (usuario,)
            )
            conn.execute("DELETE FROM usuarios WHERE id = %s", (usuario,))
