"""Hashing de contraseñas con Argon2id."""
from argon2 import PasswordHasher as Argon2PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Señuelo para igualar el tiempo de respuesta; no es una credencial real.
_DUMMY_PASSWORD = "señuelo-para-igualar-tiempos-de-respuesta"  # noqa: S105


class Argon2Hasher:
    def __init__(self) -> None:
        self._argon2 = Argon2PasswordHasher()
        self._dummy_hash = self._argon2.hash(_DUMMY_PASSWORD)

    def hash(self, password: str) -> str:
        return self._argon2.hash(password)

    def verificar(self, password_hash: str, password: str) -> bool:
        try:
            return self._argon2.verify(password_hash, password)
        except (VerificationError, InvalidHashError):
            return False

    def verificar_dummy(self, password: str) -> None:
        try:
            self._argon2.verify(self._dummy_hash, password)
        except (VerificationError, InvalidHashError):
            pass
