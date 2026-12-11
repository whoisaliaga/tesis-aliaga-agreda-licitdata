"""Cliente de Telegram: disponibilidad y no filtración del token."""
import httpx
import pytest

from licitdata.modules.vigilancia.infrastructure import telegram as modulo


class _Respuesta:
    status_code = 200

    def json(self):
        return {"ok": True}


def test_disponible_solo_con_token_y_chat():
    assert not modulo.TelegramClient("", "chat").disponible()
    assert not modulo.TelegramClient("token", "").disponible()
    assert modulo.TelegramClient("token", "chat").disponible()


def test_envia_el_mensaje(monkeypatch):
    capturado = {}

    def fake_post(url, **kwargs):
        capturado["url"] = url
        capturado["json"] = kwargs["json"]
        return _Respuesta()

    monkeypatch.setattr(modulo.httpx, "post", fake_post)
    modulo.TelegramClient("123:ABC", "42").enviar("<b>hola</b>")

    assert capturado["url"].endswith("/bot123:ABC/sendMessage")
    assert capturado["json"]["chat_id"] == "42"
    assert capturado["json"]["text"] == "<b>hola</b>"


def test_un_error_de_red_no_filtra_el_token(monkeypatch):
    token = "123:SUPER-SECRETO"

    def fake_post(url, **kwargs):
        raise httpx.ConnectError(f"falló la conexión a {url}")

    monkeypatch.setattr(modulo.httpx, "post", fake_post)

    with pytest.raises(RuntimeError) as excinfo:
        modulo.TelegramClient(token, "42").enviar("hola")

    assert token not in str(excinfo.value)


def test_un_http_400_no_filtra_el_token(monkeypatch):
    token = "123:SUPER-SECRETO"

    class _Error:
        status_code = 400

    monkeypatch.setattr(modulo.httpx, "post", lambda url, **kw: _Error())

    with pytest.raises(RuntimeError) as excinfo:
        modulo.TelegramClient(token, "42").enviar("hola")

    assert token not in str(excinfo.value)


def test_los_botones_viajan_como_teclado_en_linea(monkeypatch):
    from licitdata.modules.vigilancia.domain.mensaje import Boton

    enviados: list[dict] = []

    class _Respuesta:
        status_code = 200

        @staticmethod
        def json():
            return {"ok": True}

    def post(url, json, timeout):
        enviados.append(json)
        return _Respuesta()

    monkeypatch.setattr("licitdata.modules.vigilancia.infrastructure.telegram.httpx.post", post)

    modulo.TelegramClient("token", "-100").enviar("hola", (Boton("Ver", "https://x.co/1"),))

    assert enviados[0]["reply_markup"] == {
        "inline_keyboard": [[{"text": "Ver", "url": "https://x.co/1"}]]
    }
    assert enviados[0]["parse_mode"] == "HTML"
