"""Adaptador de IA contra LLMAPI."""
from __future__ import annotations

import logging
import time

from licitdata.modules.configuracion_ia.application.service import ConfiguracionIAService

from ..application.errores import ErrorIA
from ..application.prompts import VERSION_PROMPT, prompt_presente
from ..application.validacion import validar_presente
from ..domain.models import ResultadoIA, UsoIA
from .cliente import LLMAPIClient

logger = logging.getLogger("licitdata.ia")


class AnalizadorLLMAPI:
    def __init__(self, configuracion: ConfiguracionIAService) -> None:
        self._configuracion = configuracion

    def disponible(self) -> bool:
        return self._configuracion.credenciales() is not None

    def analizar(self, contexto: dict) -> ResultadoIA:
        sistema, usuario, esquema = prompt_presente(contexto)
        documentos = {
            (documento.get("documento") or documento.get("nombre") or "")
            for documento in contexto.get("textos") or []
        }
        return self._ejecutar(sistema, usuario, esquema, validar_presente, documentos)

    def _ejecutar(self, sistema, usuario, esquema, validador, ids) -> ResultadoIA:
        credenciales = self._configuracion.credenciales()
        if credenciales is None:
            raise ErrorIA("La IA no está configurada")
        inicio = time.perf_counter()
        datos, uso = LLMAPIClient(credenciales).completar_json(
            sistema, usuario, esquema=esquema
        )
        validado, advertencias = validador(datos, ids)
        latencia = int((time.perf_counter() - inicio) * 1000)
        return ResultadoIA(
            datos=validado,
            uso=UsoIA(
                modelo=credenciales.modelo,
                prompt_version=VERSION_PROMPT,
                tokens_entrada=int(uso.get("prompt_tokens") or 0),
                tokens_salida=int(uso.get("completion_tokens") or 0),
                latencia_ms=latencia,
            ),
            advertencias=advertencias,
        )


def crear_analizador(pool) -> AnalizadorLLMAPI:
    from licitdata.modules.configuracion_ia.infrastructure.repository import (
        PostgresConfiguracionIARepository,
    )

    return AnalizadorLLMAPI(ConfiguracionIAService(PostgresConfiguracionIARepository(pool)))
