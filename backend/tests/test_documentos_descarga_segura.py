"""Descarga de documentos: allowlist de hosts y tope durante el streaming."""
from datetime import UTC, datetime

import httpx
import pytest

from licitdata.modules.documentos.application import service as servicio_mod
from licitdata.modules.documentos.application.service import (
    DocumentosService,
    leer_documento,
    validar_url_descarga,
)
from licitdata.modules.documentos.domain.models import DocumentoFuente
from licitdata.modules.identidad.domain.errors import ReglaNegocio

from .fakes.documentos import (
    FakeAlmacenamiento,
    FakeDocumentosRepository,
    FakeFuenteDocumentos,
)

HOSTS = ("secop.gov.co", "example.test")


class _Respuesta:
    def __init__(self, chunks=(), headers=None, location: str | None = None) -> None:
        self._chunks = list(chunks)
        self.headers = headers or {}
        self.is_redirect = location is not None
        self._location = location
        if location is not None:
            self.headers = {"location": location}

    def raise_for_status(self) -> None:
        return None

    def iter_bytes(self):
        yield from self._chunks

    def __enter__(self):
        return self

    def __exit__(self, *args) -> bool:
        return False


class _FakeHttpx:
    URL = httpx.URL

    def __init__(self, respuestas) -> None:
        self._respuestas = list(respuestas)
        self.llamadas: list[str] = []

    def stream(self, method, url, **kwargs):
        self.llamadas.append(url)
        return self._respuestas.pop(0)


def test_rechaza_esquema_no_https():
    with pytest.raises(ReglaNegocio):
        validar_url_descarga("http://www.secop.gov.co/pliego.pdf", HOSTS)


def test_rechaza_host_fuera_de_la_lista():
    with pytest.raises(ReglaNegocio):
        validar_url_descarga("https://169.254.169.254/latest/meta-data", HOSTS)


def test_acepta_subdominio_de_la_lista():
    validar_url_descarga("https://community.secop.gov.co/pliego.pdf", HOSTS)


def test_corta_el_cuerpo_al_superar_el_tope(monkeypatch):
    fake = _FakeHttpx([_Respuesta([b"x" * 512, b"x" * 512, b"x" * 512])])
    monkeypatch.setattr(servicio_mod, "httpx", fake)

    with pytest.raises(ReglaNegocio, match="1 KB"):
        leer_documento(
            "https://example.test/pliego.pdf",
            max_bytes=1024,
            hosts_permitidos=HOSTS,
        )


def test_rechaza_content_length_mayor_al_tope(monkeypatch):
    fake = _FakeHttpx([_Respuesta([b"x"], headers={"content-length": "2048"})])
    monkeypatch.setattr(servicio_mod, "httpx", fake)

    with pytest.raises(ReglaNegocio, match="1 KB"):
        leer_documento(
            "https://example.test/pliego.pdf",
            max_bytes=1024,
            hosts_permitidos=HOSTS,
        )


def test_sigue_una_redireccion_valida(monkeypatch):
    fake = _FakeHttpx(
        [
            _Respuesta(location="https://example.test/final.pdf"),
            _Respuesta([b"%PDF-1.4 "], headers={"content-length": "9"}),
        ]
    )
    monkeypatch.setattr(servicio_mod, "httpx", fake)

    datos = leer_documento(
        "https://example.test/inicio.pdf",
        max_bytes=1024,
        hosts_permitidos=HOSTS,
    )

    assert datos == b"%PDF-1.4 "
    assert len(fake.llamadas) == 2


def test_rechaza_redireccion_a_host_no_permitido(monkeypatch):
    fake = _FakeHttpx([_Respuesta(location="https://evil.test/robo")])
    monkeypatch.setattr(servicio_mod, "httpx", fake)

    with pytest.raises(ReglaNegocio, match="Host no permitido"):
        leer_documento(
            "https://example.test/inicio.pdf",
            max_bytes=1024,
            hosts_permitidos=HOSTS,
        )


def test_el_servicio_marca_error_si_el_host_no_esta_permitido():
    documento = DocumentoFuente(
        id_documento="DOC-1",
        nombre="pliego.pdf",
        descripcion="pliego.pdf",
        extension="pdf",
        url="https://evil.test/pliego.pdf",
        tamano=10,
        fecha_carga=datetime(2026, 1, 1, tzinfo=UTC),
    )
    repo = FakeDocumentosRepository()
    servicio = DocumentosService(
        FakeFuenteDocumentos(documentos=[documento]),
        repo,
        FakeAlmacenamiento(),
        hosts_permitidos=("example.test",),
    )

    servicio.sincronizar("TEST-001")
    assert servicio.descargar_pendientes("TEST-001") == 0
    assert repo.listar(1)[0].estado == "error"
    assert "Host no permitido" in (repo.listar(1)[0].error or "")
