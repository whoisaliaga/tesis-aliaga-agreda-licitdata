"""Integración real del repositorio de documentos."""
import os

import pytest
from psycopg_pool import ConnectionPool

from licitdata.modules.documentos.application import service as service_modulo
from licitdata.modules.documentos.application.service import DocumentosService
from licitdata.modules.documentos.domain.models import DocumentoFuente
from licitdata.modules.documentos.infrastructure.repository import (
    PostgresDocumentosRepository,
)

from .fakes.documentos import FakeAlmacenamiento, fuente_doc

URL = os.getenv("LICITDATA_TEST_DATABASE_URL")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not URL, reason="sin DB")]


@pytest.fixture(scope="module")
def pool():
    pool = ConnectionPool(URL, min_size=1, max_size=2, open=True)
    yield pool
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo LIKE 'TEST-DOC%'")
    pool.close()


@pytest.fixture
def repo(pool) -> PostgresDocumentosRepository:
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo LIKE 'TEST-DOC%'")
        conn.execute(
            """
            INSERT INTO licitaciones (
                codigo_externo, nombre, estado_codigo, tipo_codigo,
                id_portafolio, fecha_publicacion
            ) VALUES ('TEST-DOC', 'Proceso documentos', 101, 'LIC-PUB',
                      'CO1.BDOS.1', '2026-01-01')
            """
        )
    return PostgresDocumentosRepository(pool)


def test_el_lote_con_documentos_duplicados_no_aborta_el_ciclo(repo):
    """Un proceso repetido no puede tumbar el ciclo de ingesta.

    El `INSERT ... ON CONFLICT` no admite dos filas con la misma clave en la
    misma sentencia: los duplicados se resuelven dentro del trozo y gana la
    última versión.
    """
    contexto = repo.licitacion("TEST-DOC")
    assert contexto is not None

    conteos = repo.upsert_lote(
        [
            (
                contexto.licitacion_id,
                [fuente_doc("DOC-A"), fuente_doc("DOC-A", "pliego-final.pdf")],
            ),
            (contexto.licitacion_id, [fuente_doc("DOC-B")]),
        ]
    )

    assert conteos[contexto.licitacion_id] == 2
    documentos = repo.listar(contexto.licitacion_id)
    assert {documento.id_documento for documento in documentos} == {"DOC-A", "DOC-B"}
    repetido = [documento for documento in documentos if documento.id_documento == "DOC-A"]
    assert len(repetido) == 1
    assert repetido[0].nombre == "pliego-final.pdf"


def test_contexto_y_upsert(repo, pool):
    contexto = repo.licitacion("TEST-DOC")
    assert contexto is not None
    assert contexto.id_portafolio == "CO1.BDOS.1"
    assert contexto.anio == 2026

    total = repo.upsert(contexto.licitacion_id, [fuente_doc("DOC-1"), fuente_doc("DOC-2")])
    assert total == 2

    documentos = repo.listar(contexto.licitacion_id)
    assert len(documentos) == 2
    assert all(documento.estado == "pendiente" for documento in documentos)

    repo.marcar(documentos[0].id, estado="listo", hash="abc", storage_key="k/1")
    actualizado = repo.obtener(documentos[0].id)
    assert actualizado is not None
    assert actualizado.estado == "listo"
    assert actualizado.storage_key == "k/1"

    pendientes = repo.pendientes(contexto.licitacion_id)
    assert [documento.id_documento for documento in pendientes] == ["DOC-2"]


def test_actualizar_portafolio(repo, pool):
    contexto = repo.licitacion("TEST-DOC")
    repo.actualizar_portafolio(contexto.licitacion_id, "CO1.BDOS.99")

    assert repo.licitacion("TEST-DOC").id_portafolio == "CO1.BDOS.99"


def test_licitacion_inexistente(repo):
    assert repo.licitacion("NO-EXISTE") is None


def test_upsert_lote_indexa_varias_licitaciones_de_una_vez(repo, pool):
    """El lote inserta los documentos de todos los procesos en una sentencia."""
    with pool.connection() as conn:
        conn.execute(
            """
            INSERT INTO licitaciones (
                codigo_externo, nombre, estado_codigo, tipo_codigo,
                id_portafolio, fecha_publicacion
            ) VALUES ('TEST-DOC-2', 'Proceso documentos 2', 101, 'LIC-PUB',
                      'CO1.BDOS.2', '2026-01-01')
            ON CONFLICT (codigo_externo) DO NOTHING
            """
        )

    primero = repo.licitacion("TEST-DOC")
    segundo = repo.licitacion("TEST-DOC-2")

    totales = repo.upsert_lote(
        [
            (primero.licitacion_id, [fuente_doc("DOC-A"), fuente_doc("DOC-B")]),
            (segundo.licitacion_id, [fuente_doc("DOC-C")]),
        ]
    )

    assert totales[primero.licitacion_id] == 2
    assert totales[segundo.licitacion_id] == 1
    assert len(repo.listar(primero.licitacion_id)) == 2
    assert len(repo.listar(segundo.licitacion_id)) == 1

    # Repetir el lote actualiza, no duplica.
    repo.upsert_lote(
        [
            (primero.licitacion_id, [fuente_doc("DOC-A"), fuente_doc("DOC-B")]),
            (segundo.licitacion_id, [fuente_doc("DOC-C")]),
        ]
    )
    assert len(repo.listar(primero.licitacion_id)) == 2
    assert len(repo.listar(segundo.licitacion_id)) == 1


# ── El lote roto no puede tirar lo ya indexado ──────────────────────────────


class _FuentePorPortafolio:
    """Fuente que devuelve documentos distintos por portafolio."""

    def __init__(self, por_portafolio: dict[str, list[DocumentoFuente]]) -> None:
        self.por_portafolio = por_portafolio

    def listar_varios(self, portafolios, anio):
        return (
            {p: list(self.por_portafolio.get(p, [])) for p in portafolios},
            [],
        )

    def listar_con_evidencia(self, portafolio, anio):
        return list(self.por_portafolio.get(portafolio, [])), []

    def actualizado_en(self, dataset):
        return None

    def portafolios_de(self, codigos):
        return {}

    def close(self) -> None:
        return None


class _SpyDocumentos:
    """Repositorio que cuenta las llamadas por lote y delega en el real."""

    def __init__(self, repo: PostgresDocumentosRepository) -> None:
        self._repo = repo
        self.lotes: list[list[tuple[int, list[DocumentoFuente]]]] = []

    def __getattr__(self, nombre):
        return getattr(self._repo, nombre)

    def upsert_lote(self, elementos):
        self.lotes.append(list(elementos))
        return self._repo.upsert_lote(elementos)


def _documento_invalido() -> DocumentoFuente:
    """Una fila que la base rechaza: `id_documento` es `varchar(100)`."""
    return fuente_doc("X" * 150, "pliego-invalido.pdf")


@pytest.fixture
def ciclo_roto(pool):
    """Tres procesos abiertos; el del medio trae una fila inválida."""
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo LIKE 'TEST-DOC-%'")
        for codigo in ("TEST-DOC-A", "TEST-DOC-B", "TEST-DOC-C"):
            conn.execute(
                "INSERT INTO licitaciones (codigo_externo, nombre, estado_codigo, "
                "tipo_codigo, id_portafolio, fecha_publicacion, fecha_cierre) "
                "VALUES (%s, %s, 101, 'LIC-PUB', %s, '2026-01-01', "
                "now() + interval '1 year')",
                (codigo, codigo, f"PORT-{codigo[-1]}"),
            )
    yield pool
    with pool.connection() as conn:
        conn.execute("DELETE FROM licitaciones WHERE codigo_externo LIKE 'TEST-DOC-%'")


def test_un_lote_roto_no_descarta_lo_ya_persistido(ciclo_roto, monkeypatch):
    """Una fila inválida no puede borrar lo indexado en los trozos anteriores.

    El lote completo era todo o nada: la fila mala tumbaba la transacción
    entera y el ciclo no guardaba ni los años y procesos que sí estaban
    bien, así que el siguiente ciclo volvía a fallar por la misma fila.
    """
    monkeypatch.setattr(service_modulo, "_LOTE_INDEXACION", 1)
    repo = PostgresDocumentosRepository(ciclo_roto)
    fuente = _FuentePorPortafolio(
        {
            "PORT-A": [fuente_doc("DOC-A")],
            "PORT-B": [_documento_invalido()],
            "PORT-C": [fuente_doc("DOC-C")],
        }
    )
    servicio = DocumentosService(fuente, repo, FakeAlmacenamiento())

    resumen = servicio.sincronizar_abiertas()

    assert resumen["errores"] == 1
    assert resumen["procesos"] == 2
    assert resumen["archivos"] == 2

    contexto_a = repo.licitacion("TEST-DOC-A")
    contexto_b = repo.licitacion("TEST-DOC-B")
    contexto_c = repo.licitacion("TEST-DOC-C")
    assert [d.id_documento for d in repo.listar(contexto_a.licitacion_id)] == ["DOC-A"]
    assert repo.listar(contexto_b.licitacion_id) == []
    assert [d.id_documento for d in repo.listar(contexto_c.licitacion_id)] == ["DOC-C"]


def test_el_lote_se_persiste_troceado(ciclo_roto, monkeypatch):
    """El lote se guarda en trozos: más de una llamada y menos que documentos."""
    monkeypatch.setattr(service_modulo, "_LOTE_INDEXACION", 2)
    repo = _SpyDocumentos(PostgresDocumentosRepository(ciclo_roto))
    fuente = _FuentePorPortafolio(
        {
            "PORT-A": [fuente_doc("DOC-A1"), fuente_doc("DOC-A2")],
            "PORT-B": [fuente_doc("DOC-B1"), fuente_doc("DOC-B2")],
            "PORT-C": [fuente_doc("DOC-C1"), fuente_doc("DOC-C2")],
        }
    )
    servicio = DocumentosService(fuente, repo, FakeAlmacenamiento())

    resumen = servicio.sincronizar_abiertas()

    documentos = 6
    assert resumen["errores"] == 0
    assert resumen["procesos"] == 3
    assert 1 < len(repo.lotes) < documentos
