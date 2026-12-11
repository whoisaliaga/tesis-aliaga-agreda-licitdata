"""Puertos de la auditoría de actividad."""
from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from ..domain.models import Actividad


class AuditoriaRepository(Protocol):
    def registrar(
        self,
        *,
        usuario_id: UUID | None,
        email: str | None,
        accion: str,
        exito: bool,
        ip: str | None,
        user_agent: str | None,
        detalle: dict | None,
    ) -> int: ...

    def listar(
        self,
        *,
        usuario_id: UUID | None,
        email: str | None,
        accion: str | None,
        desde: datetime | None,
        hasta: datetime | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Actividad], int]: ...

    def depurar(self, *, dias: int) -> int: ...
