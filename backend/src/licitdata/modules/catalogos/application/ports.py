"""Puerto de persistencia de catálogos.

La aplicación no conoce PostgreSQL: solo este contrato.
"""
from typing import Protocol

from ..domain.models import (
    AreaNegocio,
    Departamento,
    EstadoLicitacion,
    Moneda,
    TipoLicitacion,
)


class CatalogosRepository(Protocol):
    def estados_licitacion(self) -> list[EstadoLicitacion]: ...

    def tipos_licitacion(self) -> list[TipoLicitacion]: ...

    def monedas(self) -> list[Moneda]: ...

    def areas_negocio(self) -> list[AreaNegocio]: ...

    def departamentos(self) -> list[Departamento]: ...
