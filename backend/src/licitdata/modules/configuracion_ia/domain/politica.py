"""Política de proveedores y modelos de IA permitidos.

Cada proveedor es OpenAI-compatible. La API key nunca se guarda en la base: se
lee del `.env` en la variable de cada proveedor. El administrador elige en la
interfaz qué proveedor está activo y con qué modelo.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any


@dataclass(frozen=True, slots=True)
class Proveedor:
    clave: str
    nombre: str
    base_url: str
    variable_entorno: str
    modelos: tuple[str, ...]
    url_prueba: str
    # Parámetros extra del cuerpo de /chat/completions propios del proveedor.
    parametros: MappingProxyType = field(default_factory=lambda: MappingProxyType({}))

    @property
    def modelo_default(self) -> str:
        return self.modelos[0]


def _p(**valores: Any) -> MappingProxyType:
    return MappingProxyType(valores)


PROVEEDORES: dict[str, Proveedor] = {
    "minimax": Proveedor(
        clave="minimax",
        nombre="MiniMax",
        base_url="https://api.minimax.io/v1",
        variable_entorno="MINIMAX_API_KEY",
        # M Plan solo incluye este modelo de texto (verificado 2026-11-16).
        modelos=("MiniMax-M3.1-Flash",),
        url_prueba="https://api.minimax.io/v1/models",
        # MiniMax ignora `temperature` y razona aunque no se pida: `low` recorta
        # el razonamiento y `reasoning_split` lo saca de `content`.
        parametros=_p(reasoning_effort="low", reasoning_split=True),
    ),
    "llmapi": Proveedor(
        clave="llmapi",
        nombre="LLMAPI",
        base_url="https://api.llmapi.ai/v1",
        variable_entorno="LLMAPI_API_KEY",
        modelos=("deepseek-v4.1-flash-1017", "gemma-4-31b-it"),
        url_prueba="https://api.llmapi.ai/v1/models",
        parametros=_p(temperature=0.2),
    ),
    "openrouter": Proveedor(
        clave="openrouter",
        nombre="OpenRouter",
        base_url="https://openrouter.ai/api/v1",
        variable_entorno="OPENROUTER_API_KEY",
        # Modelos económicos con salida JSON (catálogo verificado 2026-11-16).
        modelos=(
            "deepseek/deepseek-v4.1-flash-1017",
            "google/gemini-2.5-flash-lite",
            "anthropic/claude-haiku-5.5",
            "openai/gpt-6-luna",
        ),
        # /models es público en OpenRouter; /key sí valida la clave.
        url_prueba="https://openrouter.ai/api/v1/key",
        parametros=_p(temperature=0.2),
    ),
    "subq": Proveedor(
        clave="subq",
        nombre="SubQ",
        base_url="https://api.subq.ai/v1",
        variable_entorno="SUBQ_API_KEY",
        # Único modelo de SubQ con /chat/completions; subq-snap-1.3 usa otro
        # endpoint (Decisions). Documentación consultada el 2026-12-08.
        modelos=("subq-savant-1.4",),
        url_prueba="https://api.subq.ai/v1/models",
        # Savant fija temperature en 1 (otro valor da 400), siempre razona y
        # devuelve el razonamiento aparte de `content`. Solo documenta
        # `json_schema`, así que no se envía `response_format` (None lo quita)
        # y el JSON se pide en el prompt, como en el resto de proveedores.
        parametros=_p(reasoning_effort="low", response_format=None),
    ),
}

PROVEEDOR_DEFAULT = "minimax"

# Compatibilidad: el proveedor por defecto expuesto como constantes.
PROVEEDOR = PROVEEDOR_DEFAULT
BASE_URL = PROVEEDORES[PROVEEDOR_DEFAULT].base_url
MODELOS_PERMITIDOS = PROVEEDORES[PROVEEDOR_DEFAULT].modelos
MODELO_DEFAULT = PROVEEDORES[PROVEEDOR_DEFAULT].modelo_default


def proveedor(clave: str | None) -> Proveedor:
    """Proveedor por clave; uno desconocido cae en el de por defecto."""
    return PROVEEDORES.get(clave or "", PROVEEDORES[PROVEEDOR_DEFAULT])
