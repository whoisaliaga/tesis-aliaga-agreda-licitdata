"""Errores de ingesta."""
from licitdata.shared.errors import AppError


class SincronizacionEnCurso(AppError):
    status_code = 409
    code = "sync_in_progress"
