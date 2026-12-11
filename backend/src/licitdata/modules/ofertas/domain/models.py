"""Modelo de oferentes."""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Oferente:
    id: int
    licitacion_id: int
    nit: str
    nombre: str | None
    codigo_proveedor: str | None
    fecha_publicacion: datetime | None


@dataclass(frozen=True, slots=True)
class OferenteFuente:
    codigo_proceso: str
    nit: str
    nombre: str | None
    codigo_proveedor: str | None
    fecha_publicacion: datetime | None


@dataclass(frozen=True, slots=True)
class ContextoLicitacion:
    licitacion_id: int
    codigo: str
