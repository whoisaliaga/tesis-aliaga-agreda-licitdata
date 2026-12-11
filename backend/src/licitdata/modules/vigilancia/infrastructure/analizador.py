"""Adaptador de screening contra el proveedor de IA (MiniMax).

Reutiliza el cliente OpenAI-compatible y el prompt liviano del módulo `ia`.
No descarga documentos ni hace OCR: sólo evalúa metadatos del proceso.
"""
from __future__ import annotations

import time

from licitdata.modules.configuracion_ia.application.service import ConfiguracionIAService
from licitdata.modules.ia.application.errores import ErrorIA
from licitdata.modules.ia.application.prompts import prompt_screening
from licitdata.modules.ia.application.validacion import validar_screening
from licitdata.modules.ia.infrastructure.cliente import LLMAPIClient

from ..application.ports import ProveedorCriterios
from ..domain.models import Candidato, ConfiguracionVigilancia, ResultadoScreening


class AnalizadorScreeningLLMAPI:
    def __init__(
        self,
        configuracion: ConfiguracionIAService,
        criterios: ConfiguracionVigilancia,
        proveedor: ProveedorCriterios | None = None,
    ) -> None:
        self._configuracion = configuracion
        self._criterios = criterios
        self._proveedor = proveedor

    def disponible(self) -> bool:
        return self._configuracion.credenciales() is not None

    def puntuar(self, candidato: Candidato) -> ResultadoScreening:
        credenciales = self._configuracion.credenciales()
        if credenciales is None:
            raise ErrorIA("La IA no está configurada")

        sistema, usuario, esquema = prompt_screening(
            self._candidato(candidato), self._criterios_dict()
        )
        inicio = time.perf_counter()
        datos, uso = LLMAPIClient(credenciales).completar_json(
            sistema, usuario, esquema=esquema
        )
        validado, _ = validar_screening(datos)
        latencia = int((time.perf_counter() - inicio) * 1000)

        return ResultadoScreening(
            interes=int(validado["interes"]),
            decision=validado["decision"],
            motivos=list(validado.get("motivos") or []),
            senales=list(validado.get("senales") or []),
            modelo=credenciales.modelo,
            tokens_entrada=int(uso.get("prompt_tokens") or 0),
            tokens_salida=int(uso.get("completion_tokens") or 0),
            latencia_ms=latencia,
        )

    @staticmethod
    def _candidato(candidato: Candidato) -> dict:
        return {
            "codigo": candidato.codigo,
            "nombre": candidato.nombre,
            "descripcion": candidato.descripcion,
            "organismo": candidato.organismo,
            "monto_estimado": candidato.monto_estimado,
            "moneda": candidato.moneda_iso,
            "fecha_cierre": candidato.fecha_cierre,
            "areas": candidato.area_codigos,
            "participamos": candidato.participamos,
        }

    def _criterios_dict(self) -> dict:
        # Los criterios editables (base de datos) mandan; el entorno es el
        # respaldo cuando todavía no se guardó ninguno.
        guardados = self._proveedor.obtener() if self._proveedor else None
        if guardados is not None:
            return {
                "areas": guardados.areas,
                "palabras_clave": list(guardados.keywords),
                "exclusiones": guardados.exclusiones,
                "entidades_prioritarias": guardados.entidades,
                "monto_minimo": guardados.monto_minimo,
                "monto_maximo": guardados.monto_maximo,
            }
        return {
            "areas": self._criterios.areas,
            "palabras_clave": self._criterios.keywords,
            "monto_minimo": self._criterios.monto_minimo,
        }


def crear_analizador(
    pool,
    criterios: ConfiguracionVigilancia,
    proveedor: ProveedorCriterios | None = None,
) -> AnalizadorScreeningLLMAPI:
    from licitdata.modules.configuracion_ia.infrastructure.repository import (
        PostgresConfiguracionIARepository,
    )

    return AnalizadorScreeningLLMAPI(
        ConfiguracionIAService(PostgresConfiguracionIARepository(pool)), criterios, proveedor
    )
