"""Schemas HTTP del módulo de catálogos.

JSON en camelCase; Python en snake_case. La conversión vive solo aquí.
"""
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class EstadoLicitacionOut(ApiModel):
    codigo: int
    nombre: str
    descripcion: str | None = None


class TipoLicitacionOut(ApiModel):
    codigo: str
    nombre: str
    slug: str
    descripcion: str | None = None


class MonedaOut(ApiModel):
    codigo: int
    nombre: str
    simbolo: str
    codigo_iso: str


class AreaNegocioOut(ApiModel):
    codigo: int
    nombre: str


class DepartamentoOut(ApiModel):
    codigo: str
    nombre: str


class CatalogosOut(ApiModel):
    estados_licitacion: list[EstadoLicitacionOut]
    tipos_licitacion: list[TipoLicitacionOut]
    monedas: list[MonedaOut]
    areas_negocio: list[AreaNegocioOut]
    departamentos: list[DepartamentoOut]
