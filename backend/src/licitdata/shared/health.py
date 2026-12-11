"""Endpoints de salud."""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from licitdata.shared.db import get_pool

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    """Liveness: la API responde."""
    return {"status": "ok"}


@router.get("/health/ready")
def ready() -> JSONResponse:
    """Readiness: la API puede hablar con PostgreSQL."""
    try:
        with get_pool().connection() as conn:
            conn.execute("SELECT 1")
    except Exception:
        return JSONResponse(status_code=503, content={"status": "unavailable"})
    return JSONResponse(status_code=200, content={"status": "ready"})
