"""Segundo factor TOTP en el login y en el ciclo de vida."""
import pytest

from licitdata.modules.identidad.application.service import IdentidadService
from licitdata.modules.identidad.domain.errors import CredencialesInvalidas, ReglaNegocio
from licitdata.modules.identidad.domain.models import DesafioMFA, Rol
from licitdata.shared import totp
from licitdata.shared.config import get_settings

from .fakes.identidad import FakeHasher, FakeIdentidadRepository, FakeNotificador

PASSWORD = "ClaveSegura2026"


@pytest.fixture
def repo() -> FakeIdentidadRepository:
    return FakeIdentidadRepository()


@pytest.fixture
def service(repo) -> IdentidadService:
    return IdentidadService(repo, FakeHasher(), FakeNotificador(), get_settings())


def _habilitar(service, repo, usuario) -> str:
    secreto, uri = service.configurar_mfa(usuario_id=usuario.id)
    assert uri.startswith("otpauth://")
    service.confirmar_mfa(usuario_id=usuario.id, codigo=totp.codigo(secreto))
    assert repo.mfa_habilitado(usuario.id)
    return secreto


def test_configurar_no_habilita_hasta_confirmar(service, repo):
    usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ADMIN)

    service.configurar_mfa(usuario_id=usuario.id)

    assert not repo.mfa_habilitado(usuario.id)


def test_confirmar_con_codigo_invalido_no_habilita(service, repo):
    usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ADMIN)
    secreto, _ = service.configurar_mfa(usuario_id=usuario.id)

    with pytest.raises(ReglaNegocio):
        service.confirmar_mfa(usuario_id=usuario.id, codigo="000000")

    assert not repo.mfa_habilitado(usuario.id)


def test_login_con_mfa_devuelve_desafio_y_luego_sesion(service, repo):
    usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ADMIN)
    secreto = _habilitar(service, repo, usuario)

    desafio = service.login(
        email="ana@example.com", password=PASSWORD, ip="127.0.0.1", user_agent="pytest"
    )

    assert isinstance(desafio, DesafioMFA)
    sesion = service.login_mfa(
        challenge=desafio.challenge,
        codigo=totp.codigo(secreto),
        ip="127.0.0.1",
        user_agent="pytest",
    )
    assert sesion.usuario.id == usuario.id
    assert sesion.access_token


def test_login_mfa_con_codigo_invalido_falla(service, repo):
    usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ADMIN)
    _habilitar(service, repo, usuario)
    desafio = service.login(
        email="ana@example.com", password=PASSWORD, ip="127.0.0.1", user_agent="pytest"
    )

    with pytest.raises(CredencialesInvalidas):
        service.login_mfa(
            challenge=desafio.challenge,
            codigo="000000",
            ip="127.0.0.1",
            user_agent="pytest",
        )


def test_deshabilitar_exige_la_contrasena(service, repo):
    usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ADMIN)
    _habilitar(service, repo, usuario)

    with pytest.raises(CredencialesInvalidas):
        service.deshabilitar_mfa(usuario_id=usuario.id, password="incorrecta")

    service.deshabilitar_mfa(usuario_id=usuario.id, password=PASSWORD)
    assert not repo.mfa_habilitado(usuario.id)
