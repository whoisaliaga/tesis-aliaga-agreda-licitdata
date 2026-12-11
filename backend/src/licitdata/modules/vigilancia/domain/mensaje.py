"""Formato del mensaje de Telegram para una oportunidad detectada.

El mensaje se lee en un teléfono, de un vistazo: primero cuánto interesa,
después qué es, quién compra, cuánto y cuándo cierra, y al final por qué.
Los enlaces van como botones, no como texto.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from html import escape
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from .models import EnvioPendiente
from .scoring import PREFIJO_REGLAS

MAX_TITULO = 180
MAX_MOTIVO = 170
MAX_MOTIVOS = 3
_SEGMENTOS = 10


@dataclass(frozen=True, slots=True)
class Boton:
    texto: str
    url: str


@dataclass(frozen=True, slots=True)
class MensajeTelegram:
    texto: str
    botones: tuple[Boton, ...] = field(default=())


def _recortar(texto: str, maximo: int) -> str:
    texto = " ".join(texto.split())
    return texto if len(texto) <= maximo else texto[: maximo - 1].rstrip() + "…"


def _nivel(interes: int) -> tuple[str, str]:
    if interes >= 80:
        return "🟢", "Interés alto"
    if interes >= 60:
        return "🟡", "Interés medio"
    return "🔵", "Interés bajo"


def _barra(interes: int) -> str:
    llenos = round(max(0, min(interes, 100)) / 100 * _SEGMENTOS)
    return "▰" * llenos + "▱" * (_SEGMENTOS - llenos)


def _monto(envio: EnvioPendiente) -> str | None:
    if envio.monto_estimado is None:
        return None
    try:
        texto = f"{envio.monto_estimado:,.0f}".replace(",", ".")
    except (TypeError, ValueError):
        texto = str(envio.monto_estimado)
    return f"${texto} {envio.moneda_iso or ''}".strip()


def _cierre(envio: EnvioPendiente, zona: str, ahora: datetime | None) -> str | None:
    if envio.fecha_cierre is None:
        return None
    try:
        tz = ZoneInfo(zona)
        local = envio.fecha_cierre.astimezone(tz)
    except (ValueError, OverflowError):
        tz, local = None, envio.fecha_cierre
    texto = local.strftime("%d/%m/%Y %H:%M")
    if ahora is None:
        return texto
    hoy = ahora.astimezone(tz).date() if tz else ahora.date()
    dias = (local.date() - hoy).days
    if dias < 0:
        return f"{texto} · ya cerró"
    if dias == 0:
        return f"{texto} · <b>cierra hoy</b>"
    if dias == 1:
        return f"{texto} · <b>cierra mañana</b>"
    return f"{texto} · en {dias} días"


def _es_publica(url: str) -> bool:
    """Telegram rechaza botones hacia localhost o hosts sin dominio."""
    try:
        partes = urlparse(url)
    except ValueError:
        return False
    host = (partes.hostname or "").lower()
    return (
        partes.scheme in {"http", "https"}
        and "." in host
        and host not in {"localhost", "127.0.0.1"}
        and not host.startswith("127.")
    )


def formatear_mensaje(
    envio: EnvioPendiente,
    *,
    zona: str,
    app_url: str,
    ahora: datetime | None = None,
) -> MensajeTelegram:
    lineas: list[str] = []

    if envio.interes is not None:
        emoji, nivel = _nivel(envio.interes)
        lineas.append(f"{emoji} <b>Nueva oportunidad · {nivel}</b>")
        lineas.append(f"<code>{_barra(envio.interes)}</code>  <b>{envio.interes}</b>/100")
    else:
        lineas.append("🔎 <b>Nueva oportunidad</b>")

    lineas += ["", f"<b>{escape(_recortar(envio.nombre, MAX_TITULO), quote=False)}</b>", ""]

    if envio.organismo:
        lineas.append(f"🏛 {escape(envio.organismo.title(), quote=False)}")
    monto = _monto(envio)
    if monto:
        lineas.append(f"💰 {monto}")
    cierre = _cierre(envio, zona, ahora)
    if cierre:
        lineas.append(f"⏳ {cierre}")

    motivos = [str(m) for m in (envio.motivos or []) if str(m).strip()]
    if motivos:
        por_reglas = all(m.startswith(PREFIJO_REGLAS) for m in motivos)
        lineas += ["", "<b>Por qué interesa</b>"]
        for motivo in motivos[:MAX_MOTIVOS]:
            limpio = motivo.removeprefix(PREFIJO_REGLAS).strip()
            lineas.append(f"• {escape(_recortar(limpio, MAX_MOTIVO), quote=False)}")
        origen = "reglas de vigilancia" if por_reglas else "IA"
        lineas += ["", f"<i>Evaluado por {origen} · código {escape(envio.codigo, quote=False)}</i>"]

    botones: list[Boton] = []
    licitdata = f"{app_url.rstrip('/')}/licitaciones/{envio.codigo}"
    if _es_publica(licitdata):
        botones.append(Boton("📊 Abrir en LicitData", licitdata))
    if envio.url_proceso and _es_publica(envio.url_proceso):
        botones.append(Boton("🔗 Ver en SECOP", envio.url_proceso))

    return MensajeTelegram("\n".join(lineas), tuple(botones))
