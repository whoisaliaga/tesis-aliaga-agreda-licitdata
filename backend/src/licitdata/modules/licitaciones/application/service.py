"""Casos de uso de licitaciones."""
from collections.abc import Iterator
from uuid import UUID

from licitdata.shared.errors import NotFoundError

from ..domain.filtros import validar
from ..domain.models import (
    EstadoConteo,
    FiltrosLicitacion,
    LicitacionDetalle,
    PaginaLicitaciones,
)
from .ports import LicitacionesRepository


class LicitacionesService:
    def __init__(self, repository: LicitacionesRepository) -> None:
        self._repo = repository

    def listar(self, *, usuario_id: UUID, filtros: FiltrosLicitacion) -> PaginaLicitaciones:
        normalizados = validar(filtros)
        items, total = self._repo.listar(normalizados, usuario_id)
        return PaginaLicitaciones(
            items=items,
            page=normalizados.page,
            page_size=normalizados.page_size,
            total_records=total,
        )

    def exportar(
        self, *, usuario_id: UUID, filtros: FiltrosLicitacion, limite: int = 10000
    ) -> Iterator:
        """Entrega las filas del export por tramos: el CSV se arma al vuelo."""
        normalizados = validar(filtros)
        return self._repo.exportar(normalizados, usuario_id, limite=limite)

    def detalle(self, *, codigo: str, usuario_id: UUID) -> LicitacionDetalle:
        licitacion = self._repo.obtener(codigo, usuario_id)
        if licitacion is None:
            raise NotFoundError("Licitación no encontrada")
        return licitacion

    def seguir(self, *, usuario_id: UUID, codigo: str) -> None:
        if not self._repo.seguir(usuario_id, codigo):
            raise NotFoundError("Licitación no encontrada")

    def dejar_de_seguir(self, *, usuario_id: UUID, codigo: str) -> None:
        if not self._repo.dejar_de_seguir(usuario_id, codigo):
            raise NotFoundError("Licitación no encontrada")

    def estadisticas(
        self, *, area: int | None, sin_clasificar: bool | None
    ) -> list[EstadoConteo]:
        return self._repo.estadisticas(area, sin_clasificar)
