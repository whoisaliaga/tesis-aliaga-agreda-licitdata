import json
import logging

from licitdata.shared.logging import JsonFormatter


def _registro(**extra) -> logging.LogRecord:
    r = logging.LogRecord("licitdata.test", logging.WARNING, __file__, 1, "hola %s", ("mundo",), None)
    for k, v in extra.items():
        setattr(r, k, v)
    return r


def test_emite_una_linea_json_con_los_campos_base():
    salida = json.loads(JsonFormatter().format(_registro()))

    assert salida["level"] == "WARNING"
    assert salida["logger"] == "licitdata.test"
    assert salida["msg"] == "hola mundo"
    assert salida["ts"].endswith("+00:00")


def test_incluye_los_extra_y_no_los_atributos_internos():
    salida = json.loads(JsonFormatter().format(_registro(estado=503)))

    assert salida["estado"] == 503
    assert "levelno" not in salida and "pathname" not in salida


def test_incluye_la_traza_de_una_excepcion():
    try:
        raise ValueError("boom")
    except ValueError:
        import sys
        r = _registro()
        r.exc_info = sys.exc_info()

    assert "ValueError: boom" in json.loads(JsonFormatter().format(r))["exc"]


def test_redacta_credenciales_en_el_mensaje():
    r = logging.LogRecord(
        "licitdata.test", logging.WARNING, __file__, 1,
        "reset token=abc123&otro=1", (), None,
    )

    salida = json.loads(JsonFormatter().format(r))

    assert "abc123" not in salida["msg"]
    assert "token=***" in salida["msg"]


def test_redacta_claves_sensibles_en_los_extra():
    salida = json.loads(JsonFormatter().format(_registro(api_key="sk-real", password="x")))

    assert salida["api_key"] == "***"
    assert salida["password"] == "***"


def test_redacta_bearer_en_la_traza():
    try:
        raise RuntimeError("falló con Bearer abc.def.ghi")
    except RuntimeError:
        import sys
        r = _registro()
        r.exc_info = sys.exc_info()

    exc = json.loads(JsonFormatter().format(r))["exc"]

    assert "abc.def.ghi" not in exc
    assert "Bearer ***" in exc
