"""Caso de uso y contrato de notificaciones."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.errors import ReglaNegocio
from licitdata.modules.identidad.domain.models import Rol, Usuario
from licitdata.modules.notificaciones.api.router import get_service
from licitdata.modules.notificaciones.application.service import NotificacionesService

from .fakes.notificaciones import FakeNotificacionesRepository


def _servicio():
    repo = FakeNotificacionesRepository()
    return NotificacionesService(repo), repo


def test_preferencia_por_defecto():
    servicio, _ = _servicio()
    preferencia = servicio.preferencia(uuid4())

    assert preferencia.dias_antes == [5, 3, 1]
    assert preferencia.alcance == "ambas"


def test_actualizar_preferencia_valida():
    servicio, _ = _servicio()

    with pytest.raises(ReglaNegocio):
        servicio.actualizar_preferencia(uuid4(), dias_antes=[2], alcance="ambas")
    with pytest.raises(ReglaNegocio):
        servicio.actualizar_preferencia(uuid4(), dias_antes=[5], alcance="todos")

    preferencia = servicio.actualizar_preferencia(
        uuid4(), dias_antes=[1, 5, 5], alcance="seguidas"
    )
    assert preferencia.dias_antes == [5, 1]


def test_generar_alertas_y_deduplicar():
    servicio, repo = _servicio()

    assert servicio.generar_alertas() == 3
    assert servicio.generar_alertas() == 0
    assert len(repo.notificaciones) == 3


def test_marcar_leidas():
    servicio, repo = _servicio()
    servicio.generar_alertas()

    assert servicio.no_leidas(repo.usuario_id) == 3
    assert servicio.marcar_todas(repo.usuario_id) == 3
    assert servicio.no_leidas(repo.usuario_id) == 0


@pytest.fixture
def api():
    servicio, repo = _servicio()
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: Usuario(
        id=repo.usuario_id,
        email="ana@example.com",
        nombre="Ana",
        rol=Rol.ANALISTA,
        activo=True,
    )
    app.dependency_overrides[get_service] = lambda: servicio
    with TestClient(app) as client:
        yield client, servicio, repo
    app.dependency_overrides.clear()


def test_api_listar_y_marcar(api):
    client, servicio, _ = api
    servicio.generar_alertas()

    listado = client.get("/api/v1/notificaciones")
    assert listado.status_code == 200
    assert listado.json()["totalRecords"] == 3
    assert listado.json()["noLeidas"] == 3

    assert client.post("/api/v1/notificaciones/leer-todas").json()["actualizadas"] == 3
    assert client.get("/api/v1/notificaciones/no-leidas/count").json()["noLeidas"] == 0


def test_api_preferencias(api):
    client, _, _ = api

    assert client.get("/api/v1/notificaciones/preferencias").json()["diasAntes"] == [5, 3, 1]

    respuesta = client.put(
        "/api/v1/notificaciones/preferencias",
        json={"diasAntes": [1, 3], "alcance": "seguidas", "canal": "in-app"},
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["diasAntes"] == [3, 1]
    assert respuesta.json()["alcance"] == "seguidas"


def test_api_marcar_una(api):
    client, servicio, repo = api
    servicio.generar_alertas()
    notificacion_id = repo.notificaciones[0].id

    assert client.post(f"/api/v1/notificaciones/{notificacion_id}/leer").status_code == 204
    assert client.get("/api/v1/notificaciones/no-leidas/count").json()["noLeidas"] == 2
