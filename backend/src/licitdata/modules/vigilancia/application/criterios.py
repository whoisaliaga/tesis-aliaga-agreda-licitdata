"""Caso de uso de los criterios del score: lectura y edición validada."""
from __future__ import annotations

from dataclasses import asdict
from typing import Protocol
from uuid import UUID

from licitdata.modules.identidad.domain.errors import ReglaNegocio

from ..domain.scoring import CriteriosScoring, normalizar

MAX_PESO = 100


class CriteriosRepository(Protocol):
    def obtener(self) -> CriteriosScoring | None: ...

    def guardar(self, criterios: CriteriosScoring, *, actor_id: UUID) -> None: ...


def criterios_desde_dict(datos: dict) -> CriteriosScoring:
    return CriteriosScoring(
        keywords={str(k): int(v) for k, v in (datos.get("keywords") or {}).items()},
        exclusiones=[str(x) for x in datos.get("exclusiones") or []],
        areas=[int(x) for x in datos.get("areas") or []],
        entidades=[str(x) for x in datos.get("entidades") or []],
        monto_minimo=datos.get("monto_minimo"),
        monto_maximo=datos.get("monto_maximo"),
        banda_baja=int(datos.get("banda_baja", 30)),
        banda_alta=int(datos.get("banda_alta", 80)),
    )


def criterios_a_dict(criterios: CriteriosScoring) -> dict:
    return asdict(criterios)


def _limpias(frases: list[str]) -> list[str]:
    vistas: list[str] = []
    for frase in frases:
        limpia = normalizar(frase)
        if limpia and limpia not in vistas:
            vistas.append(limpia)
    return vistas


def validar(criterios: CriteriosScoring) -> CriteriosScoring:
    """Normaliza las frases y rechaza combinaciones que romperían el ruteo."""
    keywords: dict[str, int] = {}
    for keyword, peso in criterios.keywords.items():
        limpia = normalizar(keyword)
        if not limpia:
            continue
        if not 1 <= peso <= MAX_PESO:
            raise ReglaNegocio(f"El peso de '{keyword}' debe estar entre 1 y {MAX_PESO}")
        keywords[limpia] = peso
    if not keywords:
        raise ReglaNegocio("Debe haber al menos una keyword")

    if not 0 <= criterios.banda_baja < criterios.banda_alta <= 100:
        raise ReglaNegocio("Las bandas deben cumplir 0 ≤ baja < alta ≤ 100")
    for nombre, monto in (("mínimo", criterios.monto_minimo), ("máximo", criterios.monto_maximo)):
        if monto is not None and monto < 0:
            raise ReglaNegocio(f"El monto {nombre} no puede ser negativo")
    if (
        criterios.monto_minimo is not None
        and criterios.monto_maximo is not None
        and criterios.monto_minimo > criterios.monto_maximo
    ):
        raise ReglaNegocio("El monto mínimo no puede superar al máximo")

    return CriteriosScoring(
        keywords=keywords,
        exclusiones=_limpias(criterios.exclusiones),
        areas=sorted(set(criterios.areas)),
        entidades=_limpias(criterios.entidades),
        monto_minimo=criterios.monto_minimo,
        monto_maximo=criterios.monto_maximo,
        banda_baja=criterios.banda_baja,
        banda_alta=criterios.banda_alta,
    )


class CriteriosService:
    def __init__(self, repository: CriteriosRepository) -> None:
        self._repo = repository

    def obtener(self) -> CriteriosScoring | None:
        return self._repo.obtener()

    def actualizar(self, criterios: CriteriosScoring, *, actor_id: UUID) -> CriteriosScoring:
        validos = validar(criterios)
        self._repo.guardar(validos, actor_id=actor_id)
        return validos
