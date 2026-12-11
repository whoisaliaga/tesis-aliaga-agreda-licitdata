"""Modelo de configuración de IA."""
from dataclasses import dataclass, field
from datetime import datetime

from .politica import MODELOS_PERMITIDOS


@dataclass(frozen=True, slots=True)
class EstadoProveedor:
    """Lo que la interfaz necesita de cada proveedor; nunca la clave."""

    clave: str
    nombre: str
    base_url: str
    variable_entorno: str
    modelos: tuple[str, ...]
    api_key_configurada: bool
    api_key_mask: str | None
    # "env" (gestionada por el servidor), "interfaz" o None si no hay key.
    origen: str | None = None


@dataclass(frozen=True, slots=True)
class ConfiguracionIA:
    proveedor: str
    base_url: str
    modelo: str
    api_key_configurada: bool
    api_key_mask: str | None
    actualizado_en: datetime | None
    modelos_disponibles: tuple[str, ...] = field(default=MODELOS_PERMITIDOS)
    proveedores: tuple[EstadoProveedor, ...] = ()


@dataclass(frozen=True, slots=True)
class ConfiguracionIACifrada:
    proveedor: str
    base_url: str
    modelo: str
    api_key_cifrada: str | None
    actualizado_en: datetime | None
