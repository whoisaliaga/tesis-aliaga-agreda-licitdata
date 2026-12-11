"""Punto de entrada de la API LicitData."""
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from licitdata.modules.analisis.api.router import router as analisis_router
from licitdata.modules.auditoria.api.router import router as auditoria_router
from licitdata.modules.auditoria.application.middleware import (
    RegistroActividad,
    instalar_middleware_auditoria,
)
from licitdata.modules.auditoria.application.service import AuditoriaService
from licitdata.modules.auditoria.infrastructure.repository import PostgresAuditoriaRepository
from licitdata.modules.catalogos.api.router import router as catalogos_router
from licitdata.modules.configuracion_ia.api.router import router as configuracion_ia_router
from licitdata.modules.documentos.api.router import router as documentos_router
from licitdata.modules.identidad.api.router_admin import router as admin_router
from licitdata.modules.identidad.api.router_auth import router as auth_router
from licitdata.modules.identidad.api.router_usuarios import router as usuarios_router
from licitdata.modules.identidad.infrastructure.repository import PostgresIdentidadRepository
from licitdata.modules.ingesta.api.router import publico_router as sincronizacion_router
from licitdata.modules.ingesta.api.router import router as ingesta_router
from licitdata.modules.ingesta.infrastructure.soda import cerrar_clientes
from licitdata.modules.licitaciones.api.router import router as licitaciones_router
from licitdata.modules.notificaciones.api.router import router as notificaciones_router
from licitdata.modules.ofertas.api.router import router as ofertas_router
from licitdata.modules.vigilancia.api.router import router as vigilancia_criterios_router
from licitdata.shared.config import get_settings, validar_configuracion
from licitdata.shared.db import close_pool, get_pool
from licitdata.shared.errors import install_error_handlers
from licitdata.shared.health import router as health_router
from licitdata.shared.logging import configure_logging
from licitdata.shared.metrics import (
    HTTP_DURACION,
    HTTP_EN_CURSO,
    HTTP_REQUESTS,
    iniciar_servidor_métricas,
    plantilla_ruta,
)

logger = logging.getLogger("licitdata.http")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)

    if len(settings.jwt_secret) < 32:
        raise RuntimeError(
            "JWT_SECRET es obligatorio y debe tener al menos 32 caracteres. "
            "Genéralo con: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
        )

    # Falla de inmediato si la configuración no es válida para el entorno: es
    # preferible no arrancar a arrancar con secretos de desarrollo.
    validar_configuracion(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        try:
            yield
        finally:
            cerrar_clientes()
            close_pool()

    # El esquema y la documentación interactiva solo se publican en desarrollo:
    # fuera de él describen la superficie de la API a cualquiera que la alcance.
    exposicion = not settings.exige_secretos
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Inteligencia de contratación pública (SECOP II, Colombia).",
        lifespan=lifespan,
        docs_url="/docs" if exposicion else None,
        redoc_url="/redoc" if exposicion else None,
        openapi_url="/openapi.json" if exposicion else None,
    )

    if settings.metrics_enabled:
        # Puerto interno: /metrics no pasa por la API ni por su contrato OpenAPI.
        iniciar_servidor_métricas(settings.metrics_port, pool_factory=get_pool)

    app.add_middleware(GZipMiddleware, minimum_size=1000)
    # `*` sólo en desarrollo: la validación impide arrancar con `*` en
    # producción, donde la lista se toma de ALLOWED_HOSTS.
    if settings.hosts_permitidos != ["*"]:
        app.add_middleware(
            TrustedHostMiddleware, allowed_hosts=settings.hosts_permitidos
        )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Accept",
            "X-Requested-With",
        ],
    )

    @app.middleware("http")
    async def _timing(request: Request, call_next):
        inicio = time.perf_counter()
        metodo = request.method
        HTTP_EN_CURSO.labels(metodo).inc()
        try:
            respuesta = await call_next(request)
        except Exception:
            HTTP_EN_CURSO.labels(metodo).dec()
            HTTP_REQUESTS.labels(metodo, plantilla_ruta(request), "500").inc()
            raise
        milisegundos = (time.perf_counter() - inicio) * 1000
        if exposicion:
            respuesta.headers["X-Process-Time-Ms"] = f"{milisegundos:.1f}"
        # La ruta se agrega por plantilla: la cardinalidad no depende de los datos.
        HTTP_REQUESTS.labels(metodo, plantilla_ruta(request), str(respuesta.status_code)).inc()
        HTTP_DURACION.labels(metodo, plantilla_ruta(request)).observe(milisegundos / 1000)
        HTTP_EN_CURSO.labels(metodo).dec()
        if milisegundos >= settings.slow_request_ms:
            logger.warning(
                "request lento %.1fms %s %s status=%s",
                milisegundos,
                request.method,
                request.url.path,
                respuesta.status_code,
            )
        return respuesta

    # La auditoría de actividad: registra qué hace cada usuario y mantiene al
    # día la última actividad de su sesión. En `test` no se instala: escribe
    # en PostgreSQL y la suite unitaria no depende de la base.
    if settings.audit_activity_enabled and settings.environment != "test":
        instalar_middleware_auditoria(
            app,
            servicio=AuditoriaService(PostgresAuditoriaRepository(get_pool())),
            registro=RegistroActividad(),
            marcar_sesion=PostgresIdentidadRepository(get_pool()).registrar_actividad,
        )

    install_error_handlers(app)
    app.include_router(health_router)
    app.include_router(catalogos_router)
    app.include_router(analisis_router)
    app.include_router(auth_router)
    app.include_router(usuarios_router)
    app.include_router(admin_router)
    app.include_router(auditoria_router)
    app.include_router(licitaciones_router)
    app.include_router(ingesta_router)
    app.include_router(sincronizacion_router)
    app.include_router(documentos_router)
    app.include_router(ofertas_router)
    app.include_router(notificaciones_router)
    app.include_router(configuracion_ia_router)
    app.include_router(vigilancia_criterios_router)

    return app


app = create_app()
