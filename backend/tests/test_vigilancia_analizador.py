"""El prompt de screening usa los criterios guardados; el entorno es respaldo."""
from licitdata.modules.vigilancia.domain.models import ConfiguracionVigilancia
from licitdata.modules.vigilancia.domain.scoring import CriteriosScoring
from licitdata.modules.vigilancia.infrastructure.analizador import AnalizadorScreeningLLMAPI

_ENV = ConfiguracionVigilancia(
    enabled=True, zona="America/Bogota", hora_inicio=8, hora_fin=18, dias={1},
    max_screenings_dia=1, lote=1, areas=[9], keywords=["env"], monto_minimo=5.0,
    umbral=70, telegram_enabled=False, telegram_max_intentos=1,
)


class _Proveedor:
    def __init__(self, criterios):
        self._criterios = criterios

    def obtener(self):
        return self._criterios


def test_usa_los_criterios_guardados():
    guardados = CriteriosScoring(
        keywords={"nube": 20}, exclusiones=["obra civil"], entidades=["ministerio"],
        monto_minimo=100.0, monto_maximo=900.0, areas=[3],
    )
    analizador = AnalizadorScreeningLLMAPI(None, _ENV, _Proveedor(guardados))

    assert analizador._criterios_dict() == {
        "areas": [3],
        "palabras_clave": ["nube"],
        "exclusiones": ["obra civil"],
        "entidades_prioritarias": ["ministerio"],
        "monto_minimo": 100.0,
        "monto_maximo": 900.0,
    }


def test_sin_criterios_guardados_usa_el_entorno():
    analizador = AnalizadorScreeningLLMAPI(None, _ENV, _Proveedor(None))

    assert analizador._criterios_dict() == {
        "areas": [9], "palabras_clave": ["env"], "monto_minimo": 5.0,
    }
