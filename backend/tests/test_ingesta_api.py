"""Contrato HTTP de sincronización."""
from uuid import uuid4

from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.models import Rol, Usuario
from licitdata.modules.ingesta.api.router import get_service
from licitdata.modules.ingesta.application.service import IngestaService

from .fakes.ingesta import FakeFuente, FakeIngestaRepository


def _usuario(rol: Rol) -> Usuario:
    return Usuario(
        id=uuid4(), email="ana@example.com", nombre="Ana", rol=rol, activo=True
    )


def _app(repo: FakeIngestaRepository, rol: Rol) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: _usuario(rol)
    app.dependency_overrides[get_service] = lambda: IngestaService(FakeFuente([]), repo)
    return TestClient(app)


def test_admin_encola_sincronizacion():
    """La API encola: no ejecuta la ingesta dentro del proceso de la API."""
    repo = FakeIngestaRepository()

    with _app(repo, Rol.SUPERADMIN) as api:
        respuesta = api.post("/api/v1/admin/sincronizacion", json={})
        historial = api.get("/api/v1/admin/sincronizacion")

    assert respuesta.status_code == 202
    assert respuesta.json()["estado"] == "pendiente"
    assert historial.status_code == 200
    assert historial.json()["totalRecords"] == 1
    assert historial.json()["items"][0]["estado"] == "pendiente"
    # Nada se ejecutó: la sincronización quedó esperando al worker.
    assert repo.upsert_llamadas == 0


def test_no_admin_no_puede_disparar():
    repo = FakeIngestaRepository()

    with _app(repo, Rol.ANALISTA) as api:
        respuesta = api.post("/api/v1/admin/sincronizacion", json={})
        historial = api.get("/api/v1/admin/sincronizacion")

    assert respuesta.status_code == 403
    assert historial.status_code == 403
    assert repo.sincronizaciones == {}


def test_ventana_invalida_en_body():
    repo = FakeIngestaRepository()

    with _app(repo, Rol.SUPERADMIN) as api:
        respuesta = api.post(
            "/api/v1/admin/sincronizacion",
            json={"desde": "2026-02-01", "hasta": "2026-01-01"},
        )

    assert respuesta.status_code == 400
    assert respuesta.json()["error"]["code"] == "business_rule"


def test_encolar_mientras_hay_una_en_curso_es_permitido():
    """Encolar no es ejecutar: la sincronización espera turno en la cola."""
    repo = FakeIngestaRepository()
    repo.en_curso = True

    with _app(repo, Rol.SUPERADMIN) as api:
        respuesta = api.post("/api/v1/admin/sincronizacion", json={})

    assert respuesta.status_code == 202
    assert respuesta.json()["estado"] == "pendiente"
