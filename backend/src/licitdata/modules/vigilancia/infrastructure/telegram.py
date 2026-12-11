"""Cliente mínimo del Bot API de Telegram.

Usa `httpx` (ya es dependencia) y nunca expone el token en un error: la URL
del Bot API lo contiene, así que las excepciones se reemplazan por mensajes
sin credenciales antes de llegar al log o a la base.
"""
from __future__ import annotations

import httpx

_TIMEOUT = 15.0


class TelegramClient:
    def __init__(self, token: str, chat_id: str, *, timeout: float = _TIMEOUT) -> None:
        self._token = token.strip()
        self._chat_id = chat_id.strip()
        self._timeout = timeout

    def _cuerpo(self, mensaje: str, botones: tuple) -> dict:
        cuerpo: dict = {
            "chat_id": self._chat_id,
            "text": mensaje,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if botones:
            # Una fila por botón: en el teléfono quedan anchos y fáciles de tocar.
            cuerpo["reply_markup"] = {
                "inline_keyboard": [[{"text": b.texto, "url": b.url}] for b in botones]
            }
        return cuerpo

    def disponible(self) -> bool:
        return bool(self._token and self._chat_id)

    def enviar(self, mensaje: str, botones: tuple = ()) -> None:
        if not self.disponible():
            raise RuntimeError("Telegram no está configurado")

        url = f"https://api.telegram.org/bot{self._token}/sendMessage"
        try:
            respuesta = httpx.post(
                url,
                json=self._cuerpo(mensaje, botones),
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            # No encadenar: el mensaje original incluye la URL con el token.
            raise RuntimeError(f"Telegram no respondió ({type(exc).__name__})") from None

        if respuesta.status_code >= 400:
            raise RuntimeError(f"Telegram respondió HTTP {respuesta.status_code}")

        try:
            cuerpo = respuesta.json()
        except ValueError:
            raise RuntimeError("Telegram devolvió una respuesta no JSON") from None
        if not cuerpo.get("ok"):
            descripcion = str(cuerpo.get("description") or "")[:300]
            raise RuntimeError(f"Telegram rechazó el mensaje: {descripcion}")
