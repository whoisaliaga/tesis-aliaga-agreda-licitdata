"""Prompt y validación del screening liviano de oportunidades."""
import pytest

from licitdata.modules.ia.application.errores import RespuestaIAInvalida
from licitdata.modules.ia.application.prompts import prompt_screening
from licitdata.modules.ia.application.validacion import validar_screening


def test_prompt_incluye_metadatos_y_criterios():
    sistema, usuario, esquema = prompt_screening(
        {"codigo": "L-1", "nombre": "Proceso"},
        {"areas": [2], "palabras_clave": ["software"]},
    )

    assert "empresa oferente" in sistema
    assert "L-1" in usuario
    assert "software" in usuario
    assert esquema["required"] == ["interes", "decision", "motivos", "senales"]


def test_valida_y_normaliza_la_decision():
    datos, advertencias = validar_screening(
        {
            "interes": 90,
            "decision": "NOTIFICAR",
            "motivos": ["encaja"],
            "senales": ["monto"],
        }
    )

    assert datos["decision"] == "notificar"
    assert datos["interes"] == 90
    assert advertencias == []


def test_descarta_cualquier_otra_decision():
    datos, _ = validar_screening(
        {"interes": 50, "decision": "quizás", "motivos": [], "senales": []}
    )

    assert datos["decision"] == "descartar"


def test_rechaza_interes_fuera_de_rango():
    with pytest.raises(RespuestaIAInvalida):
        validar_screening(
            {"interes": 150, "decision": "notificar", "motivos": [], "senales": []}
        )
