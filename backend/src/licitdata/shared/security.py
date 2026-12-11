"""Primitivas de seguridad: JWT y tokens opacos."""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import jwt

from .config import get_settings

_ALGORITHM = "HS256"
_ISSUER = "licitdata"
_AUDIENCE = "licitdata-api"


def _secret() -> str:
    secret = get_settings().jwt_secret
    if len(secret) < 32:
        raise RuntimeError(
            "JWT_SECRET es obligatorio y debe tener al menos 32 caracteres"
        )
    return secret


def nuevo_token_opaco() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def crear_access_token(
    *, usuario_id: str, email: str, rol: str, sesion_id: str | None = None
) -> str:
    """Access token con la identidad de la sesión en el claim `sid`.

    El claim permite atribuir una petición a una sesión concreta (y no solo a
    un usuario) sin tocar la base de datos en cada request.
    """
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": usuario_id,
        "email": email,
        "rol": rol,
        "type": "access",
        "iss": _ISSUER,
        "aud": _AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_minutes)).timestamp()),
    }
    if sesion_id:
        payload["sid"] = sesion_id
    return jwt.encode(payload, _secret(), algorithm=_ALGORITHM)


def decodificar_access_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(
            token,
            _secret(),
            algorithms=[_ALGORITHM],
            issuer=_ISSUER,
            audience=_AUDIENCE,
        )
    except jwt.PyJWTError:
        return None
    if payload.get("type") != "access":
        return None
    return payload


def crear_mfa_token(*, usuario_id: str, minutos: int = 5) -> str:
    """Token corto que prueba la contraseña y pide el segundo factor."""
    ahora = datetime.now(UTC)
    payload = {
        "sub": usuario_id,
        "type": "mfa",
        "iss": _ISSUER,
        "aud": _AUDIENCE,
        "iat": int(ahora.timestamp()),
        "exp": int((ahora + timedelta(minutes=minutos)).timestamp()),
    }
    return jwt.encode(payload, _secret(), algorithm=_ALGORITHM)


def decodificar_mfa_token(token: str) -> str | None:
    try:
        payload = jwt.decode(
            token,
            _secret(),
            algorithms=[_ALGORITHM],
            issuer=_ISSUER,
            audience=_AUDIENCE,
        )
    except jwt.PyJWTError:
        return None
    if payload.get("type") != "mfa" or not payload.get("sub"):
        return None
    return str(payload["sub"])
