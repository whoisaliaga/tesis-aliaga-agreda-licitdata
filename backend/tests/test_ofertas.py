"""Caso de uso y contrato de oferentes."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.models import Rol, Usuario
from licitdata.modules.ofertas.api.router import get_service
from licitdata.modules.ofertas.application.service import OfertasService
from licitdata.shared.errors import NotFoundError

from .fakes.ofertas import FakeFuenteOfertas, FakeOfertasRepository, oferente


def _servicio(datos=None):
    repo = FakeOfertasRepository()
    fuente = FakeFuenteOfertas(datos)
    return OfertasService(fuente, repo), repo, fuente


def test_sincroniza_y_normaliza_nit():
    servicio, repo, _ = _servicio(
        {"TEST-001": [oferente(), oferente(nit="", nombre="CONSORCIO X")]}
    )

    assert servicio.sincronizar_codigos(["TEST-001"]) == 2

    nit_sintetico = next(nit for nit in repo.ofertas[1] if nit.startswith("UT-"))
    assert nit_sintetico
    assert repo.contadores[1] == 2


def test_sincroniza_alcance():
    servicio, repo, _ = _servicio()

    assert servicio.sincronizar_alcance() == 1
    assert repo.contadores[1] == 1


def test_listar_inexistente():
    servicio, _, _ = _servicio()

    with pytest.raises(NotFoundError):
        servicio.listar("NO-EXISTE")


def test_cierra_fuente():
    servicio, _, fuente = _servicio()
    servicio.cerrar()

    assert fuente.cerrada is True


@pytest.fixture
def api():
    servicio, _, _ = _servicio()
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: Usuario(
        id=uuid4(), email="ana@example.com", nombre="Ana", rol=Rol.ANALISTA, activo=True
    )
    app.dependency_overrides[get_service] = lambda: servicio
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_api_lista_y_sincroniza(api):
    assert api.get("/api/v1/licitaciones/TEST-001/oferentes").json()["items"] == []

    respuesta = api.post("/api/v1/licitaciones/TEST-001/oferentes/sincronizar")
    assert respuesta.status_code == 200
    assert respuesta.json()["sincronizados"] == 1

    listado = api.get("/api/v1/licitaciones/TEST-001/oferentes").json()
    assert listado["items"][0]["nit"] == "900123"
    assert listado["items"][0]["nombre"] == "PROVEEDOR UNO"


def test_api_inexistente(api):
    assert api.get("/api/v1/licitaciones/NO-EXISTE/oferentes").status_code == 404


def test_api_requiere_auth():
    app = create_app()
    with TestClient(app) as client:
        assert client.get("/api/v1/licitaciones/TEST-001/oferentes").status_code == 401
