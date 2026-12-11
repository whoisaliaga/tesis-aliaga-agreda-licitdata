"""Endpoints de autenticación y sesión."""
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from licitdata.shared.config import get_settings
from licitdata.shared.errors import error_body
from licitdata.shared.ratelimit import (
    login_ip_limiter,
    login_limiter,
    mfa_limiter,
    refresh_limiter,
    reset_limiter,
)

from ..application.service import IdentidadService
from ..domain.errors import (
    CredencialesInvalidas,
    DemasiadasSolicitudes,
    NoAutenticado,
    ReglaNegocio,
    TokenInvalido,
)
from ..domain.models import DesafioMFA, Usuario
from .dependencies import get_current_user, get_service
from .schemas import (
    LoginIn,
    MfaCodigoIn,
    MfaEstadoOut,
    MfaLoginIn,
    MfaPasswordIn,
    MfaRequiredOut,
    MfaSetupOut,
    PoliticaPasswordOut,
    ResetIn,
    ResetOkOut,
    SesionActivaOut,
    SesionesRevocadasOut,
    SesionOut,
    UsuarioOut,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

_COOKIE_PATH = "/api/v1/auth"


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


def _set_refresh_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        max_age=settings.refresh_token_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path=_COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.cookie_name,
        path=_COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )


def _sesion_out(sesion) -> SesionOut:
    return SesionOut(
        access_token=sesion.access_token,
        usuario=UsuarioOut.model_validate(sesion.usuario),
    )


@router.get("/politica-password", response_model=PoliticaPasswordOut)
def politica_password() -> PoliticaPasswordOut:
    """Reglas de contraseña vigentes, públicas para que los formularios las muestren."""
    settings = get_settings()
    return PoliticaPasswordOut(
        min_length=settings.password_min_length,
        requiere_mixta=settings.password_requiere_mixta,
    )


# Las sesiones viven bajo /auth porque la cookie del refresh solo viaja a esta
# ruta, y así la API puede decir cuál de las sesiones es la actual.
@router.get("/sesiones", response_model=list[SesionActivaOut])
def listar_sesiones(
    request: Request,
    usuario: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> list[SesionActivaOut]:
    sesiones = service.listar_sesiones(
        usuario_id=usuario.id, token_actual=request.cookies.get(get_settings().cookie_name)
    )
    return [SesionActivaOut.model_validate(s) for s in sesiones]


@router.post("/sesiones/revocar-otras", response_model=SesionesRevocadasOut)
def revocar_otras_sesiones(
    request: Request,
    usuario: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> SesionesRevocadasOut:
    cerradas = service.revocar_otras_sesiones(
        usuario_id=usuario.id,
        token_actual=request.cookies.get(get_settings().cookie_name),
        ip=_ip(request),
        user_agent=_user_agent(request),
    )
    return SesionesRevocadasOut(cerradas=cerradas)


@router.delete("/sesiones/{sesion_id}", status_code=204)
def revocar_sesion(
    sesion_id: UUID,
    request: Request,
    usuario: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> Response:
    service.revocar_sesion(
        usuario_id=usuario.id,
        sesion_id=sesion_id,
        ip=_ip(request),
        user_agent=_user_agent(request),
    )
    return Response(status_code=204)


@router.post("/login", response_model=SesionOut | MfaRequiredOut)
def login(
    body: LoginIn,
    request: Request,
    response: Response,
    service: IdentidadService = Depends(get_service),
) -> SesionOut | MfaRequiredOut:
    if not body.email.strip() or not body.password:
        raise ReglaNegocio("Email y contraseña requeridos")

    ip = _ip(request)
    key = f"login:{ip}:{body.email.strip().lower()}"
    key_ip = f"login_ip:{ip}"
    espera = max(
        login_limiter.retry_after(key),
        login_ip_limiter.retry_after(key_ip),
    )
    if espera:
        raise DemasiadasSolicitudes(f"Demasiados intentos. Reintente en {espera}s")

    try:
        resultado = service.login(
            email=body.email,
            password=body.password,
            ip=ip,
            user_agent=_user_agent(request),
        )
    except CredencialesInvalidas:
        login_limiter.record_failure(key)
        login_ip_limiter.record_failure(key_ip)
        raise

    login_limiter.reset(key)
    login_ip_limiter.reset(key_ip)
    if isinstance(resultado, DesafioMFA):
        return MfaRequiredOut(challenge=resultado.challenge)
    _set_refresh_cookie(response, resultado.refresh_token)
    return _sesion_out(resultado)


@router.get("/mfa", response_model=MfaEstadoOut)
def estado_mfa(
    usuario: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> MfaEstadoOut:
    return MfaEstadoOut(mfa_habilitado=service.mfa_habilitado(usuario.id))


@router.post("/mfa/configurar", response_model=MfaSetupOut)
def configurar_mfa(
    usuario: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> MfaSetupOut:
    secreto, uri = service.configurar_mfa(usuario_id=usuario.id)
    return MfaSetupOut(secret=secreto, otpauth_uri=uri)


@router.post("/mfa/confirmar", response_model=MfaEstadoOut)
def confirmar_mfa(
    body: MfaCodigoIn,
    usuario: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> MfaEstadoOut:
    service.confirmar_mfa(usuario_id=usuario.id, codigo=body.codigo)
    return MfaEstadoOut(mfa_habilitado=True)


@router.post("/mfa/deshabilitar", status_code=204)
def deshabilitar_mfa(
    body: MfaPasswordIn,
    usuario: Usuario = Depends(get_current_user),
    service: IdentidadService = Depends(get_service),
) -> Response:
    service.deshabilitar_mfa(usuario_id=usuario.id, password=body.password)
    return Response(status_code=204)


@router.post("/mfa/login", response_model=SesionOut)
def mfa_login(
    body: MfaLoginIn,
    request: Request,
    response: Response,
    service: IdentidadService = Depends(get_service),
) -> SesionOut:
    key = f"mfa:{_ip(request)}"
    espera = mfa_limiter.retry_after(key)
    if espera:
        raise DemasiadasSolicitudes(f"Demasiados intentos. Reintente en {espera}s")
    try:
        sesion = service.login_mfa(
            challenge=body.challenge,
            codigo=body.codigo,
            ip=_ip(request),
            user_agent=_user_agent(request),
        )
    except CredencialesInvalidas:
        mfa_limiter.record_failure(key)
        raise
    mfa_limiter.reset(key)
    _set_refresh_cookie(response, sesion.refresh_token)
    return _sesion_out(sesion)


@router.post("/refresh", response_model=SesionOut)
def refresh(
    request: Request,
    response: Response,
    service: IdentidadService = Depends(get_service),
) -> SesionOut | JSONResponse:
    settings = get_settings()
    token = request.cookies.get(settings.cookie_name)
    key = f"refresh:{_ip(request)}"
    espera = refresh_limiter.retry_after(key)
    if espera:
        raise DemasiadasSolicitudes(f"Demasiadas solicitudes. Reintente en {espera}s")

    try:
        sesion = service.refresh(
            token=token, ip=_ip(request), user_agent=_user_agent(request)
        )
    except NoAutenticado:
        refresh_limiter.record_failure(key)
        fallo = JSONResponse(
            status_code=401,
            content=error_body("unauthorized", "Sesión expirada"),
        )
        _clear_refresh_cookie(fallo)
        return fallo

    refresh_limiter.reset(key)
    _set_refresh_cookie(response, sesion.refresh_token)
    return _sesion_out(sesion)


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    service: IdentidadService = Depends(get_service),
) -> Response:
    settings = get_settings()
    service.logout(
        token=request.cookies.get(settings.cookie_name),
        ip=_ip(request),
        user_agent=_user_agent(request),
    )
    _clear_refresh_cookie(response)
    response.status_code = 204
    return response


@router.post("/reset-password", response_model=ResetOkOut)
def reset_password(
    body: ResetIn,
    request: Request,
    service: IdentidadService = Depends(get_service),
) -> ResetOkOut:
    key = f"reset:{_ip(request)}"
    espera = reset_limiter.retry_after(key)
    if espera:
        raise DemasiadasSolicitudes(f"Demasiadas solicitudes. Reintente en {espera}s")

    try:
        service.restablecer_password(
            token=body.token, nueva_password=body.nueva_password, ip=_ip(request)
        )
    except TokenInvalido:
        reset_limiter.record_failure(key)
        raise

    reset_limiter.reset(key)
    return ResetOkOut()
