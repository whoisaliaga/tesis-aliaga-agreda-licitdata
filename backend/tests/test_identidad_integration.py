"""Integración real del repositorio de identidad contra PostgreSQL.

Se ejecuta con LICITDATA_TEST_DATABASE_URL apuntando a una base migrada.
"""
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from psycopg_pool import ConnectionPool

from licitdata.modules.identidad.domain.errors import Conflicto
from licitdata.modules.identidad.domain.models import Rol
from licitdata.modules.identidad.infrastructure.repository import PostgresIdentidadRepository

TEST_DATABASE_URL = os.getenv("LICITDATA_TEST_DATABASE_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="LICITDATA_TEST_DATABASE_URL no configurada",
    ),
]

_PATRON = "it-%@licitdata.test"


@pytest.fixture(scope="module")
def pool():
    pool = ConnectionPool(TEST_DATABASE_URL, min_size=1, max_size=2, open=True)
    yield pool
    with pool.connection() as conn:
        conn.execute("DELETE FROM usuarios WHERE email LIKE %s", (_PATRON,))
    pool.close()


@pytest.fixture
def repository(pool) -> PostgresIdentidadRepository:
    return PostgresIdentidadRepository(pool)


def _email() -> str:
    return f"it-{uuid4().hex[:12]}@licitdata.test"


class TestUsuarios:
    def test_crud_y_busquedas(self, repository):
        email = _email()
        creado = repository.crear_usuario(
            email=email,
            nombre="Integración",
            password_hash="hash-inicial",
            rol=Rol.ANALISTA,
        )

        assert repository.buscar_por_email(email).id == creado.id
        assert repository.buscar_por_id(creado.id).nombre == "Integración"
        credenciales = repository.buscar_por_email_para_login(email)
        assert credenciales is not None
        assert credenciales[1] == "hash-inicial"

        repository.actualizar_perfil(creado.id, "Nombre Nuevo")
        repository.actualizar_password(creado.id, "hash-nuevo")
        repository.actualizar_ultimo_login(creado.id)
        repository.actualizar_rol(creado.id, Rol.ADMIN)

        actualizado = repository.buscar_por_id(creado.id)
        assert actualizado.nombre == "Nombre Nuevo"
        assert actualizado.rol is Rol.ADMIN
        assert actualizado.ultimo_login is not None
        assert repository.hash_de(creado.id) == "hash-nuevo"

        repository.actualizar_estado(creado.id, False)
        assert repository.buscar_por_id(creado.id).activo is False

    def test_email_duplicado(self, repository):
        email = _email()
        repository.crear_usuario(
            email=email, nombre="Uno", password_hash="h", rol=Rol.ANALISTA
        )

        with pytest.raises(Conflicto):
            repository.crear_usuario(
                email=email, nombre="Dos", password_hash="h", rol=Rol.ANALISTA
            )

    def test_listado_y_paginacion(self, repository):
        prefijo = f"it-{uuid4().hex[:8]}"
        for indice in range(3):
            repository.crear_usuario(
                email=f"{prefijo}-{indice}@licitdata.test",
                nombre=f"Usuario {indice}",
                password_hash="h",
                rol=Rol.ANALISTA,
            )

        pagina, total = repository.listar_usuarios(prefijo, offset=0, limit=2)

        assert total == 3
        assert len(pagina) == 2

    def test_ultimo_superadmin_se_cuenta(self, repository):
        antes = repository.contar_superadmins_activos()
        repository.crear_usuario(
            email=_email(), nombre="Root", password_hash="h", rol=Rol.SUPERADMIN
        )

        assert repository.contar_superadmins_activos() == antes + 1


class TestSesiones:
    def test_creacion_rotacion_y_revocacion(self, repository):
        usuario = repository.crear_usuario(
            email=_email(), nombre="Sesión", password_hash="h", rol=Rol.ANALISTA
        )
        expira = datetime.now(UTC) + timedelta(days=30)

        hash_guardado = f"hash-{uuid4().hex}"
        token_id = repository.crear_refresh(
            usuario_id=usuario.id,
            token_hash=hash_guardado,
            expires_at=expira,
            user_agent="pytest",
            ip="127.0.0.1",
        )
        assert repository.buscar_refresh("otro-hash") is None

        encontrado = repository.buscar_refresh(hash_guardado)
        assert encontrado is not None
        assert encontrado.usuario_id == usuario.id

        repository.revocar_refresh(token_id)
        assert repository.buscar_refresh(hash_guardado).revoked_at is not None

        repository.revocar_sesiones_de(usuario.id)


class TestRecuperacion:
    def test_token_de_reset_un_solo_uso(self, repository):
        usuario = repository.crear_usuario(
            email=_email(), nombre="Reset", password_hash="h", rol=Rol.ANALISTA
        )
        hash_token = f"reset-{uuid4().hex}"
        expira = datetime.now(UTC) + timedelta(minutes=30)

        repository.crear_reset(
            usuario_id=usuario.id, token_hash=hash_token, expires_at=expira
        )
        guardado = repository.buscar_reset(hash_token)
        assert guardado is not None
        assert guardado.used_at is None

        repository.marcar_reset_usado(guardado.id)
        assert repository.buscar_reset(hash_token).used_at is not None

    def test_invalidar_resets_pendientes(self, repository):
        usuario = repository.crear_usuario(
            email=_email(), nombre="Reset2", password_hash="h", rol=Rol.ANALISTA
        )
        hash_token = f"reset-{uuid4().hex}"
        repository.crear_reset(
            usuario_id=usuario.id,
            token_hash=hash_token,
            expires_at=datetime.now(UTC) + timedelta(minutes=30),
        )

        repository.invalidar_resets_de(usuario.id)

        assert repository.buscar_reset(hash_token).used_at is not None


class TestAuditoria:
    def test_registra_y_lista_eventos(self, repository):
        email = _email()
        repository.registrar_evento(
            accion="test_evento",
            exito=True,
            email=email,
            ip="127.0.0.1",
            user_agent="pytest",
            detalle={"origen": "integracion"},
        )

        eventos, total = repository.listar_eventos(offset=0, limit=10)

        assert total >= 1
        assert any(evento.email == email for evento in eventos)

    def test_rol_invalido_lo_rechaza_la_base(self, pool):
        import psycopg

        with pytest.raises(psycopg.errors.CheckViolation):
            with pool.connection() as conn:
                conn.execute(
                    "INSERT INTO usuarios (email, nombre, password_hash, rol) "
                    "VALUES (%s, 'X', 'h', 'root')",
                    (_email(),),
                )


class TestRetencion:
    """La depuración usa plazos enormes: solo toca las filas antiguas del test."""

    def test_borra_lo_antiguo_e_inservible_y_conserva_lo_vivo(self, repository, pool):
        usuario = repository.crear_usuario(
            email=_email(), nombre="Retención", password_hash="h", rol=Rol.ANALISTA
        )
        antiguo = datetime.now(UTC) - timedelta(days=40_000)
        futuro = datetime.now(UTC) + timedelta(days=1)
        with pool.connection() as conn:
            conn.execute(
                "INSERT INTO auth_eventos (accion, exito, email, created_at) "
                "VALUES ('login', true, %s, %s)",
                (f"retencion-{usuario.id}@licitdata.test", antiguo),
            )
            conn.execute(
                "INSERT INTO refresh_tokens (usuario_id, token_hash, expires_at, revoked_at) "
                "VALUES (%s, %s, %s, %s)",
                (usuario.id, uuid4().hex + uuid4().hex, antiguo, antiguo),
            )
            conn.execute(
                "INSERT INTO refresh_tokens (usuario_id, token_hash, expires_at) "
                "VALUES (%s, %s, %s)",
                (usuario.id, uuid4().hex + uuid4().hex, futuro),
            )

        borrados = repository.depurar(eventos_dias=36_500, tokens_dias=36_500)

        assert borrados["auth_eventos"] >= 1
        assert borrados["refresh_tokens"] >= 1
        with pool.connection() as conn:
            vivos = conn.execute(
                "SELECT count(*) FROM refresh_tokens WHERE usuario_id = %s", (usuario.id,)
            ).fetchone()
        assert vivos is not None and vivos[0] == 1


class TestGestionDeSesiones:
    def _sesion(self, repository, usuario_id, sesion_id):
        repository.crear_refresh(
            usuario_id=usuario_id,
            token_hash=uuid4().hex + uuid4().hex,
            expires_at=datetime.now(UTC) + timedelta(days=1),
            user_agent="pytest",
            ip="127.0.0.1",
            sesion_id=sesion_id,
        )
        return sesion_id

    def test_lista_revoca_y_conserva_la_indicada(self, repository):
        usuario = repository.crear_usuario(
            email=_email(), nombre="Sesiones", password_hash="h", rol=Rol.ANALISTA
        )
        ajeno = repository.crear_usuario(
            email=_email(), nombre="Ajeno", password_hash="h", rol=Rol.ANALISTA
        )
        a, b, c = (self._sesion(repository, usuario.id, uuid4()) for _ in range(3))
        de_otro = self._sesion(repository, ajeno.id, uuid4())

        assert {s.id for s in repository.listar_sesiones(usuario.id)} == {a, b, c}
        assert repository.revocar_sesion(usuario.id, de_otro) is False
        assert repository.revocar_sesion(usuario.id, a) is True
        assert repository.revocar_sesion(usuario.id, a) is False
        assert repository.revocar_sesiones_excepto(usuario.id, b) == 1
        assert [s.id for s in repository.listar_sesiones(usuario.id)] == [b]
        assert len(repository.listar_sesiones(ajeno.id)) == 1
