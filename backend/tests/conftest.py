"""Fixtures compartidas: API sin base de datos."""
import os

# Deben existir antes de importar licitdata.main (valida JWT_SECRET al construir la app).
os.environ.setdefault("JWT_SECRET", "test-only-secret-0123456789abcdef0123456789ab")
os.environ.setdefault("ENVIRONMENT", "test")
# El servidor de métricas abre un puerto: en pruebas no debe escuchar.
os.environ.setdefault("METRICS_ENABLED", "false")

# La suite no depende de un Redis externo: la cuota de regeneraciones falla
# cerrada si Redis no responde, así que un `REDIS_URL` heredado del entorno
# (por ejemplo el del `.env`, con un host que no resuelve fuera de Docker)
# volvería la suite entera en 503. Las pruebas de Redis usan
# `LICITDATA_TEST_REDIS_URL` y lo activan explícitamente.
if os.getenv("LICITDATA_TEST_REDIS_URL"):
    os.environ["REDIS_URL"] = os.environ["LICITDATA_TEST_REDIS_URL"]
else:
    os.environ["REDIS_URL"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from licitdata.main import create_app  # noqa: E402
from licitdata.modules.catalogos.api.router import get_use_case  # noqa: E402
from licitdata.modules.catalogos.application.listar_catalogos import ListarCatalogos  # noqa: E402

from .fakes.catalogos import FakeCatalogosRepository  # noqa: E402


def _redis_de_pruebas() -> bool:
    """Solo purga Redis cuando apunta a la base de pruebas.

    La suite no debe borrar los contadores de cuota de un Redis de desarrollo
    compartido: solo se toca la base reservada (15) del entorno de pruebas.
    """
    url = os.environ.get("REDIS_URL", "")
    return url.rstrip("/").endswith("/15")


@pytest.fixture(autouse=True)
def _limpiar_rate_limits():
    """Cada prueba arranca con los limitadores en cero.

    Los limitadores son singletons de módulo: sin esto, los fallos de login de
    una prueba harían fallar a otra por acumulación.
    """
    from licitdata.shared import ratelimit

    for limitador in (
        ratelimit.login_limiter,
        ratelimit.login_ip_limiter,
        ratelimit.refresh_limiter,
        ratelimit.reset_limiter,
    ):
        limitador.reiniciar()
    ratelimit.analisis_cuota.reiniciar(incluir_redis=_redis_de_pruebas())
    yield


@pytest.fixture
def fake_repository() -> FakeCatalogosRepository:
    return FakeCatalogosRepository()


@pytest.fixture
def client(fake_repository: FakeCatalogosRepository):
    app = create_app()
    app.dependency_overrides[get_use_case] = lambda: ListarCatalogos(fake_repository)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
