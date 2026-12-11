"""Errores del dominio de identidad."""
from typing import TYPE_CHECKING

from licitdata.shared.errors import AppError

if TYPE_CHECKING:
    from .models import Rol


class CredencialesInvalidas(AppError):
    status_code = 401
    code = "invalid_credentials"


class PermisoDenegado(AppError):
    status_code = 403
    code = "forbidden"


class Conflicto(AppError):
    status_code = 409
    code = "conflict"


class TokenInvalido(AppError):
    status_code = 400
    code = "invalid_token"


class ReglaNegocio(AppError):
    status_code = 400
    code = "business_rule"


class NoAutenticado(AppError):
    status_code = 401
    code = "unauthorized"


class DemasiadasSolicitudes(AppError):
    status_code = 429
    code = "rate_limited"


def exigir_analisis(rol: "Rol") -> None:
    """Exige un rol que puede pedir análisis y registrar su revisión.

    Los roles privilegiados y el de analista cumplen; el usuario base solo
    puede leer.
    """
    if not rol.puede_analizar:
        raise PermisoDenegado("Requiere rol analista")
