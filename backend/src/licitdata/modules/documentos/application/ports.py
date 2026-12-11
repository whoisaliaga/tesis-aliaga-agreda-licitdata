"""Puertos de documentos."""
from datetime import datetime
from typing import Protocol

from licitdata.modules.ingesta.domain.evidencia import ConsultaFuente

from ..domain.models import ContextoLicitacion, Documento, DocumentoFuente


class FuenteDocumentos(Protocol):
    def listar(self, portafolio: str, anio: int | None) -> list[DocumentoFuente]: ...

    def listar_con_evidencia(
        self, portafolio: str, anio: int | None
    ) -> tuple[list[DocumentoFuente], list[ConsultaFuente]]: ...

    def portafolios_de(self, codigos: list[str]) -> dict[str, str]: ...

    def listar_varios(
        self, portafolios: list[str], anio: int | None
    ) -> tuple[dict[str, list[DocumentoFuente]], list[ConsultaFuente]]: ...

    def portafolio_de(self, codigo: str) -> str | None: ...

    def actualizado_en(self, dataset: str) -> datetime | None: ...


class DocumentosRepository(Protocol):
    def licitacion(self, codigo: str) -> ContextoLicitacion | None: ...

    def abiertas_para_indexar(
        self, limite: int | None = None
    ) -> list[ContextoLicitacion]: ...

    def actualizar_portafolio(self, licitacion_id: int, portafolio: str) -> None: ...

    def upsert(self, licitacion_id: int, documentos: list[DocumentoFuente]) -> int: ...

    def upsert_lote(
        self, elementos: list[tuple[int, list[DocumentoFuente]]]
    ) -> dict[int, int]: ...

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
    ) -> Documento: ...

    def listar(self, licitacion_id: int) -> list[Documento]: ...

    def pendientes(
        self, licitacion_id: int, limite: int | None = None
    ) -> list[Documento]: ...

    def obtener(self, documento_id: int) -> Documento | None: ...

    def pendientes_texto(self, licitacion_id: int) -> list[Documento]: ...

    def guardar_texto(
        self,
        documento_id: int,
        *,
        texto: str,
        metodo: str,
        paginas: int,
        texto_hash: str | None,
        error: str | None = None,
    ) -> None: ...

    def marcar(
        self,
        documento_id: int,
        *,
        estado: str,
        hash: str | None = None,
        storage_key: str | None = None,
        error: str | None = None,
        tamano: int | None = None,
    ) -> None: ...
