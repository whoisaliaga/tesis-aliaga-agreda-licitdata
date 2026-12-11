"""Adaptador de IA pendiente de configurar.

La conexión real se implementará al final, contra la configuración de Administración.
Mientras no exista, el análisis recopila los insumos y termina en estado `sin_ia`.
"""
from ...ia.domain.models import ResultadoIA
from ..application.ports import AnalizadorIA, IANoConfigurada


class AnalizadorNoConfigurado(AnalizadorIA):
    def disponible(self) -> bool:
        return False

    def analizar(self, contexto: dict) -> ResultadoIA:
        raise IANoConfigurada(
            "La IA no está configurada. Define la API key en Administración → Configuración IA."
        )
