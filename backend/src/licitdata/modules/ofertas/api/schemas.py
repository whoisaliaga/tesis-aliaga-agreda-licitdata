"""Schemas HTTP de oferentes."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class OferenteOut(ApiModel):
    id: int
    nit: str
    nombre: str | None = None
    codigo_proveedor: str | None = None
    fecha_publicacion: datetime | None = None


class OferentesOut(ApiModel):
    licitacion_id: int
    codigo: str
    items: list[OferenteOut]


class SincronizacionOferentesOut(ApiModel):
    sincronizados: int
    mensaje: str
