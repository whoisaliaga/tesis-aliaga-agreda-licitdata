"""Schemas HTTP de configuración de IA."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class ProveedorIAOut(ApiModel):
    clave: str
    nombre: str
    base_url: str
    variable_entorno: str
    modelos: list[str]
    api_key_configurada: bool
    api_key_mask: str | None = None
    origen: str | None = None


class ConfiguracionIAOut(ApiModel):
    proveedor: str
    base_url: str
    modelo: str
    modelos_disponibles: list[str]
    api_key_configurada: bool
    api_key_mask: str | None = None
    actualizado_en: datetime | None = None
    proveedores: list[ProveedorIAOut] = []


class ActualizarConfiguracionIAIn(ApiModel):
    proveedor: str | None = None
    modelo: str
    api_key: str | None = None


class GuardarClaveIn(ApiModel):
    api_key: str


class PruebaIAOut(ApiModel):
    ok: bool
    mensaje: str
