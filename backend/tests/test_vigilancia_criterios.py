"""Criterios editables del score: validación y API admin."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.errors import ReglaNegocio
from licitdata.modules.identidad.domain.models import Rol, Usuario
from licitdata.modules.vigilancia.api.router import get_criterios_service
from licitdata.modules.vigilancia.application.criterios import (
    CriteriosService,
    criterios_a_dict,
    criterios_desde_dict,
)
from licitdata.modules.vigilancia.domain.scoring import CriteriosScoring


class FakeCriteriosRepository:
    def __init__(self, criterios: CriteriosScoring | None = None) -> None:
        self.criterios = criterios
        self.actor = None

    def obtener(self):
        return self.criterios

    def guardar(self, criterios, *, actor_id):
        self.criterios = criterios
        self.actor = actor_id


def _servicio(criterios=None):
    repo = FakeCriteriosRepository(criterios)
    return CriteriosService(repo), repo


def test_normaliza_y_deduplica_frases():
    servicio, repo = _servicio()
    actor = uuid4()

    guardados = servicio.actualizar(
        CriteriosScoring(
            keywords={"  Computación en la NUBE ": 25},
            exclusiones=["Obra Civil", "obra civil", " "],
            entidades=["Ministerio"],
        ),
        actor_id=actor,
    )

    assert guardados.keywords == {"computacion en la nube": 25}
    assert guardados.exclusiones == ["obra civil"]
    assert guardados.entidades == ["ministerio"]
    assert repo.criterios == guardados
    assert repo.actor == actor


@pytest.mark.parametrize(
    ("criterios", "mensaje"),
    [
        (CriteriosScoring(keywords={}), "Debe haber al menos una keyword"),
        (CriteriosScoring(keywords={"nube": 0}), "El peso de 'nube' debe estar entre 1 y 100"),
        (
            CriteriosScoring(keywords={"nube": 10}, banda_baja=80, banda_alta=80),
            "Las bandas deben cumplir 0 ≤ baja < alta ≤ 100",
        ),
        (
            CriteriosScoring(keywords={"nube": 10}, monto_minimo=-1),
            "El monto mínimo no puede ser negativo",
        ),
        (
            CriteriosScoring(keywords={"nube": 10}, monto_minimo=10, monto_maximo=5),
            "El monto mínimo no puede superar al máximo",
        ),
    ],
)
def test_rechaza_criterios_invalidos(criterios, mensaje):
    servicio, repo = _servicio()

    with pytest.raises(ReglaNegocio) as error:
        servicio.actualizar(criterios, actor_id=uuid4())

    assert str(error.value) == mensaje
    assert repo.criterios is None


def test_roundtrip_dict():
    criterios = CriteriosScoring(keywords={"nube": 20}, monto_minimo=100.0, areas=[3])

    assert criterios_desde_dict(criterios_a_dict(criterios)) == criterios


def _api(rol=Rol.SUPERADMIN, criterios=None):
    servicio, repo = _servicio(criterios)
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: Usuario(
        id=uuid4(), email="ana@example.com", nombre="Ana", rol=rol, activo=True
    )
    app.dependency_overrides[get_criterios_service] = lambda: servicio
    return TestClient(app), repo


def test_api_get_sin_criterios_indica_no_configurados():
    api, _ = _api()

    with api:
        respuesta = api.get("/api/v1/admin/vigilancia/criterios")

    assert respuesta.status_code == 200
    assert respuesta.json()["configurados"] is False


def test_api_put_guarda_y_devuelve_normalizado():
    api, repo = _api()

    with api:
        respuesta = api.put(
            "/api/v1/admin/vigilancia/criterios",
            json={
                "keywords": {"Ciberseguridad": 30},
                "exclusiones": ["Obra civil"],
                "montoMinimo": 200000000,
                "bandaBaja": 30,
                "bandaAlta": 80,
            },
        )
        invalida = api.put(
            "/api/v1/admin/vigilancia/criterios", json={"keywords": {}}
        )

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["keywords"] == {"ciberseguridad": 30}
    assert cuerpo["exclusiones"] == ["obra civil"]
    assert cuerpo["montoMinimo"] == 200000000
    assert cuerpo["configurados"] is True
    assert repo.criterios.keywords == {"ciberseguridad": 30}
    assert invalida.status_code == 400


def test_api_no_admin():
    api, _ = _api(Rol.ANALISTA)

    with api:
        assert api.get("/api/v1/admin/vigilancia/criterios").status_code == 403
        assert (
            api.put("/api/v1/admin/vigilancia/criterios", json={"keywords": {"x": 1}}).status_code
            == 403
        )
