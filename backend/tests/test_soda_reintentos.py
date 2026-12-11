"""El cliente SODA no debe dormir indefinidamente ante un Retry-After enorme."""
import httpx

from licitdata.modules.ingesta.infrastructure import soda as modulo
from licitdata.modules.ingesta.infrastructure.soda import SodaClient


def test_retry_after_enorme_se_limita(monkeypatch):
    esperas: list[float] = []
    monkeypatch.setattr(modulo.time, "sleep", esperas.append)
    llamadas = {"n": 0}

    def manejador(_peticion: httpx.Request) -> httpx.Response:
        llamadas["n"] += 1
        if llamadas["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "86400"})
        return httpx.Response(200, json=[{"id": "1"}])

    cliente = SodaClient("https://example.test/resource", dataset="demo")
    cliente._client = httpx.Client(
        base_url="https://example.test/resource",
        transport=httpx.MockTransport(manejador),
    )

    filas = cliente._get("demo", {})

    assert filas == [{"id": "1"}]
    assert esperas == [60.0]
