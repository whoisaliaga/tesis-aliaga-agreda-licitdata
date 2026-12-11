"""Salud del servicio y envelope uniforme de errores."""
from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.identidad.domain.models import Rol, Usuario


class PoolFalso:
    def __init__(self, falla: bool = False) -> None:
        self.falla = falla

    @contextmanager
    def connection(self):
        if self.falla:
            raise RuntimeError("sin conexión")
        yield self

    def execute(self, *_args, **_kwargs):
        return [1]


def test_health_responde():
    with TestClient(create_app()) as api:
        respuesta = api.get("/health")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"status": "ok"}


def test_ready_con_base(monkeypatch):
    monkeypatch.setattr("licitdata.shared.health.get_pool", lambda: PoolFalso())

    with TestClient(create_app()) as api:
        respuesta = api.get("/health/ready")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"status": "ready"}


def test_ready_sin_base(monkeypatch):
    monkeypatch.setattr("licitdata.shared.health.get_pool", lambda: PoolFalso(falla=True))

    with TestClient(create_app()) as api:
        respuesta = api.get("/health/ready")

    assert respuesta.status_code == 503
    assert respuesta.json() == {"status": "unavailable"}


def test_ruta_inexistente_envelope():
    with TestClient(create_app()) as api:
        respuesta = api.get("/api/v1/no-existe")

    assert respuesta.status_code == 404
    assert respuesta.json()["error"]["code"] == "not_found"
    assert set(respuesta.json()["error"]) >= {"code", "message", "details"}


def test_requiere_autenticacion():
    app = create_app()
    with TestClient(app) as api:
        respuesta = api.get("/api/v1/licitaciones/NO-EXISTE")

    assert respuesta.status_code == 401


def test_validacion_no_reexpone_el_input():
    app = create_app()
    app.dependency_overrides[__import__(
        "licitdata.modules.identidad.api.dependencies",
        fromlist=["get_current_user"],
    ).get_current_user] = lambda: Usuario(
        id=uuid4(),
        email="ana@example.com",
        nombre="Ana",
        rol=Rol.SUPERADMIN,
        activo=True,
    )
    with TestClient(app) as api:
        respuesta = api.post(
            "/api/v1/auth/reset-password",
            json={
                "token": 12345,
                "nuevaPassword": "ClaveSegura2026",
                "secreto": "no-debe-salir",
            },
        )

    assert respuesta.status_code == 422
    assert "no-debe-salir" not in respuesta.text
    assert respuesta.json()["error"]["code"] == "validation_error"
