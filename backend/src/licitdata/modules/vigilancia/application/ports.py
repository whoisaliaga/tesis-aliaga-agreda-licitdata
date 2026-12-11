"""Puertos de la vigilancia de oportunidades."""
from typing import Protocol

from ..domain.models import (
    Candidato,
    EnvioPendiente,
    ResultadoScreening,
)
from ..domain.scoring import CriteriosScoring


class AnalizadorScreening(Protocol):
    def disponible(self) -> bool: ...

    def puntuar(self, candidato: Candidato) -> ResultadoScreening: ...


class ProveedorCriterios(Protocol):
    """Criterios editables del score; se leen en cada pasada.

    ``None`` significa "sin criterios cargados": la pasada usa solo la IA, nunca
    descarta todo por falta de keywords.
    """

    def obtener(self) -> CriteriosScoring | None: ...


class ClienteTelegram(Protocol):
    def disponible(self) -> bool: ...

    def enviar(self, mensaje: str, botones: tuple = ()) -> None: ...


class VigilanciaRepository(Protocol):
    def candidatos(
        self,
        *,
        limite: int,
        areas: list[int],
        keywords: list[str],
        monto_minimo: float,
    ) -> list[Candidato]: ...

    def existe_screening(self, licitacion_id: int, input_hash: str) -> bool: ...

    def screenings_hoy(self, zona: str) -> int: ...

    def guardar_screening(
        self,
        licitacion_id: int,
        input_hash: str,
        resultado: ResultadoScreening,
    ) -> int: ...

    def guardar_error_screening(
        self,
        licitacion_id: int,
        input_hash: str,
        error: str,
    ) -> int: ...

    def encolar_envio(
        self,
        licitacion_id: int,
        *,
        canal: str,
        tipo: str,
    ) -> bool: ...

    def envios_pendientes(self, limite: int) -> list[EnvioPendiente]: ...

    def marcar_envio(
        self,
        envio_id: int,
        *,
        enviado: bool,
        error: str | None,
        max_intentos: int,
    ) -> None: ...
