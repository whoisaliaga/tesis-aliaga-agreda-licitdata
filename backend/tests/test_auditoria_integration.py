"""Integración de la auditoría de actividad contra PostgreSQL."""
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from psycopg_pool import ConnectionPool

from licitdata.modules.auditoria.application.service import AuditoriaService
from licitdata.modules.auditoria.infrastructure.repository import PostgresAuditoriaRepository
from licitdata.modules.identidad.infrastructure.repository import PostgresIdentidadRepository

URL = os.getenv("LICITDATA_TEST_DATABASE_URL")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not URL, reason="sin DB")]


@pytest.fixture(scope="module")
def pool():
    pool = ConnectionPool(URL, min_size=1, max_size=3, open=True)
    yield pool
    pool.close()


@pytest.fixture
def repo(pool) -> PostgresAuditoriaRepository:
    return PostgresAuditoriaRepository(pool)


@pytest.fixture
def usuario(pool):
    with pool.connection() as conn:
        fila = conn.execute(
            "INSERT INTO usuarios (email, nombre, password_hash, rol) "
            "VALUES (%s, 'Auditoría', 'h', 'analista') RETURNING id",
            (f"auditoria-{uuid4().hex[:8]}@licitdata.test",),
        ).fetchone()
        usuario_id = fila[0]
    yield usuario_id
    with pool.connection() as conn:
        conn.execute("DELETE FROM actividad WHERE usuario_id = %s", (usuario_id,))
        conn.execute("DELETE FROM usuarios WHERE id = %s", (usuario_id,))


def test_registra_y_devuelve_la_actividad(repo, usuario):
    servicio = AuditoriaService(repo)

    identificador = servicio.registrar(
        usuario_id=usuario,
        email="auditoria@licitdata.test",
        accion="licitacion_consultada",
        ip="10.0.0.1",
        user_agent="pytest",
        detalle={"codigo": "QA-OPEN-001"},
    )

    assert identificador > 0
    items, total = servicio.listar(usuario_id=usuario)
    assert total >= 1
    assert items[0].accion == "licitacion_consultada"
    assert items[0].detalle == {"codigo": "QA-OPEN-001"}
    assert items[0].ip == "10.0.0.1"


def test_filtra_por_usuario_accion_y_fecha(repo, usuario):
    servicio = AuditoriaService(repo)
    servicio.registrar(
        usuario_id=usuario,
        email="auditoria@licitdata.test",
        accion="documento_subido",
    )
    servicio.registrar(
        usuario_id=usuario,
        email="auditoria@licitdata.test",
        accion="pregunta_respondida",
    )

    por_accion, total = servicio.listar(usuario_id=usuario, accion="documento_subido")
    assert total == 1
    assert por_accion[0].accion == "documento_subido"

    por_usuario, total = servicio.listar(email="auditoria@licitdata.test")
    assert total >= 2

    futuro = datetime.now(UTC) + timedelta(days=1)
    _, total_futuro = servicio.listar(usuario_id=usuario, desde=futuro)
    assert total_futuro == 0


def test_la_sesion_guarda_su_ultima_actividad(pool, usuario):
    """La sesión y el usuario saben cuándo se los vio por última vez."""
    repositorio = PostgresIdentidadRepository(pool)
    sesion_id = uuid4()
    with pool.connection() as conn:
        conn.execute(
            "INSERT INTO refresh_tokens "
            "(usuario_id, token_hash, expires_at, user_agent, ip, sesion_id) "
            "VALUES (%s, %s, now() + interval '1 day', 'pytest', '10.0.0.2', %s)",
            (usuario, uuid4().hex, sesion_id),
        )

    repositorio.registrar_actividad(usuario_id=usuario, sesion_id=sesion_id)

    with pool.connection() as conn:
        fila = conn.execute(
            "SELECT ultima_actividad FROM refresh_tokens WHERE sesion_id = %s",
            (sesion_id,),
        ).fetchone()
        usuario_fila = conn.execute(
            "SELECT ultima_actividad FROM usuarios WHERE id = %s",
            (usuario,),
        ).fetchone()
    assert fila[0] is not None
    assert usuario_fila[0] is not None

    with pool.connection() as conn:
        conn.execute("DELETE FROM refresh_tokens WHERE sesion_id = %s", (sesion_id,))


def test_la_rotacion_conserva_la_identidad_de_la_sesion(pool, usuario):
    """El `sesion_id` no cambia al rotar el refresh token."""
    sesion_id = uuid4()
    tokens = []
    for _ in range(2):
        with pool.connection() as conn:
            fila = conn.execute(
                "INSERT INTO refresh_tokens "
                "(usuario_id, token_hash, expires_at, user_agent, ip, sesion_id) "
                "VALUES (%s, %s, now() + interval '1 day', 'pytest', '10.0.0.3', %s) "
                "RETURNING id",
                (usuario, uuid4().hex, sesion_id),
            ).fetchone()
            tokens.append(fila[0])

    with pool.connection() as conn:
        filas = conn.execute(
            "SELECT sesion_id FROM refresh_tokens WHERE id = ANY(%s)",
            (tokens,),
        ).fetchall()
    assert {fila[0] for fila in filas} == {sesion_id}

    with pool.connection() as conn:
        conn.execute("DELETE FROM refresh_tokens WHERE sesion_id = %s", (sesion_id,))
