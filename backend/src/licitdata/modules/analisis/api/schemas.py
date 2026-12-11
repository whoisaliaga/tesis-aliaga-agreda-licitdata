"""Schemas HTTP del análisis Presente."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from ..domain.models import Analisis


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class AnalisisOut(ApiModel):
    id: int
    licitacion_id: int
    codigo: str
    nombre: str
    perfil: str
    estado: str
    input_hash: str | None = None
    contexto: dict | None = None
    resultado: dict | None = None
    resumen: str | None = None
    recomendacion: str | None = None
    confianza: int | None = None
    error: str | None = None
    modelo: str | None = None
    advertencias: list | None = None
    solicitado_por: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    completed_at: datetime | None = None
    revisado_por: str | None = None
    revisado_en: datetime | None = None
    notas_revision: str | None = None
    desactualizado: bool = False

    @classmethod
    def desde(cls, analisis: Analisis) -> "AnalisisOut":
        return cls.model_validate(analisis)


class AnalisisInicioOut(ApiModel):
    analisis: AnalisisOut
    iniciado: bool
    mensaje: str


class AnalisisListOut(ApiModel):
    items: list[AnalisisOut]


class RevisionIn(ApiModel):
    notas: str | None = Field(default=None, max_length=2000)
    acuerdo: Literal["de_acuerdo", "parcial", "en_desacuerdo"] | None = None


class RevisionHistorialOut(ApiModel):
    id: int
    revisado_por: str | None = None
    revisado_en: datetime
    acuerdo: str | None = None
    decision_ia: str | None = None
    notas: str | None = None


class PreguntaOut(ApiModel):
    hash: str
    pregunta: str
    respuesta: str | None = None
    respondido_por: str | None = None
    respondido_en: datetime | None = None
    vigente: bool = True


class RespuestaIn(ApiModel):
    pregunta: str = Field(min_length=1, max_length=2000)
    respuesta: str = Field(default="", max_length=4000)


class RespuestaHistorialOut(ApiModel):
    """Versión anterior de una respuesta, con su autor y su fecha."""

    id: int
    hash: str
    pregunta: str
    respuesta: str
    respondido_por: str | None = None
    respondido_en: datetime
    version: int


class ProgresoOut(ApiModel):
    con_texto: int
    total: int
