"""Puertos de la vertical de ingesta."""
from collections.abc import Iterator
from datetime import date
from typing import Protocol

from ..domain.models import Proceso, ResultadoSincronizacion


class FuenteProcesos(Protocol):
    def iterar(
        self, desde: date, hasta: date, limite: int | None = None
    ) -> Iterator[list[dict]]: ...

    def iterar_actualizados(
        self, desde: date, hasta: date, limite: int | None = None
    ) -> Iterator[list[dict]]: ...

    def iterar_abiertos(self) -> Iterator[list[dict]]: ...


class FuenteProponentes(Protocol):
    def codigos_de_empresa(self, nits: list[str]) -> set[str]: ...


class IngestaRepository(Protocol):
    def iniciar(self, desde: date, hasta: date) -> ResultadoSincronizacion: ...

    def encolar(self, desde: date, hasta: date) -> ResultadoSincronizacion: ...

    def reclamar_pendiente(self) -> tuple[int, date, date] | None: ...

    def finalizar(
        self,
        sync_id: int,
        *,
        estado: str,
        leidas: int,
        insertadas: int,
        actualizadas: int,
        errores: int,
        mensaje: str | None = None,
    ) -> None: ...

    def upsert(self, procesos: list[Proceso]) -> tuple[int, int]: ...

    def marcar_participacion(self, codigos: list[str]) -> int: ...

    def retener_cerradas(self, meses: int = 24, hard: bool = False) -> int: ...

    def listar(
        self, offset: int, limit: int
    ) -> tuple[list[ResultadoSincronizacion], int]: ...

    def obtener(self, sync_id: int) -> ResultadoSincronizacion | None: ...

    def cargar_departamentos(self) -> dict[str, str]: ...

    def cargar_areas(self) -> list[tuple[int, list[str]]]: ...
