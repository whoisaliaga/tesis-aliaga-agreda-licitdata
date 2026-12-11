"""Modelo de identidad."""
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class Rol(StrEnum):
    SUPERADMIN = "superadmin"
    ADMIN = "admin"
    # Rol base del sistema: todo usuario autenticado es analista.
    ANALISTA = "analista"

    @property
    def rango(self) -> int:
        return {
            Rol.ANALISTA: 0,
            Rol.ADMIN: 1,
            Rol.SUPERADMIN: 2,
        }[self]

    @property
    def es_privilegiado(self) -> bool:
        return self in (Rol.ADMIN, Rol.SUPERADMIN)

    @property
    def puede_analizar(self) -> bool:
        """Verdadero si el rol puede pedir análisis y registrar su revisión.

        El rol base del sistema es `analista`: no queda un rol de solo lectura.
        """
        return True

    def puede_gestionar(self, objetivo: "Rol") -> bool:
        """Un admin gestiona analistas; solo superadmin gestiona privilegiados."""
        if self is Rol.SUPERADMIN:
            return True
        if self is Rol.ADMIN:
            return not objetivo.es_privilegiado
        return False

    @classmethod
    def desde(cls, valor: str) -> "Rol":
        try:
            return cls(valor.strip().lower())
        except ValueError as exc:
            raise ValueError(f"Rol inválido: {valor}") from exc


@dataclass(frozen=True, slots=True)
class Usuario:
    id: UUID
    email: str
    nombre: str
    rol: Rol
    activo: bool
    ultimo_login: datetime | None = None
    ultima_actividad: datetime | None = None
    cargo: str | None = None
    telefono: str | None = None
    bio: str | None = None
    avatar_key: str | None = None
    avatar_content_type: str | None = None
    created_at: datetime | None = None

    @property
    def tiene_avatar(self) -> bool:
        return bool(self.avatar_key)


@dataclass(frozen=True, slots=True)
class RefreshToken:
    id: UUID
    usuario_id: UUID
    expires_at: datetime
    revoked_at: datetime | None
    replaced_by: UUID | None
    sesion_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class SesionActiva:
    id: UUID
    user_agent: str | None
    ip: str | None
    created_at: datetime
    expires_at: datetime
    actual: bool = False
    ultima_actividad: datetime | None = None

    @property
    def duracion_segundos(self) -> int:
        """Tiempo que el usuario lleva en esta sesión, medido hasta su última actividad.

        No es un tiempo continuo: es la diferencia entre el inicio de la sesión
        y la última petición registrada. Un usuario que cierra el navegador sin
        cerrar sesión conserva la última actividad conocida.
        """
        fin = self.ultima_actividad or self.created_at
        return max(0, int((fin - self.created_at).total_seconds()))


@dataclass(frozen=True, slots=True)
class ResetToken:
    id: UUID
    usuario_id: UUID
    expires_at: datetime
    used_at: datetime | None


@dataclass(frozen=True, slots=True)
class EventoAuth:
    id: int
    email: str | None
    accion: str
    exito: bool
    ip: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class DesafioMFA:
    """La contraseña fue correcta; falta el segundo factor."""

    challenge: str
