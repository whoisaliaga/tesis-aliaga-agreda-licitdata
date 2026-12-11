"""Administración de usuarios y auditoría (Admin / SuperAdmin)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from ..application.service import IdentidadService
from ..domain.models import Usuario
from .dependencies import get_current_user, get_service
from .schemas import (
    CrearUsuarioIn,
    EstadoIn,
    EventoOut,
    EventosPaginaOut,
    ResetLinkOut,
    ResetPasswordAdminIn,
    RolIn,
    UsuarioOut,
    UsuariosPaginaOut,
)

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/usuarios", response_model=UsuariosPaginaOut)
def listar_usuarios(
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=20, ge=1, le=100),
    actor: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> UsuariosPaginaOut:
    usuarios, total = service.listar_usuarios(
        actor=actor, search=search, page=page, page_size=pageSize
    )
    return UsuariosPaginaOut(
        items=[UsuarioOut.model_validate(usuario) for usuario in usuarios],
        page=page,
        page_size=pageSize,
        total_records=total,
    )


@router.post("/usuarios", response_model=UsuarioOut, status_code=status.HTTP_201_CREATED)
def crear_usuario(
    body: CrearUsuarioIn,
    actor: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> UsuarioOut:
    usuario = service.crear_usuario(
        actor=actor,
        email=body.email,
        nombre=body.nombre,
        password=body.password,
        rol=body.rol,
    )
    return UsuarioOut.model_validate(usuario)


@router.patch("/usuarios/{usuario_id}/estado", response_model=UsuarioOut)
def cambiar_estado(
    usuario_id: UUID,
    body: EstadoIn,
    actor: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> UsuarioOut:
    usuario = service.cambiar_estado(
        actor=actor, usuario_id=usuario_id, activo=body.activo
    )
    return UsuarioOut.model_validate(usuario)


@router.patch("/usuarios/{usuario_id}/rol", response_model=UsuarioOut)
def cambiar_rol(
    usuario_id: UUID,
    body: RolIn,
    actor: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> UsuarioOut:
    usuario = service.cambiar_rol(actor=actor, usuario_id=usuario_id, rol=body.rol)
    return UsuarioOut.model_validate(usuario)


@router.post("/usuarios/{usuario_id}/password", response_model=UsuarioOut)
def restablecer_password(
    usuario_id: UUID,
    body: ResetPasswordAdminIn,
    actor: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> UsuarioOut:
    usuario = service.restablecer_password_admin(
        actor=actor, usuario_id=usuario_id, nueva_password=body.nueva_password
    )
    return UsuarioOut.model_validate(usuario)


@router.post("/usuarios/{usuario_id}/reset-link", response_model=ResetLinkOut)
def crear_reset_link(
    usuario_id: UUID,
    actor: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> ResetLinkOut:
    url, expira = service.crear_reset_admin(actor=actor, usuario_id=usuario_id)
    return ResetLinkOut(
        url=url,
        expires_at=expira,
        expira_minutos=service.reset_token_minutes,
    )


@router.get("/logs", response_model=EventosPaginaOut)
def listar_logs(
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=50, ge=1, le=100),
    actor: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> EventosPaginaOut:
    eventos, total = service.listar_eventos(actor=actor, page=page, page_size=pageSize)
    return EventosPaginaOut(
        items=[EventoOut.model_validate(evento) for evento in eventos],
        page=page,
        page_size=pageSize,
        total_records=total,
    )
