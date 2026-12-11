from licitdata.modules.catalogos.application.listar_catalogos import ListarCatalogos

from .conftest import FakeCatalogosRepository


def test_completo_agrupa_todos_los_catalogos():
    catalogos = ListarCatalogos(FakeCatalogosRepository()).completo()

    assert len(catalogos.estados_licitacion) == 2
    assert len(catalogos.tipos_licitacion) == 2
    assert len(catalogos.monedas) == 2
    assert len(catalogos.areas_negocio) == 1
    assert len(catalogos.departamentos) == 2


def test_casos_de_uso_individuales_delegan_en_el_repositorio():
    use_case = ListarCatalogos(FakeCatalogosRepository())

    assert use_case.estados()[0].codigo == 101
    assert use_case.tipos()[0].codigo == "LIC-PUB"
    assert use_case.monedas()[0].codigo_iso == "COP"
    assert use_case.areas()[0].nombre == "Cloud"
    assert use_case.departamentos()[0].codigo == "05"
