"""Reglas de identidad que no dependen de infraestructura."""
import re

from .errors import ReglaNegocio

_EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

PASSWORD_MIN = 12
PASSWORD_MAX = 128
NOMBRE_MAX = 200
EMAIL_MAX = 255


def normalizar_email(email: str) -> str:
    normalizado = (email or "").strip().lower()
    if len(normalizado) > EMAIL_MAX:
        raise ReglaNegocio("El email es demasiado largo")
    if not _EMAIL.match(normalizado):
        raise ReglaNegocio("El email no tiene un formato válido")
    return normalizado


def validar_nombre(nombre: str) -> str:
    limpio = (nombre or "").strip()
    if not limpio:
        raise ReglaNegocio("El nombre es requerido")
    if len(limpio) > NOMBRE_MAX:
        raise ReglaNegocio(f"El nombre no puede superar {NOMBRE_MAX} caracteres")
    return limpio


def validar_password(
    password: str, *, minimo: int = PASSWORD_MIN, requiere_mixta: bool = False
) -> None:
    if len(password) < minimo:
        raise ReglaNegocio(f"La contraseña debe tener al menos {minimo} caracteres")
    if len(password) > PASSWORD_MAX:
        raise ReglaNegocio(f"La contraseña no puede superar {PASSWORD_MAX} caracteres")
    if requiere_mixta and not (
        any(c.isalpha() for c in password) and any(c.isdigit() for c in password)
    ):
        raise ReglaNegocio("La contraseña debe combinar letras y números")
