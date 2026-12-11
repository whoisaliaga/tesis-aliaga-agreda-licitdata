"""Puerto de configuración de IA."""
from typing import Protocol
from uuid import UUID

from ..domain.models import ConfiguracionIACifrada


class ConfiguracionIARepository(Protocol):
    def obtener(self) -> ConfiguracionIACifrada | None: ...

    def guardar(
        self,
        *,
        proveedor: str,
        base_url: str,
        modelo: str,
        api_key_cifrada: str | None,
        actualizado_por: UUID,
    ) -> ConfiguracionIACifrada: ...

    def claves_cifradas(self) -> dict[str, str]: ...

    def guardar_clave(
        self, *, proveedor: str, api_key_cifrada: str, actualizado_por: UUID
    ) -> None: ...

    def borrar_clave(self, proveedor: str) -> bool: ...
