"""Contrato HTTP de documentos bajo demanda."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.documentos.api.router import get_extractor, get_service
from licitdata.modules.documentos.application.service import DocumentosService
from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.models import Rol, Usuario

from .fakes.analisis import FakeExtractor
from .fakes.documentos import (
    FakeAlmacenamiento,
    FakeDocumentosRepository,
    FakeFuenteDocumentos,
)


@pytest.fixture
def servicio() -> DocumentosService:
    return DocumentosService(
        FakeFuenteDocumentos(),
        FakeDocumentosRepository(),
        FakeAlmacenamiento(),
        hosts_permitidos=("example.test",),
    )


@pytest.fixture
def api(servicio):
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: Usuario(
        id=uuid4(), email="ana@example.com", nombre="Ana", rol=Rol.ANALISTA, activo=True
    )
    app.dependency_overrides[get_service] = lambda: servicio
    app.dependency_overrides[get_extractor] = lambda: FakeExtractor()
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_lista_vacia(api):
    response = api.get("/api/v1/licitaciones/TEST-001/documentos")

    assert response.status_code == 200
    assert response.json()["items"] == []


def test_sincroniza_descarga_y_lista(api, monkeypatch):
    monkeypatch.setattr(
        "licitdata.modules.documentos.application.service.leer_documento",
        lambda *a, **k: b"%PDF-1.4 contenido",
    )

    respuesta = api.post("/api/v1/licitaciones/TEST-001/documentos/sincronizar")

    assert respuesta.status_code == 202
    assert respuesta.json()["indexados"] == 1

    listado = api.get("/api/v1/licitaciones/TEST-001/documentos").json()
    assert len(listado["items"]) == 1
    assert listado["items"][0]["estado"] == "listo"
    assert listado["items"][0]["descargaUrl"].endswith("/archivo")


def test_descarga_archivo(api, monkeypatch):
    monkeypatch.setattr(
        "licitdata.modules.documentos.application.service.leer_documento",
        lambda *a, **k: b"%PDF-1.4 contenido",
    )
    api.post("/api/v1/licitaciones/TEST-001/documentos/sincronizar")

    documento_id = api.get(
        "/api/v1/licitaciones/TEST-001/documentos"
    ).json()["items"][0]["id"]

    respuesta = api.get(
        f"/api/v1/licitaciones/TEST-001/documentos/{documento_id}/archivo"
    )

    assert respuesta.status_code == 200
    assert respuesta.content == b"%PDF-1.4 contenido"
    assert "attachment" in respuesta.headers["content-disposition"]


def test_licitacion_inexistente(api):
    assert api.get("/api/v1/licitaciones/NO-EXISTE/documentos").status_code == 404


def test_requiere_autenticacion():
    app = create_app()
    with TestClient(app) as client:
        response = client.get("/api/v1/licitaciones/TEST-001/documentos")

    assert response.status_code == 401


def test_sube_documento_manual(api, servicio):
    respuesta = api.post(
        "/api/v1/licitaciones/TEST-001/documentos",
        files={"archivo": ("pliego.pdf", b"%PDF-1.4 manual", "application/pdf")},
    )

    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo["nombre"] == "pliego.pdf"
    assert cuerpo["origen"] == "manual"
    assert cuerpo["estado"] == "listo"

    listado = api.get("/api/v1/licitaciones/TEST-001/documentos").json()
    assert any(item["origen"] == "manual" for item in listado["items"])


def test_rechaza_extension_no_soportada_en_api(api):
    respuesta = api.post(
        "/api/v1/licitaciones/TEST-001/documentos",
        files={"archivo": ("malware.exe", b"MZ", "application/octet-stream")},
    )

    assert respuesta.status_code == 400
