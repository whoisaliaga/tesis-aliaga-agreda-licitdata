"""Modelo de la actividad registrada."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Actividad:
    """Una acción de un usuario, con cuándo y desde dónde."""

    id: int
    usuario_id: UUID | None
    email: str | None
    accion: str
    exito: bool
    ip: str | None
    user_agent: str | None
    detalle: dict[str, Any] | None
    created_at: datetime
