"""Modelo de documentos de licitación."""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class DocumentoFuente:
    id_documento: str
    nombre: str
    descripcion: str | None
    extension: str | None
    url: str
    tamano: int | None
    fecha_carga: datetime | None


@dataclass(frozen=True, slots=True)
class Documento:
    id: int
    licitacion_id: int
    id_documento: str
    nombre: str
    descripcion: str | None
    extension: str | None
    url: str
    tamano: int | None
    hash: str | None
    storage_key: str | None
    estado: str
    error: str | None
    fecha_carga: datetime | None
    origen: str = "oficial"


@dataclass(frozen=True, slots=True)
class ContextoLicitacion:
    licitacion_id: int
    codigo: str
    id_portafolio: str | None
    anio: int | None
