"""Modelo de análisis Presente."""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ContextoLicitacion:
    id: int
    codigo: str
    nombre: str
    descripcion: str | None
    organismo: str | None
    estado_codigo: int
    tipo_codigo: str
    fecha_cierre: datetime | None
    fecha_publicacion: datetime | None
    monto_estimado: object | None
    moneda_iso: str | None
    url_proceso: str | None
    id_portafolio: str | None
    updated_at: datetime | None


@dataclass(frozen=True, slots=True)
class Analisis:
    id: int
    licitacion_id: int
    codigo: str
    nombre: str
    perfil: str
    estado: str
    input_hash: str | None
    contexto: dict | None
    resultado: dict | None
    resumen: str | None
    recomendacion: str | None
    confianza: int | None
    error: str | None
    modelo: str | None
    advertencias: list | None
    solicitado_por: str | None
    created_at: datetime | None
    updated_at: datetime | None
    completed_at: datetime | None
    revisado_por: str | None
    revisado_en: datetime | None
    notas_revision: str | None
    desactualizado: bool = False


@dataclass(frozen=True, slots=True)
class TextoDocumento:
    nombre: str
    texto: str
    paginas: int | None
    metodo: str | None
    error: str | None
