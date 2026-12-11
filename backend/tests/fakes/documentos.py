"""Dobles de prueba de documentos."""
from dataclasses import replace
from datetime import UTC, datetime

from licitdata.modules.documentos.domain.models import (
    ContextoLicitacion,
    Documento,
    DocumentoFuente,
)
from licitdata.modules.ingesta.domain.evidencia import ConsultaFuente


def fuente_doc(id_documento: str = "DOC-1", nombre: str = "pliego.pdf") -> DocumentoFuente:
    return DocumentoFuente(
        id_documento=id_documento,
        nombre=nombre,
        descripcion=nombre,
        extension="pdf",
        url=f"https://example.test/{id_documento}",
        tamano=10,
        fecha_carga=datetime(2026, 1, 1, tzinfo=UTC),
    )


class FakeFuenteDocumentos:
    def __init__(self, documentos=None, portafolio="CO1.BDOS.1") -> None:
        self.documentos = [fuente_doc()] if documentos is None else documentos
        self.portafolio = portafolio
        self.consultas: list[tuple[str, int | None]] = []

    def listar(self, portafolio: str, anio: int | None):
        return self.listar_con_evidencia(portafolio, anio)[0]

    def listar_con_evidencia(self, portafolio: str, anio: int | None):
        self.consultas.append((portafolio, anio))
        evidencia = [
            ConsultaFuente(
                fuente="SECOP Archivos",
                dataset="dmgg-8hin",
                consulta=f"proceso='{portafolio}'",
                filas=len(self.documentos),
                actualizado_en=self.actualizado_en("dmgg-8hin"),
            )
        ]
        return list(self.documentos), evidencia

    def actualizado_en(self, dataset: str):
        return datetime(2026, 10, 25, 8, 44, tzinfo=UTC)

    def portafolios_de(self, codigos):
        return {codigo: f"PORT-{codigo}" for codigo in codigos}

    def listar_varios(self, portafolios, anio):
        evidencia = [
            ConsultaFuente(
                fuente="SECOP Archivos",
                dataset="dmgg-8hin",
                consulta=f"proceso IN ({len(portafolios)} portafolios)",
                filas=len(self.documentos) * len(portafolios),
                actualizado_en=self.actualizado_en("dmgg-8hin"),
            )
        ]
        return ({p: list(self.documentos) for p in portafolios}, evidencia)

    def portafolio_de(self, codigo: str):
        return self.portafolio

    def close(self) -> None:
        return None


class FakeAlmacenamiento:
    def __init__(self) -> None:
        self.objetos: dict[str, bytes] = {}

    def subir(self, key: str, data: bytes, content_type: str) -> None:
        self.objetos[key] = data

    def abrir(self, key: str):
        yield self.objetos[key]

    def eliminar(self, key: str) -> None:
        self.objetos.pop(key, None)


class FakeDocumentosRepository:
    def __init__(self) -> None:
        self.contextos = {
            "TEST-001": ContextoLicitacion(1, "TEST-001", "CO1.BDOS.1", 2026)
        }
        self.documentos: dict[int, Documento] = {}
        self.siguiente_id = 1
        self.lotes: list[list[tuple[int, list[DocumentoFuente]]]] = []

    def licitacion(self, codigo: str):
        return self.contextos.get(codigo)

    def abiertas_para_indexar(self, limite=None):
        contextos = list(self.contextos.values())
        return contextos[:limite] if limite else contextos

    def actualizar_portafolio(self, licitacion_id: int, portafolio: str) -> None:
        for codigo, contexto in list(self.contextos.items()):
            if contexto.licitacion_id == licitacion_id:
                self.contextos[codigo] = replace(contexto, id_portafolio=portafolio)

    def upsert(self, licitacion_id: int, documentos: list[DocumentoFuente]) -> int:
        return self.upsert_lote([(licitacion_id, documentos)]).get(licitacion_id, 0)

    def upsert_lote(
        self, elementos: list[tuple[int, list[DocumentoFuente]]]
    ) -> dict[int, int]:
        self.lotes.append(list(elementos))
        for licitacion_id, documentos in elementos:
            self._indexar(licitacion_id, documentos)
        return {
            licitacion_id: len(
                [
                    doc
                    for doc in self.documentos.values()
                    if doc.licitacion_id == licitacion_id
                ]
            )
            for licitacion_id, _ in elementos
        }

    def _indexar(self, licitacion_id: int, documentos: list[DocumentoFuente]) -> None:
        existentes = {doc.id_documento: doc for doc in self.documentos.values()}
        for fuente in documentos:
            actual = existentes.get(fuente.id_documento)
            if actual is not None:
                self.documentos[actual.id] = replace(
                    actual,
                    nombre=fuente.nombre,
                    url=fuente.url,
                    tamano=fuente.tamano,
                )
                continue
            documento = Documento(
                id=self.siguiente_id,
                licitacion_id=licitacion_id,
                id_documento=fuente.id_documento,
                nombre=fuente.nombre,
                descripcion=fuente.descripcion,
                extension=fuente.extension,
                url=fuente.url,
                tamano=fuente.tamano,
                hash=None,
                storage_key=None,
                estado="pendiente",
                error=None,
                fecha_carga=fuente.fecha_carga,
            )
            self.documentos[self.siguiente_id] = documento
            self.siguiente_id += 1

    def crear_manual(
        self,
        licitacion_id: int,
        *,
        id_documento: str,
        nombre: str,
        extension: str | None,
        url: str,
        tamano: int,
        hash: str,
        storage_key: str,
        subido_por,
    ) -> Documento:
        existente = next(
            (
                d
                for d in self.documentos.values()
                if d.licitacion_id == licitacion_id and d.id_documento == id_documento
            ),
            None,
        )
        documento = Documento(
            id=existente.id if existente else self.siguiente_id,
            licitacion_id=licitacion_id,
            id_documento=id_documento,
            nombre=nombre,
            descripcion=nombre,
            extension=extension,
            url=url,
            tamano=tamano,
            hash=hash,
            storage_key=storage_key,
            estado="listo",
            error=None,
            fecha_carga=datetime.now(UTC),
            origen="manual",
        )
        if not existente:
            self.siguiente_id += 1
        self.documentos[documento.id] = documento
        return documento

    def listar(self, licitacion_id: int) -> list[Documento]:
        return [doc for doc in self.documentos.values() if doc.licitacion_id == licitacion_id]

    def pendientes(self, licitacion_id: int, limite: int | None = None) -> list[Documento]:
        pendientes = [
            doc
            for doc in self.listar(licitacion_id)
            if doc.estado in {"pendiente", "error"}
        ]
        return pendientes[:limite] if limite else pendientes

    def obtener(self, documento_id: int):
        return self.documentos.get(documento_id)

    def marcar(
        self,
        documento_id: int,
        *,
        estado: str,
        hash: str | None = None,
        storage_key: str | None = None,
        error: str | None = None,
        tamano: int | None = None,
    ) -> None:
        actual = self.documentos[documento_id]
        self.documentos[documento_id] = replace(
            actual,
            estado=estado,
            hash=hash or actual.hash,
            storage_key=storage_key or actual.storage_key,
            error=error,
            tamano=tamano or actual.tamano,
        )
