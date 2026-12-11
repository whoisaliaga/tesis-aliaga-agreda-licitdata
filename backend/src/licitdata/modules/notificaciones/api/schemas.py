"""Schemas HTTP de notificaciones."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class NotificacionOut(ApiModel):
    id: int
    licitacion_id: int | None = None
    licitacion_codigo: str | None = None
    tipo: str
    titulo: str
    mensaje: str | None = None
    leida: bool
    created_at: datetime


class NotificacionesOut(ApiModel):
    items: list[NotificacionOut]
    page: int
    page_size: int
    total_records: int
    no_leidas: int


class NoLeidasOut(ApiModel):
    no_leidas: int


class PreferenciaOut(ApiModel):
    dias_antes: list[int]
    alcance: str
    canal: str


class PreferenciaIn(ApiModel):
    dias_antes: list[int] = Field(default_factory=lambda: [5, 3, 1])
    alcance: str = "ambas"
    canal: str = "in-app"


class MarcarOut(ApiModel):
    actualizadas: int
