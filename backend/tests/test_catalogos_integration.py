"""Integración real: el repositorio SQL contra PostgreSQL migrado.

Se ejecuta solo cuando LICITDATA_TEST_DATABASE_URL apunta a una base con las
migraciones aplicadas. En la verificación de integración ese paso ocurre antes de pytest.
"""
import os

import pytest
from psycopg_pool import ConnectionPool

from licitdata.modules.catalogos.infrastructure.repository import PostgresCatalogosRepository

TEST_DATABASE_URL = os.getenv("LICITDATA_TEST_DATABASE_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="LICITDATA_TEST_DATABASE_URL no configurada",
    ),
]


@pytest.fixture(scope="module")
def repository():
    pool = ConnectionPool(TEST_DATABASE_URL, min_size=1, max_size=2, open=True)
    try:
        yield PostgresCatalogosRepository(pool)
    finally:
        pool.close()


def test_estados_coinciden_con_el_contrato_secop(repository):
    estados = repository.estados_licitacion()

    assert len(estados) == 15
    assert [estado.codigo for estado in estados] == list(range(101, 116))
    assert estados[0].nombre == "Presentación de oferta"
    assert estados[4].nombre == "Adjudicado"


def test_modalidades_coinciden_con_el_contrato_secop(repository):
    tipos = repository.tipos_licitacion()

    assert len(tipos) == 18
    codigos = {tipo.codigo for tipo in tipos}
    assert {"LIC-PUB", "MIN-C", "C-DIR", "SAMC"} <= codigos
    assert all(tipo.slug for tipo in tipos)


def test_monedas_solo_cop_y_usd(repository):
    monedas = repository.monedas()

    assert [(m.codigo_iso, m.simbolo) for m in monedas] == [("COP", "$"), ("USD", "US$")]


def test_areas_de_negocio(repository):
    areas = repository.areas_negocio()

    assert [area.nombre for area in areas] == [
        "Cloud",
        "Ciberseguridad",
        "Digital",
        "Infraestructura y Data Center",
        "Redes y Telecomunicaciones",
        "Soporte y Outsourcing TI",
    ]


def test_departamentos_de_colombia(repository):
    departamentos = repository.departamentos()

    assert len(departamentos) == 33
    por_codigo = {departamento.codigo: departamento.nombre for departamento in departamentos}
    assert por_codigo["11"] == "Distrito Capital de Bogotá"
    assert por_codigo["05"] == "Antioquia"
    assert por_codigo["99"] == "Vichada"
