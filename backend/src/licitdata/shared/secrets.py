"""Cifrado simétrico para secretos en reposo.

La clave de cifrado se deriva con HKDF del secreto base, con un separador de
dominio propio: aunque `SECRETS_KEY` y `JWT_SECRET` fueran el mismo texto, las
claves derivadas nunca coinciden. Así, la clave de JWT no sirve para descifrar la
API key y rotar una no invalida la otra.
"""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .config import get_settings

# Separador de dominio: distingue la clave de secretos de cualquier otra
# derivación hecha a partir del mismo secreto base.
# Constante criptográfica congelada: no renombrar, rompería el descifrado de secretos guardados.
_INFO = b"secop:secretos:v1"
_LONGITUD_CLAVE = 32


def _material(base: str) -> bytes:
    """Deriva el material criptográfico de un secreto base."""
    return HKDF(
        algorithm=hashes.SHA256(),
        length=_LONGITUD_CLAVE,
        salt=None,
        info=_INFO,
    ).derive(base.encode("utf-8"))


def _bases() -> list[str]:
    """Secretos base disponibles, en orden de preferencia."""
    settings = get_settings()
    bases: list[str] = []
    if settings.secrets_key:
        bases.append(settings.secrets_key)
    if settings.jwt_secret:
        bases.append(settings.jwt_secret)
    return bases


def _fernet_actual() -> Fernet:
    bases = _bases()
    if not bases:
        raise RuntimeError(
            "SECRETS_KEY o JWT_SECRET son obligatorios para cifrar secretos"
        )
    return Fernet(base64.urlsafe_b64encode(_material(bases[0])))


def _fernets_legados() -> list[Fernet]:
    """Claves usadas antes de la derivación HKDF.

    Solo sirven para leer valores cifrados con versiones previas del sistema; no
    se usan para cifrar nada nuevo.
    """
    legados = []
    for base in _bases():
        material = hashlib.sha256(base.encode("utf-8")).digest()
        legados.append(Fernet(base64.urlsafe_b64encode(material)))
    return legados


def cifrar(texto: str) -> str:
    return _fernet_actual().encrypt(texto.encode("utf-8")).decode("utf-8")


def descifrar(token: str) -> str | None:
    """Descifra un token; devuelve None si ninguna clave lo puede leer."""
    for ferne in [_fernet_actual(), *_fernets_legados()]:
        try:
            return ferne.decrypt(token.encode("utf-8")).decode("utf-8")
        except (InvalidToken, ValueError):
            continue
    return None
