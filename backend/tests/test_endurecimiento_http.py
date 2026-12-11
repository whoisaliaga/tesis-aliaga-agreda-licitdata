"""Superficie HTTP: documentación y cabeceras de tiempos según el entorno."""
import pytest
from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.shared.config import get_settings

_SECRETO = "produccion-secreto-de-prueba-0123456789abcdef"


@pytest.fixture(autouse=True)
def _settings_frescas():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_en_local_se_publican_docs_y_tiempos():
    app = create_app()
    assert app.docs_url == "/docs"
    assert app.openapi_url == "/openapi.json"

    with TestClient(app) as cliente:
        respuesta = cliente.get("/health")

    assert "X-Process-Time-Ms" in respuesta.headers


def test_en_produccion_no_se_publican_docs_ni_tiempos(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET", _SECRETO)
    monkeypatch.setenv("SECRETS_KEY", _SECRETO + "2")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("EXPOSE_RESET_LINKS", "false")
    monkeypatch.setenv("APP_PUBLIC_URL", "https://licitdata.example.com")
    monkeypatch.setenv("S3_ACCESS_KEY", "clave-real")
    monkeypatch.setenv("S3_SECRET_KEY", "secreto-real")
    monkeypatch.setenv("POSTGRES_PASSWORD", "otra-clave")
    # Redis es obligatorio en producción: el cupo de regeneraciones no puede
    # quedar por proceso.
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379/0")
    monkeypatch.setenv("ALLOWED_HOSTS", "testserver")
    get_settings.cache_clear()

    app = create_app()

    assert app.docs_url is None
    assert app.redoc_url is None
    assert app.openapi_url is None
    with TestClient(app) as cliente:
        assert cliente.get("/docs").status_code == 404
        assert cliente.get("/openapi.json").status_code == 404
        respuesta = cliente.get("/health")

    assert "X-Process-Time-Ms" not in respuesta.headers
