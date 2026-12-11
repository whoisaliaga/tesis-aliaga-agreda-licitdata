"""Errores de aplicación y envelope uniforme de error.

Contrato: toda respuesta de error tiene la forma

    {"error": {"code": "not_found", "message": "...", "details": null}}

Las respuestas exitosas devuelven el recurso JSON directamente.
"""
import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("licitdata.errors")


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(
        self,
        message: str,
        *,
        details: object = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.details = details
        # Cabeceras de respuesta (por ejemplo `Retry-After` en un 429).
        self.headers = headers or {}


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ServicioNoDisponible(AppError):
    """La dependencia que sostiene la operación no responde.

    Se usa, por ejemplo, cuando Redis está configurado pero caído y una
    cuota de coste no puede aplicarse: es preferible rechazar la operación
    que servirla sin el guard que la protegía.
    """

    status_code = 503
    code = "service_unavailable"


def error_body(code: str, message: str, details: object = None, correlation_id: str | None = None) -> dict:
    body: dict = {"error": {"code": code, "message": message, "details": details}}
    if correlation_id:
        body["error"]["correlationId"] = correlation_id
    return body


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=jsonable_encoder(error_body(exc.code, exc.message, exc.details)),
            headers=exc.headers or None,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {401: "unauthorized", 403: "forbidden", 404: "not_found"}.get(
            exc.status_code, "http_error"
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=jsonable_encoder(error_body(code, str(exc.detail))),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Nunca se reenvía `input`: puede contener contraseñas en claro.
        detalles = [
            {
                "loc": list(error.get("loc", [])),
                "msg": error.get("msg", ""),
                "type": error.get("type", ""),
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=jsonable_encoder(
                error_body("validation_error", "Datos inválidos", detalles)
            ),
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        correlation_id = str(uuid.uuid4())
        logger.exception("error no controlado correlation_id=%s", correlation_id)
        return JSONResponse(
            status_code=500,
            content=error_body(
                "internal_error", "Error interno del servidor", None, correlation_id
            ),
        )
