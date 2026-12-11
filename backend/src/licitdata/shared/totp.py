"""TOTP (RFC 6238) sin dependencias externas.

Se usa para el segundo factor de los roles privilegiados. El secreto se guarda
cifrado con el mismo mecanismo que la API key de IA; este módulo sólo genera y
verifica códigos.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

PASO_SEGUNDOS = 30
DIGITOS = 6
_VENTANA = 1


def generar_secreto() -> str:
    """Secreto aleatorio de 160 bits en base32 (sin padding)."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _decodificar(secreto: str) -> bytes:
    limpio = secreto.strip().replace(" ", "").upper()
    padding = "=" * (-len(limpio) % 8)
    return base64.b32decode(limpio + padding)


def codigo(secreto: str, *, momento: float | None = None) -> str:
    """Código TOTP para el instante dado (por defecto, ahora)."""
    contador = int((momento if momento is not None else time.time()) // PASO_SEGUNDOS)
    digest = hmac.new(
        _decodificar(secreto),
        struct.pack(">Q", contador),
        hashlib.sha1,
    ).digest()
    desplazamiento = digest[-1] & 0x0F
    valor = struct.unpack(">I", digest[desplazamiento : desplazamiento + 4])[0]
    return str((valor & 0x7FFFFFFF) % (10**DIGITOS)).zfill(DIGITOS)


def verificar(secreto: str, valor: str, *, momento: float | None = None) -> bool:
    """Acepta el código actual y el anterior/siguiente (tolerancia de reloj)."""
    if not valor or len(valor.strip()) != DIGITOS or not valor.strip().isdigit():
        return False
    ahora = momento if momento is not None else time.time()
    for delta in range(-_VENTANA, _VENTANA + 1):
        esperado = codigo(secreto, momento=ahora + delta * PASO_SEGUNDOS)
        if hmac.compare_digest(esperado, valor.strip()):
            return True
    return False


def provisioning_uri(secreto: str, *, email: str, emisor: str = "LicitData") -> str:
    """URI `otpauth://` para escanear con una app autenticadora."""
    etiqueta = quote(f"{emisor}:{email}")
    return (
        f"otpauth://totp/{etiqueta}"
        f"?secret={secreto}&issuer={quote(emisor)}&algorithm=SHA1"
        f"&digits={DIGITOS}&period={PASO_SEGUNDOS}"
    )
