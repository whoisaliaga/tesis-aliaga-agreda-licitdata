"""Modelo de notificaciones y alertas."""
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class PreferenciaAlerta:
    dias_antes: list[int]
    alcance: str
    canal: str


@dataclass(frozen=True, slots=True)
class Notificacion:
    id: int
    licitacion_id: int | None
    licitacion_codigo: str | None
    tipo: str
    titulo: str
    mensaje: str | None
    leida: bool
    created_at: datetime


@dataclass(frozen=True, slots=True)
class LicitacionAlerta:
    id: int
    codigo: str
    nombre: str
    fecha_cierre: datetime


@dataclass(frozen=True, slots=True)
class PreferenciaUsuario:
    usuario_id: UUID
    dias_antes: list[int]
    alcance: str
    canal: str
