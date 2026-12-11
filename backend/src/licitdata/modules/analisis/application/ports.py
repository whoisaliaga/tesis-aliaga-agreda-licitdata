"""Errores y puertos de análisis."""
from typing import Protocol

from licitdata.shared.errors import AppError

from ...ia.domain.models import ResultadoIA
from ..domain.models import Analisis, ContextoLicitacion, TextoDocumento


class IANoConfigurada(AppError):
    status_code = 503
    code = "ai_not_configured"


class AnalizadorIA(Protocol):
    def disponible(self) -> bool: ...

    def analizar(self, contexto: dict) -> ResultadoIA: ...


class AnalisisRepository(Protocol):
    def licitacion(self, codigo: str) -> ContextoLicitacion | None: ...

    def obtener(self, licitacion_id: int) -> Analisis | None: ...

    def preparar(
        self, licitacion_id: int, usuario_id
    ) -> tuple[Analisis, bool]: ...

    def reclamar_siguiente(self) -> tuple[int, str, object] | None: ...

    def reanudar_interrumpidos(self) -> int: ...

    def actualizar_estado(
        self, analisis_id: int, estado: str, error: str | None = None
    ) -> None: ...

    def refrescar_latido(self, analisis_id: int) -> None: ...

    def guardar_contexto(self, analisis_id: int, contexto: dict, input_hash: str) -> None: ...

    def guardar_resultado(
        self,
        analisis_id: int,
        resultado: dict,
        resumen: str | None,
        recomendacion: str | None,
        confianza: int | None,
        uso: dict | None = None,
        advertencias: list | None = None,
    ) -> None: ...

    def marcar_revisado(
        self, analisis_id: int, usuario_id, notas: str | None
    ) -> None: ...

    def listar(self, limite: int) -> list[Analisis]: ...

    def oferentes(self, licitacion_id: int) -> list[dict]: ...

    def servicios_catalogo(self) -> list[dict]: ...

    def documentos_contexto(self, licitacion_id: int) -> list[dict]: ...

    def faltantes(self, licitacion_id: int) -> list[dict]: ...

    def textos(self, licitacion_id: int) -> list[TextoDocumento]: ...

    def hash_insumos(self, licitacion_id: int) -> str: ...
