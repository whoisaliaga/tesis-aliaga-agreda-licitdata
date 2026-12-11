"""Schemas HTTP de documentos."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class DocumentoOut(ApiModel):
    id: int
    id_documento: str
    nombre: str
    descripcion: str | None = None
    extension: str | None = None
    tamano: int | None = None
    estado: str
    error: str | None = None
    fecha_carga: datetime | None = None
    origen: str = "oficial"
    descarga_url: str | None = None


class DocumentosOut(ApiModel):
    licitacion_id: int
    codigo: str
    items: list[DocumentoOut]


class SincronizacionDocumentosOut(ApiModel):
    indexados: int
    mensaje: str
