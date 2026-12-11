"""Schemas HTTP de identidad."""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class UsuarioOut(ApiModel):
    id: UUID
    email: str
    nombre: str
    rol: str
    activo: bool
    ultimo_login: datetime | None = None
    ultima_actividad: datetime | None = None
    cargo: str | None = None
    telefono: str | None = None
    bio: str | None = None
    created_at: datetime | None = None
    tiene_avatar: bool = False


class LoginIn(ApiModel):
    email: str
    password: str


class SesionOut(ApiModel):
    access_token: str
    usuario: UsuarioOut


class MfaRequiredOut(ApiModel):
    mfa_required: bool = True
    challenge: str


class MfaLoginIn(ApiModel):
    challenge: str
    codigo: str


class MfaSetupOut(ApiModel):
    secret: str
    otpauth_uri: str


class MfaCodigoIn(ApiModel):
    codigo: str


class MfaPasswordIn(ApiModel):
    password: str


class MfaEstadoOut(ApiModel):
    mfa_habilitado: bool


class ResetIn(ApiModel):
    token: str
    nueva_password: str


class PerfilIn(ApiModel):
    nombre: str
    cargo: str | None = ""
    telefono: str | None = ""
    bio: str | None = ""


class CambioPasswordIn(ApiModel):
    password_actual: str
    password_nueva: str


class CrearUsuarioIn(ApiModel):
    email: str
    nombre: str
    password: str
    rol: str


class EstadoIn(ApiModel):
    activo: bool


class RolIn(ApiModel):
    rol: str


class UsuariosPaginaOut(ApiModel):
    items: list[UsuarioOut]
    page: int
    page_size: int
    total_records: int


class EventoOut(ApiModel):
    id: int
    email: str | None = None
    accion: str
    exito: bool
    ip: str | None = None
    created_at: datetime


class EventosPaginaOut(ApiModel):
    items: list[EventoOut]
    page: int
    page_size: int
    total_records: int


class MensajeOut(ApiModel):
    mensaje: str = Field(default="ok")


class SesionActivaOut(ApiModel):
    id: UUID
    user_agent: str | None = None
    ip: str | None = None
    created_at: datetime
    expires_at: datetime
    actual: bool
    # Última actividad conocida de la sesión y cuánto lleva abierta.
    ultima_actividad: datetime | None = None
    duracion_segundos: int = 0


class SesionesRevocadasOut(ApiModel):
    cerradas: int


class PoliticaPasswordOut(ApiModel):
    min_length: int
    requiere_mixta: bool


class ResetOkOut(ApiModel):
    reset: bool = True


class ResetPasswordAdminIn(ApiModel):
    nueva_password: str


class ResetLinkOut(ApiModel):
    url: str
    expires_at: datetime
    expira_minutos: int
