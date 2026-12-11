"""Caso de uso de documentos bajo demanda."""
from dataclasses import replace

import pytest

from licitdata.modules.documentos.application.service import DocumentosService
from licitdata.modules.documentos.domain.models import ContextoLicitacion
from licitdata.modules.identidad.domain.errors import ReglaNegocio
from licitdata.modules.ingesta.domain.evidencia import TrazaRecopilacion
from licitdata.shared.errors import NotFoundError

from .fakes.documentos import (
    FakeAlmacenamiento,
    FakeDocumentosRepository,
    FakeFuenteDocumentos,
)


def _servicio(**kwargs):
    repo = FakeDocumentosRepository()
    almacenamiento = FakeAlmacenamiento()
    servicio = DocumentosService(
        kwargs.get("fuente") or FakeFuenteDocumentos(),
        repo,
        almacenamiento,
        max_mb=kwargs.get("max_mb", 50),
        hosts_permitidos=("example.test",),
    )
    return servicio, repo, almacenamiento


def test_sincroniza_y_descarga(monkeypatch):
    servicio, repo, almacenamiento = _servicio()
    monkeypatch.setattr(
        "licitdata.modules.documentos.application.service.leer_documento",
        lambda *a, **k: b"%PDF-1.4 datos",
    )

    assert servicio.sincronizar("TEST-001") == 1
    assert servicio.descargar_pendientes("TEST-001") == 1

    documentos = repo.listar(1)
    assert documentos[0].estado == "listo"
    assert documentos[0].storage_key in almacenamiento.objetos
    assert documentos[0].hash


def test_registra_evidencia_por_dataset(monkeypatch):
    servicio, _, _ = _servicio()
    traza = TrazaRecopilacion()
    monkeypatch.setattr(
        "licitdata.modules.documentos.application.service.leer_documento",
        lambda *a, **k: b"%PDF-1.4 datos",
    )

    servicio.sincronizar("TEST-001", traza)

    datasets = [item.dataset for item in traza.items]
    assert "p6dx-8zbt" in datasets
    assert "dmgg-8hin" in datasets
    archivos = next(item for item in traza.items if item.dataset == "dmgg-8hin")
    assert archivos.filas == 1
    assert archivos.estado == "ok"
    assert archivos.actualizado_en is not None


def test_evidencia_vacia_cuando_no_hay_documentos(monkeypatch):
    fuente = FakeFuenteDocumentos(documentos=[])
    servicio, _, _ = _servicio(fuente=fuente)
    traza = TrazaRecopilacion()

    servicio.sincronizar("TEST-001", traza)

    archivos = next(item for item in traza.items if item.dataset == "dmgg-8hin")
    assert archivos.filas == 0
    assert archivos.estado == "ok"


def test_indexa_abiertas_por_lote_de_portafolios():
    servicio, repo, _ = _servicio()

    resumen = servicio.sincronizar_abiertas()

    assert resumen["revisados"] == 1
    assert resumen["procesos"] == 1
    assert resumen["archivos"] == 1
    assert resumen["errores"] == 0


def test_resuelve_portafolio_faltante_al_indexar():
    servicio, repo, _ = _servicio()
    repo.contextos["TEST-002"] = ContextoLicitacion(2, "TEST-002", None, 2026)

    resumen = servicio.sincronizar_abiertas()

    assert repo.contextos["TEST-002"].id_portafolio == "PORT-TEST-002"
    assert resumen["procesos"] == 2
    assert resumen["sinPortafolio"] == 0


def test_indexa_abiertas_respeta_el_limite():
    servicio, repo, _ = _servicio()

    resumen = servicio.sincronizar_abiertas(limite=0)

    assert resumen["revisados"] == 1


def test_archivo_demasiado_grande(monkeypatch):
    servicio, repo, _ = _servicio(max_mb=1)

    def demasiado_grande(*args, **kwargs):
        raise ReglaNegocio("Archivo mayor a 1 MB")

    monkeypatch.setattr(
        "licitdata.modules.documentos.application.service.leer_documento",
        demasiado_grande,
    )

    servicio.sincronizar("TEST-001")
    assert servicio.descargar_pendientes("TEST-001") == 0
    assert repo.listar(1)[0].estado == "error"
    assert "1 MB" in (repo.listar(1)[0].error or "")


def test_error_de_descarga(monkeypatch):
    servicio, repo, _ = _servicio()

    def falla(*args, **kwargs):
        raise RuntimeError("red caída")

    monkeypatch.setattr("licitdata.modules.documentos.application.service.leer_documento", falla)
    servicio.sincronizar("TEST-001")

    assert servicio.descargar_pendientes("TEST-001") == 0
    assert "red caída" in (repo.listar(1)[0].error or "")


def test_resuelve_portafolio_si_falta():
    repo = FakeDocumentosRepository()
    contexto = repo.contextos["TEST-001"]
    repo.contextos["TEST-001"] = replace(contexto, id_portafolio=None)
    servicio = DocumentosService(
        FakeFuenteDocumentos(portafolio="CO1.BDOS.99"),
        repo,
        FakeAlmacenamiento(),
    )

    servicio.sincronizar("TEST-001")

    assert repo.contextos["TEST-001"].id_portafolio == "CO1.BDOS.99"


def test_sin_portafolio_es_regla_de_negocio():
    repo = FakeDocumentosRepository()
    repo.contextos["TEST-001"] = replace(repo.contextos["TEST-001"], id_portafolio=None)
    servicio = DocumentosService(
        FakeFuenteDocumentos(portafolio=None), repo, FakeAlmacenamiento()
    )

    with pytest.raises(ReglaNegocio):
        servicio.sincronizar("TEST-001")


def test_licitacion_inexistente():
    servicio, _, _ = _servicio()

    with pytest.raises(NotFoundError):
        servicio.listar("NO-EXISTE")


def test_abrir_documento_no_descargado():
    servicio, _, _ = _servicio()
    servicio.sincronizar("TEST-001")

    with pytest.raises(ReglaNegocio):
        servicio.abrir("TEST-001", 1)


def test_idempotente_en_indice(monkeypatch):
    servicio, repo, _ = _servicio()
    monkeypatch.setattr(
        "licitdata.modules.documentos.application.service.leer_documento",
        lambda *a, **k: b"datos",
    )

    assert servicio.sincronizar("TEST-001") == 1
    assert servicio.sincronizar("TEST-001") == 1
    assert len(repo.listar(1)) == 1


def test_sube_documento_manual():
    servicio, repo, almacenamiento = _servicio()

    documento = servicio.subir(
        "TEST-001",
        nombre="../pliego manual.pdf",
        contenido=b"%PDF-1.4 manual",
        subido_por=None,
    )

    assert documento.origen == "manual"
    assert documento.nombre == "pliego manual.pdf"
    assert documento.estado == "listo"
    assert documento.storage_key in almacenamiento.objetos
    assert documento.extension == "pdf"
    assert repo.listar(1)[-1].origen == "manual"


def test_rechaza_extension_no_soportada():
    servicio, _, _ = _servicio()

    with pytest.raises(ReglaNegocio):
        servicio.subir("TEST-001", nombre="malware.exe", contenido=b"MZ")


def test_rechaza_archivo_vacio():
    servicio, _, _ = _servicio()

    with pytest.raises(ReglaNegocio):
        servicio.subir("TEST-001", nombre="vacio.pdf", contenido=b"")


def test_rechaza_archivo_mayor_al_limite():
    servicio, _, _ = _servicio(max_mb=1)

    with pytest.raises(ReglaNegocio):
        servicio.subir("TEST-001", nombre="grande.pdf", contenido=b"x" * (2 * 1024 * 1024))
