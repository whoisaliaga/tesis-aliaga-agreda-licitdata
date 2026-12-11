"""Probes de regresión de identidad (S4-S8, S10)."""
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.identidad.api.dependencies import get_service
from licitdata.modules.identidad.application.service import IdentidadService
from licitdata.modules.identidad.domain.errors import (
    NoAutenticado,
    PermisoDenegado,
    ReglaNegocio,
)
from licitdata.modules.identidad.domain.models import Rol
from licitdata.shared.config import Settings, get_settings
from licitdata.shared.security import decodificar_access_token

from .fakes.identidad import FakeHasher, FakeIdentidadRepository, FakeNotificador

PASSWORD = "ClaveSegura2026"


@pytest.fixture
def repo() -> FakeIdentidadRepository:
    return FakeIdentidadRepository()


def _api(repo, notificador=None, raise_server_exceptions=True):
    service = IdentidadService(
        repo, FakeHasher(), notificador or FakeNotificador(), get_settings()
    )
    app = create_app()
    app.dependency_overrides[get_service] = lambda: service
    return TestClient(app, raise_server_exceptions=raise_server_exceptions)


def _login(api, email="ana@example.com", password=PASSWORD):
    return api.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_logout_borra_cookie_S4_S10(repo):
    repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)

    with _api(repo) as api:
        assert "licitdata_refresh=" in _login(api).headers["set-cookie"]
        logout = api.post("/api/v1/auth/logout")

    assert logout.status_code == 204
    assert "licitdata_refresh=" in logout.headers.get("set-cookie", "")


def test_jwt_reglas_S4():
    settings = get_settings()
    now = datetime.now(UTC)
    base = {
        "sub": "00000000-0000-0000-0000-000000000001",
        "email": "ana@example.com",
        "rol": "analista",
        "type": "access",
        "iss": "licitdata",
        "aud": "licitdata-api",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=15)).timestamp()),
    }

    assert decodificar_access_token(jwt.encode(base, settings.jwt_secret, algorithm="HS256"))
    assert not decodificar_access_token(
        jwt.encode({**base, "type": "refresh"}, settings.jwt_secret, algorithm="HS256")
    )
    assert not decodificar_access_token(
        jwt.encode({**base, "iss": "otro"}, settings.jwt_secret, algorithm="HS256")
    )
    assert not decodificar_access_token(
        jwt.encode(base, "otro-secreto-de-32-caracteres-xxxx", algorithm="HS256")
    )
    assert not decodificar_access_token(
        jwt.encode({**base, "aud": "otra-api"}, settings.jwt_secret, algorithm="HS256")
    )


def test_reuso_fuera_de_gracia_revoca_todas_S5(repo):
    settings = Settings(
        jwt_secret=get_settings().jwt_secret, refresh_reuse_grace_seconds=0
    )
    service = IdentidadService(repo, FakeHasher(), FakeNotificador(), settings)
    usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)

    primera = service.login(email=usuario.email, password=PASSWORD, ip=None, user_agent=None)
    segunda = service.login(email=usuario.email, password=PASSWORD, ip=None, user_agent=None)
    service.refresh(token=primera.refresh_token, ip=None, user_agent=None)

    with pytest.raises(NoAutenticado):
        service.refresh(token=primera.refresh_token, ip=None, user_agent=None)

    assert repo.sesiones_activas(usuario.id) == 0
    with pytest.raises(NoAutenticado):
        service.refresh(token=segunda.refresh_token, ip=None, user_agent=None)


def test_reuso_dentro_de_gracia_no_revoca_otras_pestanas_S5(repo):
    service = IdentidadService(repo, FakeHasher(), FakeNotificador(), get_settings())
    usuario = repo.agregar(email="ana@example.com", password=PASSWORD, rol=Rol.ANALISTA)

    primera = service.login(email=usuario.email, password=PASSWORD, ip=None, user_agent=None)
    segunda = service.login(email=usuario.email, password=PASSWORD, ip=None, user_agent=None)
    service.refresh(token=primera.refresh_token, ip=None, user_agent=None)

    with pytest.raises(NoAutenticado):
        service.refresh(token=primera.refresh_token, ip=None, user_agent=None)

    assert repo.sesiones_activas(usuario.id) == 2
    assert segunda.refresh_token


def test_jerarquia_y_autoservicio_S8(repo):
    admin = repo.agregar(email="admin@example.com", password=PASSWORD, rol=Rol.ADMIN)
    otro_admin = repo.agregar(email="admin2@example.com", password=PASSWORD, rol=Rol.ADMIN)
    root = repo.agregar(email="root@example.com", password=PASSWORD, rol=Rol.SUPERADMIN)
    service = IdentidadService(repo, FakeHasher(), FakeNotificador(), get_settings())

    with pytest.raises(PermisoDenegado):
        service.cambiar_rol(actor=admin, usuario_id=otro_admin.id, rol="analista")
    with pytest.raises(PermisoDenegado):
        service.cambiar_estado(actor=admin, usuario_id=root.id, activo=False)
    with pytest.raises(ReglaNegocio):
        service.cambiar_rol(actor=root, usuario_id=root.id, rol="analista")
    with pytest.raises(ReglaNegocio):
        service.cambiar_estado(actor=root, usuario_id=root.id, activo=False)
