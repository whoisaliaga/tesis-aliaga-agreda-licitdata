"""Errores del proveedor de IA."""
from licitdata.shared.errors import AppError


class ErrorIA(AppError):
    status_code = 502
    code = "ai_error"


class RespuestaIAInvalida(ErrorIA):
    code = "ai_invalid_response"
