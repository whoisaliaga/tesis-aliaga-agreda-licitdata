"""Catálogos en memoria."""
from licitdata.modules.catalogos.domain.models import (
    AreaNegocio,
    Departamento,
    EstadoLicitacion,
    Moneda,
    TipoLicitacion,
)


class FakeCatalogosRepository:
    def estados_licitacion(self) -> list[EstadoLicitacion]:
        return [
            EstadoLicitacion(codigo=101, nombre="Presentación de oferta"),
            EstadoLicitacion(codigo=105, nombre="Adjudicado", descripcion="Proceso con adjudicatario"),
        ]

    def tipos_licitacion(self) -> list[TipoLicitacion]:
        return [
            TipoLicitacion(codigo="LIC-PUB", nombre="Licitación pública", slug="lic-pub"),
            TipoLicitacion(codigo="MIN-C", nombre="Mínima cuantía", slug="min-c"),
        ]

    def monedas(self) -> list[Moneda]:
        return [
            Moneda(codigo=1, nombre="Peso Colombiano", simbolo="$", codigo_iso="COP"),
            Moneda(codigo=2, nombre="Dólar Americano", simbolo="US$", codigo_iso="USD"),
        ]

    def areas_negocio(self) -> list[AreaNegocio]:
        return [AreaNegocio(codigo=1, nombre="Cloud")]

    def departamentos(self) -> list[Departamento]:
        return [
            Departamento(codigo="05", nombre="Antioquia"),
            Departamento(codigo="11", nombre="Distrito Capital de Bogotá"),
        ]
