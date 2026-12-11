"""Métricas de la vigilancia: quién decidió, pospuestas y alertas."""
from licitdata.modules.vigilancia.domain.models import ResultadoEnvios, ResultadoVigilancia
from licitdata.shared.metrics import (
    VIGILANCIA_ALERTAS,
    VIGILANCIA_DECISIONES,
    VIGILANCIA_POSPUESTAS,
)
from licitdata.workers.sync_diario import (
    registrar_metricas_envios,
    registrar_metricas_vigilancia,
)


def _valor(metrica, **labels) -> float:
    return (metrica.labels(**labels) if labels else metrica)._value.get()


def test_separa_decisiones_por_reglas_e_ia():
    reglas = _valor(VIGILANCIA_DECISIONES, origen="reglas")
    ia = _valor(VIGILANCIA_DECISIONES, origen="ia")
    pospuestas = _valor(VIGILANCIA_POSPUESTAS)

    registrar_metricas_vigilancia(
        ResultadoVigilancia(evaluados=40, resueltos_reglas=37, pospuestos_ia=10)
    )

    assert _valor(VIGILANCIA_DECISIONES, origen="reglas") - reglas == 37
    assert _valor(VIGILANCIA_DECISIONES, origen="ia") - ia == 3
    assert _valor(VIGILANCIA_POSPUESTAS) - pospuestas == 10


def test_cuenta_alertas_por_resultado():
    enviadas = _valor(VIGILANCIA_ALERTAS, resultado="enviada")
    fallidas = _valor(VIGILANCIA_ALERTAS, resultado="fallida")

    registrar_metricas_envios(ResultadoEnvios(enviados=2, fallidos=1))

    assert _valor(VIGILANCIA_ALERTAS, resultado="enviada") - enviadas == 2
    assert _valor(VIGILANCIA_ALERTAS, resultado="fallida") - fallidas == 1
