"""Cliente HTTP para proveedores OpenAI-compatibles (MiniMax, LLMAPI, OpenRouter, SubQ)."""
from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

import httpx

from licitdata.shared.metrics import (
    LLMAPI_DURACION,
    LLMAPI_REINTENTOS,
    LLMAPI_RESPUESTAS,
    LLMAPI_TOKENS,
)

from ..application.errores import ErrorIA
from ..domain.models import CredencialesIA

logger = logging.getLogger("licitdata.ia")

# El p99 medido de una llamada es 17.6 s: con 180 s de timeout, un análisis
# podía quedar colgado casi 19 minutos. 60 s deja margen sin pagar el peor
# caso de una llamada sana.
TIMEOUT_SEGUNDOS = 60.0

# Reintentos acotados: 5 reintentos con esperas de 2/4/8/16/32 s volvían a
# enviar el prompt completo (3.436 tokens) cinco veces.
REINTENTOS_HTTP = 2
# Un reintento cuando la respuesta no es JSON válido.
REINTENTOS_JSON = 1

# Tope del turno del asistente que se reenvía al proveedor: el payload no
# puede crecer sin límite entre intentos.
MAX_CONTENIDO_ASISTENTE = 1000

_CERCO = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)
# MiniMax devuelve el razonamiento en `reasoning_content` cuando
# `reasoning_split` está activo; si no, lo deja dentro de `content` envuelto
# en <think>. Se elimina antes de parsear el JSON.
_PENSAMIENTO = re.compile(r"<think\b[^>]*>.*?(?:</think\s*>|$)", re.DOTALL | re.IGNORECASE)


def _parsear(contenido: str) -> dict | None:
    texto = _PENSAMIENTO.sub("", contenido).strip()
    coincidencia = _CERCO.search(texto)
    if coincidencia:
        texto = coincidencia.group(1).strip()
    try:
        valor = json.loads(texto)
    except json.JSONDecodeError:
        return None
    return valor if isinstance(valor, dict) else None


class LLMAPIClient:
    def __init__(
        self, credenciales: CredencialesIA, *, timeout: float = TIMEOUT_SEGUNDOS
    ) -> None:
        self._credenciales = credenciales
        self._timeout = timeout

    def completar_json(
        self, sistema: str, usuario: str, *, esquema: dict | None = None
    ) -> tuple[dict, dict[str, Any]]:
        mensajes = [
            {"role": "system", "content": sistema},
            {"role": "user", "content": usuario},
        ]
        ultimo_error = ""
        intentos_http = 0
        intentos_json = 0
        while True:
            inicio = time.perf_counter()
            respuesta = self._post(mensajes)
            LLMAPI_DURACION.observe(time.perf_counter() - inicio)
            LLMAPI_RESPUESTAS.labels(str(respuesta.status_code)).inc()
            if (
                respuesta.status_code in {429, 500, 502, 503, 504}
                and intentos_http < REINTENTOS_HTTP
            ):
                intentos_http += 1
                LLMAPI_REINTENTOS.labels(str(respuesta.status_code)).inc()
                retry_after = respuesta.headers.get("Retry-After", "")
                espera = (
                    float(retry_after)
                    if retry_after.replace(".", "", 1).isdigit()
                    else min(2 ** intentos_http, 60)
                )
                logger.warning(
                    "LLMAPI %s; reintento en %ss", respuesta.status_code, espera
                )
                time.sleep(espera)
                continue
            respuesta.raise_for_status()
            cuerpo = respuesta.json()
            contenido = (
                cuerpo.get("choices", [{}])[0].get("message", {}).get("content", "")
            )
            datos = _parsear(contenido)
            if datos is not None:
                uso = cuerpo.get("usage", {})
                self._contar_tokens(uso)
                return datos, uso
            ultimo_error = contenido[:300]
            if intentos_json >= REINTENTOS_JSON:
                break
            intentos_json += 1
            # El turno anterior se reenvía recortado: el payload no crece
            # entre intentos (antes sumo hasta 4.000 caracteres por intento).
            mensajes.append(
                {"role": "assistant", "content": contenido[:MAX_CONTENIDO_ASISTENTE]}
            )
            mensajes.append(
                {
                    "role": "user",
                    "content": (
                        "La respuesta anterior no era JSON válido. Devuelve "
                        "ÚNICAMENTE el objeto JSON solicitado, sin texto adicional."
                    ),
                }
            )
        raise ErrorIA(f"La IA no devolvió JSON válido: {ultimo_error}")

    def _contar_tokens(self, uso: dict[str, Any]) -> None:
        entrada = int(uso.get("prompt_tokens") or 0)
        salida = int(uso.get("completion_tokens") or 0)
        if entrada:
            LLMAPI_TOKENS.labels("entrada").inc(entrada)
        if salida:
            LLMAPI_TOKENS.labels("salida").inc(salida)

    def _post(self, mensajes: list[dict]) -> httpx.Response:
        payload: dict[str, Any] = {
            "model": self._credenciales.modelo,
            "messages": mensajes,
            # json_object + prompt basta; no se usa json_schema estricto.
            "response_format": {"type": "json_object"},
            # Parámetros propios del proveedor (ver configuracion_ia/politica.py):
            # MiniMax recorta y separa el razonamiento; LLMAPI y OpenRouter fijan
            # temperature; SubQ quita response_format con un valor None.
            **self._credenciales.parametros,
        }
        payload = {clave: valor for clave, valor in payload.items() if valor is not None}
        return httpx.post(
            f"{self._credenciales.base_url.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {self._credenciales.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=self._timeout,
        )
