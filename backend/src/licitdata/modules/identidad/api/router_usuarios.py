"""Endpoints del usuario autenticado."""
from fastapi import APIRouter, Depends, File, Response, UploadFile
from fastapi.responses import StreamingResponse

from licitdata.shared.errors import NotFoundError

from ..application.service import AVATAR_MAX_BYTES, IdentidadService
from ..domain.models import Usuario
from .dependencies import get_current_user, get_service
from .schemas import CambioPasswordIn, PerfilIn, UsuarioOut

router = APIRouter(prefix="/api/v1/usuarios", tags=["usuarios"])


@router.get("/me", response_model=UsuarioOut)
def me(usuario: Usuario = Depends(get_current_user)) -> UsuarioOut:
    return UsuarioOut.model_validate(usuario)


@router.patch("/me", response_model=UsuarioOut)
def actualizar_perfil(
    body: PerfilIn,
    usuario: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> UsuarioOut:
    actualizado = service.actualizar_perfil(
        usuario_id=usuario.id,
        nombre=body.nombre,
        cargo=body.cargo,
        telefono=body.telefono,
        bio=body.bio,
    )
    return UsuarioOut.model_validate(actualizado)


@router.post("/me/avatar", response_model=UsuarioOut)
async def subir_avatar(
    archivo: UploadFile = File(...),
    usuario: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> UsuarioOut:
    contenido = await archivo.read(AVATAR_MAX_BYTES + 1)
    actualizado = service.actualizar_avatar(
        usuario_id=usuario.id,
        contenido=contenido,
        content_type=archivo.content_type or "",
    )
    return UsuarioOut.model_validate(actualizado)


@router.get("/me/avatar")
def ver_avatar(
    usuario: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> StreamingResponse:
    resultado = service.obtener_avatar(usuario.id)
    if resultado is None:
        raise NotFoundError("Avatar no encontrado")
    content_type, flujo = resultado
    return StreamingResponse(
        flujo,
        media_type=content_type,
        headers={"Cache-Control": "no-cache"},
    )


@router.delete("/me/avatar", status_code=204)
def quitar_avatar(
    usuario: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> Response:
    service.eliminar_avatar(usuario.id)
    return Response(status_code=204)


@router.post("/me/password", status_code=204)
def cambiar_password(
    body: CambioPasswordIn,
    usuario: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> Response:
    service.cambiar_password(
        usuario_id=usuario.id,
        password_actual=body.password_actual,
        password_nueva=body.password_nueva,
    )
    return Response(status_code=204)
