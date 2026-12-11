"""Casos de uso de identidad con dobles en memoria."""
from datetime import UTC, datetime, timedelta

import pytest

from licitdata.modules.identidad.application.service import IdentidadService
from licitdata.modules.identidad.domain.errors import (
    Conflicto,
    CredencialesInvalidas,
    NoAutenticado,
    PermisoDenegado,
    ReglaNegocio,
    TokenInvalido,
)
from licitdata.modules.identidad.domain.models import Rol
from licitdata.shared.config import get_settings
from licitdata.shared.errors import NotFoundError
from licitdata.shared.security import hash_token

from .fakes.identidad import FakeHasher, FakeIdentidadRepository, FakeNotificador

PASSWORD = "ClaveSegura2026"


@pytest.fixture
def repo() -> FakeIdentidadRepository:
    return FakeIdentidadRepository()


@pytest.fixture
def notificador() -> FakeNotificador:
    return FakeNotificador()


@pytest.fixture
def service(repo, notificador) -> IdentidadService:
    return IdentidadService(repo, FakeHasher(), notificador, get_settings())


def _login(service: IdentidadService, email: str, password: str = PASSWORD):
    return service.login(email=email, password=password, ip="127.0.0.1", user_agent="pytest")


class TestLogin:
    def test_login_correcto_emite_sesion(self, service, repo):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)

        sesion = _login(service, "ana@example.com")

        assert sesion.usuario.id == usuario.id
        assert sesion.access_token
        assert sesion.refresh_token
        assert repo.sesiones_activas(usuario.id) == 1
        assert repo.usuarios[usuario.id].ultimo_login is not None

    def test_credenciales_invalidas(self, service, repo):
        repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)

        with pytest.raises(CredencialesInvalidas):
            _login(service, "ana@example.com", "incorrecta")

        assert repo.eventos[-1].exito is False

    def test_usuario_inactivo_no_entra(self, service, repo):
        repo.agregar(
            email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA, activo=False
        )

        with pytest.raises(CredencialesInvalidas):
            _login(service, "ana@example.com")

    def test_email_inexistente_no_crea_sesion(self, service, repo):
        with pytest.raises(CredencialesInvalidas):
            _login(service, "nadie@example.com")

        assert repo.eventos[-1].exito is False


class TestRefresh:
    def test_rotacion_invalida_el_anterior(self, service, repo):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)
        primera = _login(service, "ana@example.com")

        segunda = service.refresh(token=primera.refresh_token, ip=None, user_agent=None)

        assert segunda.refresh_token != primera.refresh_token
        with pytest.raises(NoAutenticado):
            service.refresh(token=primera.refresh_token, ip=None, user_agent=None)
        # Dentro de la ventana de gracia no se revocan las demás sesiones.
        assert repo.sesiones_activas(usuario.id) == 1

    def test_token_inexistente(self, service):
        with pytest.raises(NoAutenticado):
            service.refresh(token="inventado", ip=None, user_agent=None)

    def test_logout_no_se_confunde_con_robo(self, service, repo):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)
        primera = _login(service, "ana@example.com")
        segunda = _login(service, "ana@example.com")

        service.logout(token=primera.refresh_token, ip=None, user_agent=None)

        with pytest.raises(NoAutenticado):
            service.refresh(token=primera.refresh_token, ip=None, user_agent=None)

        assert repo.sesiones_activas(usuario.id) == 1
        assert not any(evento.accion == "refresh_reuse" for evento in repo.eventos)
        assert segunda.refresh_token

    def test_sin_cookie(self, service):
        with pytest.raises(NoAutenticado):
            service.refresh(token=None, ip=None, user_agent=None)

    def test_usuario_desactivado_no_refresca(self, service, repo):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)
        sesion = _login(service, "ana@example.com")
        repo.actualizar_estado(usuario.id, False)

        with pytest.raises(NoAutenticado):
            service.refresh(token=sesion.refresh_token, ip=None, user_agent=None)


class TestSesiones:
    def test_lista_las_vivas_y_marca_la_actual(self, service, repo):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)
        _login(service, "ana@example.com")
        actual = _login(service, "ana@example.com")

        sesiones = service.listar_sesiones(usuario_id=usuario.id, token_actual=actual.refresh_token)

        assert len(sesiones) == 2
        assert [s.actual for s in sesiones].count(True) == 1
        # La sesión se identifica con su `sesion_id`, que sobrevive a la rotación.
        assert next(s for s in sesiones if s.actual).id == actual.sesion_id

    def test_revoca_una_propia_y_no_la_ajena(self, service, repo):
        ana = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)
        luis = repo.agregar(email="luis@example.com", password=PASSWORD, rol=Rol.ANALISTA)
        de_ana = _login(service, "ana@example.com")
        de_luis = _login(service, "luis@example.com")

        service.revocar_sesion(usuario_id=ana.id, sesion_id=de_ana.sesion_id, ip=None, user_agent=None)

        assert repo.sesiones_activas(ana.id) == 0
        with pytest.raises(NotFoundError):
            service.revocar_sesion(
                usuario_id=ana.id, sesion_id=de_luis.sesion_id, ip=None, user_agent=None
            )
        assert repo.sesiones_activas(luis.id) == 1

    def test_revocar_otras_conserva_la_actual(self, service, repo):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)
        _login(service, "ana@example.com")
        _login(service, "ana@example.com")
        actual = _login(service, "ana@example.com")

        cerradas = service.revocar_otras_sesiones(
            usuario_id=usuario.id, token_actual=actual.refresh_token, ip=None, user_agent=None
        )

        assert cerradas == 2
        assert repo.sesiones_activas(usuario.id) == 1

    def test_revocar_otras_sin_sesion_actual_no_cierra_nada(self, service, repo):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)
        _login(service, "ana@example.com")

        with pytest.raises(NoAutenticado):
            service.revocar_otras_sesiones(
                usuario_id=usuario.id, token_actual=None, ip=None, user_agent=None
            )
        assert repo.sesiones_activas(usuario.id) == 1


class TestRecuperacion:
    def test_flujo_completo(self, service, repo, notificador):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)
        _login(service, "ana@example.com")

        service.olvide_password(email="ana@example.com", ip=None)
        token = notificador.enviados[0]["token"]

        service.restablecer_password(
            token=token, nueva_password="NuevaClave2026", ip=None
        )

        assert repo.hashes[usuario.id] == "hash::NuevaClave2026"
        assert repo.sesiones_activas(usuario.id) == 0
        with pytest.raises(TokenInvalido):
            service.restablecer_password(
                token=token, nueva_password="OtraClave2026", ip=None
            )

    def test_email_inexistente_no_revela_y_no_envia(self, service, notificador):
        service.olvide_password(email="nadie@example.com", ip=None)

        assert notificador.enviados == []

    def test_nombre_demasiado_largo(self, service, repo):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)

        with pytest.raises(ReglaNegocio):
            service.actualizar_perfil(usuario_id=usuario.id, nombre="x" * 201)

    def test_token_expirado(self, service, repo):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)
        repo.crear_reset(
            usuario_id=usuario.id,
            token_hash=hash_token("expirado"),
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )

        with pytest.raises(TokenInvalido):
            service.restablecer_password(
                token="expirado", nueva_password="NuevaClave2026", ip=None
            )


class TestPassword:
    def test_cambio_revoca_sesiones(self, service, repo):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)
        _login(service, "ana@example.com")

        service.cambiar_password(
            usuario_id=usuario.id,
            password_actual=PASSWORD,
            password_nueva="NuevaClave2026",
        )

        assert repo.sesiones_activas(usuario.id) == 0
        assert repo.hashes[usuario.id] == "hash::NuevaClave2026"

    def test_actual_no_coincide(self, service, repo):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)

        with pytest.raises(CredencialesInvalidas):
            service.cambiar_password(
                usuario_id=usuario.id,
                password_actual="incorrecta",
                password_nueva="NuevaClave2026",
            )

    def test_no_puede_repetir_la_actual(self, service, repo):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)

        with pytest.raises(ReglaNegocio):
            service.cambiar_password(
                usuario_id=usuario.id,
                password_actual=PASSWORD,
                password_nueva=PASSWORD,
            )


class TestAdministracion:
    def test_admin_crea_usuario_simple(self, service, repo):
        admin = repo.agregar(email="admin@example.com", password=PASSWORD, rol=Rol.ADMIN)

        creado = service.crear_usuario(
            actor=admin,
            email="nuevo@example.com",
            nombre="Nuevo",
            password=PASSWORD,
            rol="analista",
        )

        assert creado.rol is Rol.ANALISTA

    def test_admin_no_crea_privilegiados(self, service, repo):
        admin = repo.agregar(email="admin@example.com", password=PASSWORD, rol=Rol.ADMIN)

        with pytest.raises(PermisoDenegado):
            service.crear_usuario(
                actor=admin,
                email="otro@example.com",
                nombre="Otro",
                password=PASSWORD,
                rol="admin",
            )

    def test_analista_no_administra(self, service, repo):
        analista = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)

        with pytest.raises(PermisoDenegado):
            service.crear_usuario(
                actor=analista,
                email="otro@example.com",
                nombre="Otro",
                password=PASSWORD,
                rol="analista",
            )

    def test_no_puede_cambiar_su_propio_rol(self, service, repo):
        superadmin = repo.agregar(
            email="root@example.com", password=PASSWORD, rol=Rol.SUPERADMIN
        )

        with pytest.raises(ReglaNegocio, match="propio rol"):
            service.cambiar_rol(
                actor=superadmin, usuario_id=superadmin.id, rol="analista"
            )

    def test_no_puede_desactivarse_a_si_mismo(self, service, repo):
        superadmin = repo.agregar(
            email="root@example.com", password=PASSWORD, rol=Rol.SUPERADMIN
        )

        with pytest.raises(ReglaNegocio, match="propio estado"):
            service.cambiar_estado(
                actor=superadmin, usuario_id=superadmin.id, activo=False
            )

    def test_superadmin_cambia_rol_y_revoca_sesiones(self, service, repo):
        superadmin = repo.agregar(
            email="root@example.com", password=PASSWORD, rol=Rol.SUPERADMIN
        )
        analista = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)
        _login(service, "ana@example.com")

        actualizado = service.cambiar_rol(
            actor=superadmin, usuario_id=analista.id, rol="admin"
        )

        assert actualizado.rol is Rol.ADMIN
        assert repo.sesiones_activas(analista.id) == 0

    def test_email_duplicado(self, service, repo):
        admin = repo.agregar(email="admin@example.com", password=PASSWORD, rol=Rol.ADMIN)
        repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)

        with pytest.raises(Conflicto):
            service.crear_usuario(
                actor=admin,
                email="ana@example.com",
                nombre="Otra",
                password=PASSWORD,
                rol="analista",
            )

    def test_password_corta_al_crear(self, service, repo):
        admin = repo.agregar(email="admin@example.com", password=PASSWORD, rol=Rol.ADMIN)

        with pytest.raises(ReglaNegocio):
            service.crear_usuario(
                actor=admin,
                email="nuevo@example.com",
                nombre="Nuevo",
                password="corta",
                rol="analista",
            )


class TestPerfilYAvatar:
    def test_actualiza_campos_del_perfil(self, service, repo):
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)

        actualizado = service.actualizar_perfil(
            usuario_id=usuario.id,
            nombre="Ana María",
            cargo="CTO",
            telefono="3001234567",
            bio="Lidero tecnología",
        )

        assert actualizado.nombre == "Ana María"
        assert actualizado.cargo == "CTO"
        assert actualizado.telefono == "3001234567"
        assert actualizado.bio == "Lidero tecnología"

    def test_avatar_carga_y_elimina(self, repo):
        from .fakes.documentos import FakeAlmacenamiento

        almacenamiento = FakeAlmacenamiento()
        servicio = IdentidadService(
            repo, FakeHasher(), FakeNotificador(), get_settings(), almacenamiento
        )
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)

        actualizado = servicio.actualizar_avatar(
            usuario_id=usuario.id, contenido=b"imagen-png", content_type="image/png"
        )

        assert actualizado.tiene_avatar is True
        assert len(almacenamiento.objetos) == 1
        content_type, flujo = servicio.obtener_avatar(usuario.id)
        assert content_type == "image/png"
        assert b"".join(flujo) == b"imagen-png"

        servicio.eliminar_avatar(usuario.id)
        assert servicio.obtener_avatar(usuario.id) is None
        assert almacenamiento.objetos == {}

    def test_avatar_formato_invalido(self, repo):
        from .fakes.documentos import FakeAlmacenamiento

        servicio = IdentidadService(
            repo, FakeHasher(), FakeNotificador(), get_settings(), FakeAlmacenamiento()
        )
        usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)

        with pytest.raises(ReglaNegocio, match="Formato"):
            servicio.actualizar_avatar(
                usuario_id=usuario.id, contenido=b"x", content_type="text/plain"
            )
