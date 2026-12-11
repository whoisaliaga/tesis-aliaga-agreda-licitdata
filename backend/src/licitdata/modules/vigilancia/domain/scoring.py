"""Score determinístico de una licitación: el código decide lo obvio.

Solo la zona gris llega al modelo de IA. Cada decisión devuelve sus motivos,
para que sea explicable y auditable.

Bandas:
- ``descartada``: un descarte duro (exclusión o monto fuera de rango).
- ``baja``: score < ``banda_baja`` → se descarta sin IA.
- ``alta``: score >= ``banda_alta`` → se notifica sin IA.
- ``gris``: el resto → screening con IA (respetando el tope diario).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal

from .models import Candidato

PREFIJO_REGLAS = "[Reglas]"
MAX_PUNTOS_KEYWORDS = 60
PUNTOS_AREA = 20
PUNTOS_ENTIDAD = 10
PUNTOS_MONTO = 10

DESCARTADA = "descartada"
BAJA = "baja"
GRIS = "gris"
ALTA = "alta"


def normalizar(texto: str | None) -> str:
    """Minúsculas, sin tildes y con espacios simples."""
    if not texto:
        return ""
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    )
    return " ".join(sin_tildes.lower().split())


def _contiene(texto: str, frase: str) -> bool:
    frase = normalizar(frase)
    if not frase:
        return False
    return re.search(rf"(?<!\w){re.escape(frase)}(?!\w)", texto) is not None


@dataclass(frozen=True, slots=True)
class CriteriosScoring:
    keywords: dict[str, int] = field(default_factory=dict)
    exclusiones: list[str] = field(default_factory=list)
    areas: list[int] = field(default_factory=list)
    entidades: list[str] = field(default_factory=list)
    monto_minimo: float | None = None
    monto_maximo: float | None = None
    banda_baja: int = 30
    banda_alta: int = 80


@dataclass(frozen=True, slots=True)
class Puntaje:
    score: int
    banda: str
    motivos: list[str]


def _motivo(texto: str) -> str:
    return f"{PREFIJO_REGLAS} {texto}"


def puntuar(candidato: Candidato, criterios: CriteriosScoring) -> Puntaje:
    texto = normalizar(f"{candidato.nombre} {candidato.descripcion or ''}")

    for exclusion in criterios.exclusiones:
        if _contiene(texto, exclusion):
            return Puntaje(0, DESCARTADA, [_motivo(f"Exclusión: '{exclusion}'")])

    monto = candidato.monto_estimado
    if monto is not None:
        if criterios.monto_minimo is not None and monto < Decimal(str(criterios.monto_minimo)):
            return Puntaje(0, DESCARTADA, [_motivo("Monto por debajo del mínimo")])
        if criterios.monto_maximo is not None and monto > Decimal(str(criterios.monto_maximo)):
            return Puntaje(0, DESCARTADA, [_motivo("Monto por encima del máximo")])

    motivos: list[str] = []
    puntos_keywords = 0
    for keyword, peso in criterios.keywords.items():
        if _contiene(texto, keyword):
            puntos_keywords += peso
            motivos.append(_motivo(f"Keyword '{keyword}' (+{peso})"))
    score = min(puntos_keywords, MAX_PUNTOS_KEYWORDS)

    if criterios.areas and set(candidato.area_codigos) & set(criterios.areas):
        score += PUNTOS_AREA
        motivos.append(_motivo(f"Área de interés (+{PUNTOS_AREA})"))

    organismo = normalizar(candidato.organismo)
    entidad = next((e for e in criterios.entidades if _contiene(organismo, e)), None)
    if entidad:
        score += PUNTOS_ENTIDAD
        motivos.append(_motivo(f"Entidad prioritaria '{entidad}' (+{PUNTOS_ENTIDAD})"))

    if monto is not None and criterios.monto_minimo is not None:
        score += PUNTOS_MONTO
        motivos.append(_motivo(f"Monto dentro del rango (+{PUNTOS_MONTO})"))

    score = min(score, 100)
    if score >= criterios.banda_alta:
        banda = ALTA
    elif score < criterios.banda_baja:
        banda = BAJA
    else:
        banda = GRIS
    if not motivos:
        motivos.append(_motivo("Sin coincidencias con los criterios"))
    return Puntaje(score, banda, motivos)
