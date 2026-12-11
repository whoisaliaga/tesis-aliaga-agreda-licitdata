"""Contrato HTTP del módulo de catálogos."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.models import Rol, Usuario


@pytest.fixture(autouse=True)
def _con_sesion(client):
    """Los catálogos exigen sesión: estas pruebas usan un analista."""
    client.app.dependency_overrides[get_current_user] = lambda: Usuario(
        id=uuid4(), email="analista@licitdata.test", nombre="Ana", rol=Rol.ANALISTA, activo=True
    )


def test_bundle_expone_todos_los_catalogos_en_camel_case(client):
    response = client.get("/api/v1/catalogos")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "estadosLicitacion",
        "tiposLicitacion",
        "monedas",
        "areasNegocio",
        "departamentos",
    }
    assert body["estadosLicitacion"][0] == {
        "codigo": 101,
        "nombre": "Presentación de oferta",
        "descripcion": None,
    }
    assert body["monedas"][0]["codigoIso"] == "COP"


def test_endpoints_individuales(client):
    casos = {
        "/api/v1/catalogos/estados-licitacion": 2,
        "/api/v1/catalogos/tipos-licitacion": 2,
        "/api/v1/catalogos/monedas": 2,
        "/api/v1/catalogos/areas-negocio": 1,
        "/api/v1/catalogos/departamentos": 2,
    }
    for url, cantidad in casos.items():
        response = client.get(url)
        assert response.status_code == 200, url
        assert len(response.json()) == cantidad, url


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_error_no_encontrado_usa_envelope_uniforme(client):
    response = client.get("/api/v1/no-existe")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert "message" in response.json()["error"]


@pytest.mark.parametrize(
    "url",
    [
        "/api/v1/catalogos",
        "/api/v1/catalogos/estados-licitacion",
        "/api/v1/catalogos/tipos-licitacion",
        "/api/v1/catalogos/monedas",
        "/api/v1/catalogos/areas-negocio",
        "/api/v1/catalogos/departamentos",
    ],
)
def test_sin_sesion_los_catalogos_responden_401(url):
    with TestClient(create_app()) as anonimo:
        assert anonimo.get(url).status_code == 401
