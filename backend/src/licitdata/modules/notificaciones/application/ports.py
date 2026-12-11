"""Puertos de notificaciones."""
from datetime import date
from typing import Protocol
from uuid import UUID

from ..domain.models import (
    LicitacionAlerta,
    Notificacion,
    PreferenciaAlerta,
    PreferenciaUsuario,
)


class NotificacionesRepository(Protocol):
    def preferencia(self, usuario_id: UUID) -> PreferenciaAlerta: ...

    def guardar_preferencia(
        self, usuario_id: UUID, *, dias_antes: list[int], alcance: str, canal: str
    ) -> PreferenciaAlerta: ...

    def preferencias_de_usuarios(self) -> list[PreferenciaUsuario]: ...

    def licitaciones_para_alerta(
        self, usuario_id: UUID, dias: int, alcance: str
    ) -> list[LicitacionAlerta]: ...

    def registrar_alerta(
        self, usuario_id: UUID, licitacion_id: int, dias: int, fecha_cierre: date
    ) -> bool: ...

    def crear_notificacion(
        self,
        *,
        usuario_id: UUID,
        licitacion_id: int | None,
        licitacion_codigo: str | None,
        titulo: str,
        mensaje: str | None,
    ) -> int: ...

    def listar(
        self, usuario_id: UUID, offset: int, limit: int
    ) -> tuple[list[Notificacion], int, int]: ...

    def contar_no_leidas(self, usuario_id: UUID) -> int: ...

    def marcar_leida(self, usuario_id: UUID, notificacion_id: int) -> bool: ...

    def marcar_todas(self, usuario_id: UUID) -> int: ...
