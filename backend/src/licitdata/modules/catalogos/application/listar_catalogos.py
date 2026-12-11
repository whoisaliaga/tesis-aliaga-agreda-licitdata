"""Casos de uso de catálogos."""
from ..domain.models import Catalogos
from .ports import CatalogosRepository


class ListarCatalogos:
    def __init__(self, repository: CatalogosRepository) -> None:
        self._repository = repository

    def completo(self) -> Catalogos:
        return Catalogos(
            estados_licitacion=self._repository.estados_licitacion(),
            tipos_licitacion=self._repository.tipos_licitacion(),
            monedas=self._repository.monedas(),
            areas_negocio=self._repository.areas_negocio(),
            departamentos=self._repository.departamentos(),
        )

    def estados(self):
        return self._repository.estados_licitacion()

    def tipos(self):
        return self._repository.tipos_licitacion()

    def monedas(self):
        return self._repository.monedas()

    def areas(self):
        return self._repository.areas_negocio()

    def departamentos(self):
        return self._repository.departamentos()
