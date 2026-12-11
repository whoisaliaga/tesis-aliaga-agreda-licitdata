"""Matriz rol × endpoint: administración y rutas privadas con servicio en memoria."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.identidad.api.dependencies import get_service
from licitdata.modules.identidad.application.service import IdentidadService
from licitdata.modules.identidad.domain.models import Rol
from licitdata.shared.config import get_settings

from .fakes.documentos import FakeAlmacenamiento
from .fakes.identidad import FakeHasher, FakeIdentidadRepository, FakeNotificador

pytestmark = pytest.mark.integration

PASSWORD = "ClaveSegura2026"
ID = uuid4()

ENDPOINTS_ADMIN = [
    ("GET", "/api/v1/admin/usuarios", None),
    ("POST", "/api/v1/admin/usuarios", {
        "email": "nuevo@example.com", "nombre": "Nuevo", "password": PASSWORD + "xx", "rol": "analista",
    }),
    ("PATCH", f"/api/v1/admin/usuarios/{ID}/estado", {"activo": False}),
    ("PATCH", f"/api/v1/admin/usuarios/{ID}/rol", {"rol": "analista"}),
    ("GET", "/api/v1/admin/logs", None),
]

ENDPOINTS_PRIVADOS = [
    "/api/v1/usuarios/me",
    "/api/v1/usuarios/me/avatar",
    "/api/v1/licitaciones",
    "/api/v1/notificaciones",
]


@pytest.fixture
def repo() -> FakeIdentidadRepository:
    return FakeIdentidadRepository()


@pytest.fixture
def api(repo):
    service = IdentidadService(
        repo, FakeHasher(), FakeNotificador(), get_settings(), FakeAlmacenamiento()
    )
    app = create_app()
    app.dependency_overrides[get_service] = lambda: service
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def _headers(api, repo, rol: Rol) -> dict[str, str]:
    email = f"{rol.value}@example.com"
    repo.agregar(email=email, password=PASSWORD, rol=rol)
    token = api.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}).json()[
        "accessToken"
    ]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("metodo,ruta,cuerpo", ENDPOINTS_ADMIN)
@pytest.mark.parametrize("rol", [Rol.ANALISTA])
def test_roles_sin_privilegio_reciben_403_en_administracion(api, repo, rol, metodo, ruta, cuerpo):
    respuesta = api.request(metodo, ruta, json=cuerpo, headers=_headers(api, repo, rol))

    assert respuesta.status_code == 403
    assert respuesta.json()["error"]["code"] == "forbidden"


@pytest.mark.parametrize("metodo,ruta,cuerpo", ENDPOINTS_ADMIN)
def test_sin_token_recibe_401_en_administracion(api, metodo, ruta, cuerpo):
    respuesta = api.request(metodo, ruta, json=cuerpo)

    assert respuesta.status_code == 401


@pytest.mark.parametrize("ruta", ENDPOINTS_PRIVADOS)
def test_rutas_privadas_exigen_sesion(api, ruta):
    assert api.get(ruta).status_code == 401


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.SUPERADMIN])
def test_admin_y_superadmin_listan_usuarios(api, repo, rol):
    respuesta = api.get("/api/v1/admin/usuarios", headers=_headers(api, repo, rol))

    assert respuesta.status_code == 200
    assert "items" in respuesta.json()


def test_token_manipulado_es_rechazado(api, repo):
    headers = _headers(api, repo, Rol.ADMIN)
    token = headers["Authorization"].split(" ")[1]
    falso = {"Authorization": f"Bearer {token[:-4]}AAAA"}

    assert api.get("/api/v1/admin/usuarios", headers=falso).status_code == 401
