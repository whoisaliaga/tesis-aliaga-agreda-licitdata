"""Entidades del dominio de catálogos.

Son datos de referencia: no tienen identidad mutable ni reglas de negocio propias.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class EstadoLicitacion:
    codigo: int
    nombre: str
    descripcion: str | None = None


@dataclass(frozen=True, slots=True)
class TipoLicitacion:
    codigo: str
    nombre: str
    slug: str
    descripcion: str | None = None


@dataclass(frozen=True, slots=True)
class Moneda:
    codigo: int
    nombre: str
    simbolo: str
    codigo_iso: str


@dataclass(frozen=True, slots=True)
class AreaNegocio:
    codigo: int
    nombre: str


@dataclass(frozen=True, slots=True)
class Departamento:
    codigo: str
    nombre: str


@dataclass(frozen=True, slots=True)
class Catalogos:
    estados_licitacion: list[EstadoLicitacion] = field(default_factory=list)
    tipos_licitacion: list[TipoLicitacion] = field(default_factory=list)
    monedas: list[Moneda] = field(default_factory=list)
    areas_negocio: list[AreaNegocio] = field(default_factory=list)
    departamentos: list[Departamento] = field(default_factory=list)
