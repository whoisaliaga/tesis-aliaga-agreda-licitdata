"""Esquemas públicos de la auditoría de actividad."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ActividadOut(BaseModel):
    """Una acción registrada de un usuario."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )

    id: int
    usuario_id: UUID | None = None
    email: str | None = None
    accion: str
    exito: bool
    ip: str | None = None
    user_agent: str | None = None
    detalle: dict[str, Any] | None = None
    created_at: datetime


class ActividadPaginaOut(BaseModel):
    """Página de actividad con su total."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )

    items: list[ActividadOut]
    page: int
    page_size: int
    total_records: int


class AccionesOut(BaseModel):
    """Acciones que la aplicación registra."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )

    acciones: list[str]
