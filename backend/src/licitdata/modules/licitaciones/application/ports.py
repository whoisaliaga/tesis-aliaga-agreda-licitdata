"""Puerto de persistencia del read model de licitaciones."""
from collections.abc import Iterator
from typing import Protocol
from uuid import UUID

from ..domain.models import (
    EstadoConteo,
    FiltrosLicitacion,
    LicitacionDetalle,
    LicitacionResumen,
)


class LicitacionesRepository(Protocol):
    def listar(
        self, filtros: FiltrosLicitacion, usuario_id: UUID
    ) -> tuple[list[LicitacionResumen], int]: ...

    def exportar(
        self, filtros: FiltrosLicitacion, usuario_id: UUID, limite: int = 10000
    ) -> Iterator[LicitacionResumen]: ...

    def obtener(self, codigo: str, usuario_id: UUID) -> LicitacionDetalle | None: ...

    def seguir(self, usuario_id: UUID, codigo: str) -> bool: ...

    def dejar_de_seguir(self, usuario_id: UUID, codigo: str) -> bool: ...

    def estadisticas(
        self, area: int | None, sin_clasificar: bool | None
    ) -> list[EstadoConteo]: ...
