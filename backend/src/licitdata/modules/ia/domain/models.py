"""Modelos compartidos de IA."""
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class CredencialesIA:
    base_url: str
    modelo: str
    api_key: str
    # Parámetros del proveedor que se suman al cuerpo de /chat/completions.
    parametros: dict = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class UsoIA:
    modelo: str
    prompt_version: str
    tokens_entrada: int = 0
    tokens_salida: int = 0
    latencia_ms: int = 0


@dataclass(frozen=True, slots=True)
class ResultadoIA:
    datos: dict
    uso: UsoIA
    advertencias: list[str] = field(default_factory=list)
