"""Score determinístico por bandas: el código resuelve lo obvio sin IA."""
from decimal import Decimal

from licitdata.modules.vigilancia.domain.scoring import (
    ALTA,
    BAJA,
    DESCARTADA,
    GRIS,
    PREFIJO_REGLAS,
    CriteriosScoring,
    normalizar,
    puntuar,
)

from .fakes.vigilancia import candidato

CRITERIOS = CriteriosScoring(
    keywords={"ciberseguridad": 30, "nube": 25, "mesa de servicio": 20},
    exclusiones=["obra civil"],
    areas=[7],
    entidades=["ministerio"],
    monto_minimo=200_000_000,
    monto_maximo=50_000_000_000,
    banda_baja=30,
    banda_alta=80,
)


def test_normaliza_tildes_y_mayusculas():
    assert normalizar("  Computación   en la NUBE ") == "computacion en la nube"


def test_exclusion_descarta_aunque_tenga_keywords():
    puntaje = puntuar(
        candidato(nombre="Obra civil y ciberseguridad", monto=Decimal("900000000")),
        CRITERIOS,
    )

    assert puntaje.banda == DESCARTADA
    assert puntaje.score == 0
    assert puntaje.motivos == [f"{PREFIJO_REGLAS} Exclusión: 'obra civil'"]


def test_monto_bajo_el_minimo_descarta():
    puntaje = puntuar(
        candidato(nombre="Ciberseguridad", monto=Decimal("1000000")), CRITERIOS
    )

    assert puntaje.banda == DESCARTADA
    assert puntaje.motivos == [f"{PREFIJO_REGLAS} Monto por debajo del mínimo"]


def test_monto_sobre_el_maximo_descarta():
    puntaje = puntuar(
        candidato(nombre="Ciberseguridad", monto=Decimal("60000000000")), CRITERIOS
    )

    assert puntaje.banda == DESCARTADA
    assert puntaje.motivos == [f"{PREFIJO_REGLAS} Monto por encima del máximo"]


def test_banda_alta_suma_keywords_area_entidad_y_monto():
    puntaje = puntuar(
        candidato(
            nombre="Servicios de Ciberseguridad en la nube",
            descripcion=None,
            organismo="Ministerio de Hacienda",
            areas=[7],
            monto=Decimal("900000000"),
        ),
        CRITERIOS,
    )

    # keywords 55 + área 20 + entidad 10 + monto 10 = 95
    assert puntaje.score == 95
    assert puntaje.banda == ALTA
    assert f"{PREFIJO_REGLAS} Keyword 'ciberseguridad' (+30)" in puntaje.motivos


def test_banda_gris_va_a_la_ia():
    puntaje = puntuar(
        candidato(
            nombre="Mesa de servicio",
            descripcion=None,
            areas=[],
            monto=Decimal("900000000"),
        ),
        CRITERIOS,
    )

    # keyword 20 + monto 10 = 30 → gris
    assert puntaje.score == 30
    assert puntaje.banda == GRIS


def test_banda_baja_sin_coincidencias():
    puntaje = puntuar(
        candidato(nombre="Compra de sillas", descripcion=None, areas=[], monto=None),
        CRITERIOS,
    )

    assert puntaje.score == 0
    assert puntaje.banda == BAJA
    assert puntaje.motivos == [f"{PREFIJO_REGLAS} Sin coincidencias con los criterios"]


def test_keyword_no_coincide_dentro_de_otra_palabra():
    criterios = CriteriosScoring(keywords={"soc": 50})

    assert puntuar(candidato(nombre="Asociación", descripcion=None), criterios).score == 0
    assert puntuar(candidato(nombre="Servicio SOC", descripcion=None), criterios).score == 50


def test_los_puntos_por_keywords_tienen_tope():
    criterios = CriteriosScoring(keywords={"nube": 50, "ciberseguridad": 50})

    puntaje = puntuar(
        candidato(nombre="Nube y ciberseguridad", descripcion=None, areas=[], monto=None),
        criterios,
    )

    assert puntaje.score == 60
