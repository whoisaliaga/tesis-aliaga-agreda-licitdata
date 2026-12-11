"""Schemas HTTP de ingesta."""
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class SincronizacionOut(ApiModel):
    id: int
    estado: str
    inicio: datetime | None = None
    fin: datetime | None = None
    ventana_desde: date | None = None
    ventana_hasta: date | None = None
    filas_leidas: int
    filas_insertadas: int
    filas_actualizadas: int
    errores: int
    mensaje: str | None = None


class PaginaSincronizacionesOut(ApiModel):
    items: list[SincronizacionOut]
    page: int
    page_size: int
    total_records: int


class IniciarSincronizacionIn(ApiModel):
    desde: date | None = None
    hasta: date | None = None
