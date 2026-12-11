"""Validación de filtros del read model."""
from datetime import date
from decimal import Decimal

import pytest

from licitdata.modules.identidad.domain.errors import ReglaNegocio
from licitdata.modules.licitaciones.domain.filtros import PAGE_SIZE_MAX, validar
from licitdata.modules.licitaciones.domain.models import FiltrosLicitacion


def test_defaults():
    f = validar(FiltrosLicitacion())

    assert f.page == 1
    assert f.page_size == 20
    assert f.sort_by == "fecha_publicacion"
    assert f.sort_dir == "desc"


def test_sort_desconocido_cae_al_default():
    f = validar(FiltrosLicitacion(sort_by="password; DROP TABLE", sort_dir="random"))

    assert f.sort_by == "fecha_publicacion"
    assert f.sort_dir == "desc"


def test_sort_valido_se_conserva():
    f = validar(FiltrosLicitacion(sort_by="monto_estimado", sort_dir="ASC"))

    assert f.sort_by == "monto_estimado"
    assert f.sort_dir == "asc"


@pytest.mark.parametrize("page", [0, -1])
def test_pagina_invalida(page):
    with pytest.raises(ReglaNegocio):
        validar(FiltrosLicitacion(page=page))


@pytest.mark.parametrize("size", [0, PAGE_SIZE_MAX + 1])
def test_page_size_invalido(size):
    with pytest.raises(ReglaNegocio):
        validar(FiltrosLicitacion(page_size=size))


def test_rango_de_monto_invertido():
    with pytest.raises(ReglaNegocio, match="monto desde"):
        validar(FiltrosLicitacion(monto_desde=Decimal("10"), monto_hasta=Decimal("5")))


def test_rango_de_fechas_invertido():
    with pytest.raises(ReglaNegocio, match="fecha desde"):
        validar(FiltrosLicitacion(fecha_desde=date(2026, 2, 1), fecha_hasta=date(2026, 1, 1)))


def test_rango_de_oferentes_invertido():
    with pytest.raises(ReglaNegocio, match="Oferentes desde"):
        validar(FiltrosLicitacion(oferentes_desde=5, oferentes_hasta=2))


def test_area_se_ignora_si_sin_clasificar():
    f = validar(FiltrosLicitacion(area=1, sin_clasificar=True))

    assert f.area is None
    assert f.sin_clasificar is True


def test_search_se_normaliza():
    assert validar(FiltrosLicitacion(search="  nube  ")).search == "nube"
    assert validar(FiltrosLicitacion(search="   ")).search is None
