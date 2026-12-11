"""Validación del JSON devuelto por la IA."""
from __future__ import annotations

import logging
import unicodedata

from pydantic import BaseModel, Field, ValidationError

from .errores import RespuestaIAInvalida

logger = logging.getLogger("licitdata.ia")

DECISIONES = {"participar", "no_participar", "analizar_mas"}


def _normalizar(valor: str) -> str:
    sin_acentos = "".join(
        caracter
        for caracter in unicodedata.normalize("NFKD", valor or "")
        if not unicodedata.combining(caracter)
    )
    return " ".join(sin_acentos.upper().split())


def _fuente_valida(documento: str, documentos: set[str]) -> bool:
    if not documentos:
        return True
    nombre = _normalizar(documento)
    for valido in documentos:
        candidato = _normalizar(valido)
        if candidato and (candidato in nombre or nombre in candidato):
            return True
    return any(
        clave in nombre for clave in ("LICITACION", "CONTEXTO", "PROCESO", "SECOP")
    )


class EvidenciaDocumento(BaseModel):
    documento: str
    pagina: int | None = None
    cita: str = ""


class RelacionEmpresa(BaseModel):
    servicio: str
    evidencia: str = ""
    brecha: str = ""
    accion: str = ""


class Recomendacion(BaseModel):
    decision: str
    confianza: int = Field(ge=0, le=100)
    condiciones: list[str] = Field(default_factory=list)
    justificacion: str = ""


class ResultadoPresente(BaseModel):
    resumenEjecutivo: str
    informacionClave: list[str] = Field(default_factory=list)
    riesgos: list[str] = Field(default_factory=list)
    preguntasEntidad: list[str] = Field(default_factory=list)
    relacionEmpresa: list[RelacionEmpresa] = Field(default_factory=list)
    competencia: list[str] = Field(default_factory=list)
    evidencia: list[EvidenciaDocumento] = Field(default_factory=list)
    recomendacion: Recomendacion


def _normalizar_decision(valor: str) -> str:
    limpio = (valor or "").strip().lower().replace(" ", "_")
    if limpio in DECISIONES:
        return limpio
    if limpio in {"si", "sí", "participar_si"}:
        return "participar"
    if limpio in {"no", "no_participar"}:
        return "no_participar"
    return "analizar_mas"


def validar_presente(datos: dict, documentos: set[str]) -> tuple[dict, list[str]]:
    try:
        modelo = ResultadoPresente.model_validate(datos)
    except ValidationError as exc:
        raise RespuestaIAInvalida(f"Respuesta de IA incompleta: {exc.errors()[:3]}") from exc

    advertencias: list[str] = []
    evidencia = []
    for item in modelo.evidencia:
        if _fuente_valida(item.documento, documentos):
            evidencia.append(item)
        else:
            advertencias.append(f"Evidencia descartada: documento desconocido {item.documento}")

    modelo.recomendacion.decision = _normalizar_decision(modelo.recomendacion.decision)
    resultado = modelo.model_dump()
    resultado["evidencia"] = [item.model_dump() for item in evidencia]
    return resultado, advertencias


class ResultadoScreening(BaseModel):
    interes: int = Field(ge=0, le=100)
    decision: str
    motivos: list[str] = Field(default_factory=list)
    senales: list[str] = Field(default_factory=list)


def validar_screening(datos: dict) -> tuple[dict, list[str]]:
    """Valida el JSON del screening liviano y normaliza la decisión."""
    try:
        modelo = ResultadoScreening.model_validate(datos)
    except ValidationError as exc:
        raise RespuestaIAInvalida(
            f"Respuesta de IA incompleta: {exc.errors()[:3]}"
        ) from exc

    decision = "notificar" if _normalizar(modelo.decision) in {
        "NOTIFICAR",
        "NOTIFICAR OPORTUNIDAD",
    } else "descartar"
    modelo.decision = decision
    return modelo.model_dump(), []
