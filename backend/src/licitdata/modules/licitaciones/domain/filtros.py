"""Validación y normalización de filtros de licitaciones."""
from dataclasses import replace

from licitdata.modules.identidad.domain.errors import ReglaNegocio

from .models import FiltrosLicitacion

SORT_COLUMNS: dict[str, str] = {
    "fecha_publicacion": "fecha_publicacion",
    "fecha_cierre": "fecha_cierre",
    "nombre": "nombre",
    "monto_estimado": "monto_estimado",
    "codigo_externo": "codigo_externo",
}

PAGE_SIZE_MAX = 100


def validar(filtros: FiltrosLicitacion) -> FiltrosLicitacion:
    if filtros.page < 1:
        raise ReglaNegocio("La página debe ser mayor que cero")
    if not 1 <= filtros.page_size <= PAGE_SIZE_MAX:
        raise ReglaNegocio(f"El tamaño de página debe estar entre 1 y {PAGE_SIZE_MAX}")

    sort_by = filtros.sort_by if filtros.sort_by in SORT_COLUMNS else "fecha_publicacion"
    sort_dir = filtros.sort_dir.lower() if filtros.sort_dir.lower() in {"asc", "desc"} else "desc"

    if (
        filtros.monto_desde is not None
        and filtros.monto_hasta is not None
        and filtros.monto_desde > filtros.monto_hasta
    ):
        raise ReglaNegocio("El monto desde no puede ser mayor que el monto hasta")

    if (
        filtros.fecha_desde is not None
        and filtros.fecha_hasta is not None
        and filtros.fecha_desde > filtros.fecha_hasta
    ):
        raise ReglaNegocio("La fecha desde no puede ser posterior a la fecha hasta")

    if (
        filtros.oferentes_desde is not None
        and filtros.oferentes_hasta is not None
        and filtros.oferentes_desde > filtros.oferentes_hasta
    ):
        raise ReglaNegocio("Oferentes desde no puede ser mayor que oferentes hasta")

    if (
        filtros.respuestas_desde is not None
        and filtros.respuestas_hasta is not None
        and filtros.respuestas_desde > filtros.respuestas_hasta
    ):
        raise ReglaNegocio("Respuestas desde no puede ser mayor que respuestas hasta")

    search = (filtros.search or "").strip() or None

    return replace(
        filtros,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
        area=None if filtros.sin_clasificar else filtros.area,
    )
