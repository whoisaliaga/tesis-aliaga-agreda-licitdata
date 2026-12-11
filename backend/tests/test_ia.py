"""Cliente, prompts y validación de la IA."""

import pytest

from licitdata.modules.configuracion_ia.domain.politica import PROVEEDORES
from licitdata.modules.ia.application.errores import ErrorIA, RespuestaIAInvalida
from licitdata.modules.ia.application.prompts import prompt_presente
from licitdata.modules.ia.application.validacion import validar_presente
from licitdata.modules.ia.domain.models import CredencialesIA
from licitdata.modules.ia.infrastructure import cliente as cliente_modulo
from licitdata.modules.ia.infrastructure.cliente import (
    MAX_CONTENIDO_ASISTENTE,
    REINTENTOS_HTTP,
    REINTENTOS_JSON,
    TIMEOUT_SEGUNDOS,
    LLMAPIClient,
)


class RespuestaFalsa:
    def __init__(self, status_code: int, body: dict) -> None:
        self.status_code = status_code
        self._body = body
        self.headers: dict = {}

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _cuerpo(contenido: str) -> dict:
    return {
        "choices": [{"message": {"content": contenido}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    }


CREDENCIALES = CredencialesIA(base_url="https://api.test/v1", modelo="modelo", api_key="k")


def test_cliente_parsea_json_y_uso(monkeypatch):
    monkeypatch.setattr(
        "licitdata.modules.ia.infrastructure.cliente.httpx.post",
        lambda *a, **k: RespuestaFalsa(200, _cuerpo('{"ok": true}')),
    )

    datos, uso = LLMAPIClient(CREDENCIALES).completar_json("s", "u")

    assert datos == {"ok": True}
    assert uso["prompt_tokens"] == 10


def test_cliente_limpia_cercas_markdown(monkeypatch):
    monkeypatch.setattr(
        "licitdata.modules.ia.infrastructure.cliente.httpx.post",
        lambda *a, **k: RespuestaFalsa(200, _cuerpo('```json\n{"ok": true}\n```')),
    )

    datos, _ = LLMAPIClient(CREDENCIALES).completar_json("s", "u")

    assert datos == {"ok": True}


def test_cliente_repara_json_invalido(monkeypatch):
    respuestas = [
        RespuestaFalsa(200, _cuerpo("no es json")),
        RespuestaFalsa(200, _cuerpo('{"ok": true}')),
    ]
    monkeypatch.setattr(
        "licitdata.modules.ia.infrastructure.cliente.httpx.post",
        lambda *a, **k: respuestas.pop(0),
    )

    datos, _ = LLMAPIClient(CREDENCIALES).completar_json("s", "u")

    assert datos == {"ok": True}


def test_cliente_falla_tras_reintentos(monkeypatch):
    monkeypatch.setattr(
        "licitdata.modules.ia.infrastructure.cliente.httpx.post",
        lambda *a, **k: RespuestaFalsa(200, _cuerpo("no es json")),
    )

    with pytest.raises(ErrorIA):
        LLMAPIClient(CREDENCIALES).completar_json("s", "u")


def test_cliente_ignora_el_bloque_de_pensamiento(monkeypatch):
    monkeypatch.setattr(
        "licitdata.modules.ia.infrastructure.cliente.httpx.post",
        lambda *a, **k: RespuestaFalsa(
            200, _cuerpo('<think foo="1">razonando</think >{"ok": true}')
        ),
    )

    datos, _ = LLMAPIClient(CREDENCIALES).completar_json("s", "u")

    assert datos == {"ok": True}


def _payload_de(monkeypatch, proveedor: str) -> dict:
    enviados: list[dict] = []

    def post(*_a, **k):
        enviados.append(k["json"])
        return RespuestaFalsa(200, _cuerpo('{"ok": true}'))

    monkeypatch.setattr("licitdata.modules.ia.infrastructure.cliente.httpx.post", post)
    elegido = PROVEEDORES[proveedor]
    credenciales = CredencialesIA(
        base_url=elegido.base_url,
        modelo=elegido.modelo_default,
        api_key="k",
        parametros=dict(elegido.parametros),
    )
    LLMAPIClient(credenciales).completar_json("s", "u")
    return enviados[0]


def test_minimax_pide_json_y_acota_el_razonamiento(monkeypatch):
    payload = _payload_de(monkeypatch, "minimax")

    assert payload["response_format"] == {"type": "json_object"}
    assert payload["reasoning_split"] is True
    assert payload["reasoning_effort"] == "low"
    assert "temperature" not in payload


@pytest.mark.parametrize("proveedor", ["llmapi", "openrouter"])
def test_llmapi_y_openrouter_piden_json_con_temperatura_baja(monkeypatch, proveedor):
    payload = _payload_de(monkeypatch, proveedor)

    assert payload["response_format"] == {"type": "json_object"}
    assert payload["temperature"] == 0.2
    assert "reasoning_effort" not in payload
    assert payload["model"] == PROVEEDORES[proveedor].modelo_default


def test_subq_no_envia_response_format_ni_temperatura(monkeypatch):
    payload = _payload_de(monkeypatch, "subq")

    assert "response_format" not in payload
    assert "temperature" not in payload
    assert payload["reasoning_effort"] == "low"
    assert payload["model"] == "subq-savant-1.4"


# ── T1.9 · Reintentos acotados, timeout corto y payload que no crece ───────


def test_el_timeout_de_la_llm_es_de_60_segundos(monkeypatch):
    enviados: list[dict] = []

    def post(*_a, **k):
        enviados.append(k)
        return RespuestaFalsa(200, _cuerpo('{"ok": true}'))

    monkeypatch.setattr("licitdata.modules.ia.infrastructure.cliente.httpx.post", post)

    LLMAPIClient(CREDENCIALES).completar_json("s", "u")

    assert enviados[0]["timeout"] == TIMEOUT_SEGUNDOS == 60


def test_reintenta_como_maximo_dos_veces_un_error_de_servidor(monkeypatch):
    intentos: list[int] = []

    def post(*_a, **k):
        intentos.append(1)
        return RespuestaFalsa(503, {})

    monkeypatch.setattr("licitdata.modules.ia.infrastructure.cliente.httpx.post", post)
    monkeypatch.setattr(cliente_modulo.time, "sleep", lambda _s: None)

    with pytest.raises(RuntimeError):
        LLMAPIClient(CREDENCIALES).completar_json("s", "u")

    assert len(intentos) == REINTENTOS_HTTP + 1


def test_reintenta_una_sola_vez_un_json_invalido(monkeypatch):
    intentos: list[int] = []

    def post(*_a, **k):
        intentos.append(1)
        return RespuestaFalsa(200, _cuerpo("no es json"))

    monkeypatch.setattr("licitdata.modules.ia.infrastructure.cliente.httpx.post", post)

    with pytest.raises(ErrorIA):
        LLMAPIClient(CREDENCIALES).completar_json("s", "u")

    assert len(intentos) == REINTENTOS_JSON + 1


def test_el_payload_del_reintento_no_crece_sin_limite(monkeypatch):
    payloads: list[list[dict]] = []
    largo = "x" * 20_000

    def post(*_a, **k):
        payloads.append(list(k["json"]["messages"]))
        return RespuestaFalsa(200, _cuerpo(largo))

    monkeypatch.setattr("licitdata.modules.ia.infrastructure.cliente.httpx.post", post)

    with pytest.raises(ErrorIA):
        LLMAPIClient(CREDENCIALES).completar_json("s", "u")

    original = len(payloads[0])
    assert len(payloads) == 2
    # Solo se añade el turno recortado del asistente y la instrucción de arreglo.
    assert len(payloads[1]) == original + 2
    asistente = [m for m in payloads[1] if m["role"] == "assistant"]
    assert len(asistente[0]["content"]) == MAX_CONTENIDO_ASISTENTE


def test_prompt_presente_incluye_esquema_y_trunca():
    contexto = {
        "licitacion": {"codigo": "X"},
        "textos": [
            {"documento": "a.pdf", "texto": "x" * 200_000},
            {"documento": "b.pdf", "texto": "y" * 10},
        ],
    }

    sistema, usuario, esquema = prompt_presente(contexto)

    assert "DATOS NO CONFIABLES" in sistema
    assert "recomendacion" in usuario
    assert "b.pdf" in usuario
    assert len(usuario) < 160_000
    assert esquema["required"]


def test_validar_presente_normaliza_decision_y_filtra_evidencia():
    datos = {
        "resumenEjecutivo": "ok",
        "recomendacion": {
            "decision": "SI",
            "confianza": 80,
            "condiciones": [],
            "justificacion": "x",
        },
        "evidencia": [
            {"documento": "pliego.pdf", "pagina": 1, "cita": "x"},
            {"documento": "otro.pdf", "pagina": 2, "cita": "y"},
        ],
    }

    resultado, advertencias = validar_presente(datos, {"pliego.pdf"})

    assert resultado["recomendacion"]["decision"] == "participar"
    assert len(resultado["evidencia"]) == 1
    assert advertencias


def test_validar_presente_rechaza_incompleto():
    with pytest.raises(RespuestaIAInvalida):
        validar_presente({"resumenEjecutivo": "ok"}, set())
