"""Evidencia de la consulta al archivo oficial de SECOP."""
from datetime import UTC, datetime

from licitdata.modules.documentos.infrastructure.archivos import SecopArchivosClient


class SodaFalso:
    def __init__(self, filas_por_dataset=None, error: Exception | None = None) -> None:
        self.filas_por_dataset = filas_por_dataset or {}
        self.error = error
        self.consultas: list[tuple[str, str]] = []

    def consultar(self, dataset, where, **kwargs):
        self.consultas.append((dataset, where))
        if self.error is not None:
            raise self.error
        return self.filas_por_dataset.get(dataset, [])

    def actualizado_en(self, dataset: str):
        return datetime(2026, 10, 25, 8, 44, tzinfo=UTC)


def test_evidencia_registra_cero_filas_sin_fallar():
    cliente = SecopArchivosClient(SodaFalso())

    documentos, evidencia = cliente.listar_con_evidencia("CO1.BDOS.11041794", 2026)

    assert documentos == []
    assert len(evidencia) == 1
    consulta = evidencia[0]
    assert consulta.dataset == "dmgg-8hin"
    assert consulta.filas == 0
    assert consulta.estado == "ok"
    assert consulta.actualizado_en is not None
    assert "no reporta archivos" in (consulta.detalle or "")


def test_evidencia_registra_error_de_la_fuente():
    cliente = SecopArchivosClient(SodaFalso(error=RuntimeError("504 timeout")))

    documentos, evidencia = cliente.listar_con_evidencia("CO1.BDOS.1", 2026)

    assert documentos == []
    consulta = evidencia[0]
    assert consulta.estado == "error"
    assert "504 timeout" in (consulta.detalle or "")


class SodaVarios(SodaFalso):
    def __init__(self, filas) -> None:
        super().__init__()
        self.filas = filas
        self.filtros: list[str] = []

    def consultar(self, dataset, where, **kwargs):
        self.filtros.append(where)
        if where.startswith("proceso IN"):
            return [f for f in self.filas if f["proceso"] in where]
        return []


def test_listar_varios_agrupa_por_portafolio():
    filas = [
        {
            "proceso": "CO1.BDOS.1",
            "id_documento": "10",
            "nombre_archivo": "a.pdf",
            "url_descarga_documento": {"url": "https://example.test/10"},
        },
        {
            "proceso": "CO1.BDOS.2",
            "id_documento": "11",
            "nombre_archivo": "b.pdf",
            "url_descarga_documento": {"url": "https://example.test/11"},
        },
    ]
    soda = SodaVarios(filas)
    cliente = SecopArchivosClient(soda)

    documentos, evidencia = cliente.listar_varios(["CO1.BDOS.1", "CO1.BDOS.2"], 2026)

    assert [d.nombre for d in documentos["CO1.BDOS.1"]] == ["a.pdf"]
    assert [d.nombre for d in documentos["CO1.BDOS.2"]] == ["b.pdf"]
    assert evidencia[0].filas == 2
    assert evidencia[0].estado == "ok"


def test_listar_varios_sin_coincidencias_reporta_cero():
    cliente = SecopArchivosClient(SodaVarios([]))

    documentos, evidencia = cliente.listar_varios(["CO1.BDOS.9"], 2026)

    assert documentos["CO1.BDOS.9"] == []
    assert evidencia[0].filas == 0
    assert "no reporta archivos" in (evidencia[0].detalle or "")


class SodaConFallo(SodaFalso):
    def __init__(self, filas, falla_en: str) -> None:
        super().__init__()
        self.filas = filas
        self.falla_en = falla_en

    def consultar(self, dataset, where, **kwargs):
        if self.falla_en in where:
            raise RuntimeError("504 gateway timeout")
        return [f for f in self.filas if f["proceso"] in where]


def test_un_lote_que_falla_no_omite_los_siguientes():
    filas = [
        {
            "proceso": "CO1.BDOS.2",
            "id_documento": "20",
            "nombre_archivo": "b.pdf",
            "url_descarga_documento": {"url": "https://example.test/20"},
        }
    ]
    soda = SodaConFallo(filas, falla_en="CO1.BDOS.1")
    cliente = SecopArchivosClient(soda)

    documentos, evidencia = cliente.listar_varios(
        ["CO1.BDOS.1", "CO1.BDOS.2"], 2026, tamano_lote=1
    )

    assert documentos["CO1.BDOS.2"][0].nombre == "b.pdf"
    assert evidencia[0].estado == "error"
    assert "504 gateway timeout" in (evidencia[0].detalle or "")
