"""Modelo de ingesta."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Proceso:
    codigo_externo: str
    nombre: str
    descripcion: str | None
    organismo: str | None
    nit_entidad: str | None
    estado_codigo: int
    tipo_codigo: str
    moneda_iso: str | None
    monto_estimado: Decimal | None
    fecha_publicacion: datetime | None
    fecha_cierre: datetime | None
    fecha_adjudicacion: datetime | None
    departamento_codigo: str | None
    ciudad: str | None
    url_proceso: str | None
    id_portafolio: str | None
    referencia_proceso: str | None
    codigo_unspsc: str | None
    nombre_proveedor_adjudicado: str | None
    nit_proveedor_adjudicado: str | None
    valor_adjudicado: Decimal | None
    fase: str | None
    tipo_contrato: str | None
    adjudicado: bool | None
    estado_procedimiento: str | None
    manifestaciones_count: int
    respuestas_count: int
    proveedores_unicos_count: int
    visualizaciones: int
    fecha_ultima_publicacion: datetime | None
    numero_lotes: int | None
    duracion: int | None
    unidad_duracion: str | None
    justificacion_modalidad: str | None
    nombre_adjudicador: str | None
    area_codigos: list[int]
    datos_origen: dict


@dataclass(frozen=True, slots=True)
class ResultadoSincronizacion:
    id: int
    estado: str
    inicio: datetime | None
    fin: datetime | None
    ventana_desde: date | None
    ventana_hasta: date | None
    filas_leidas: int
    filas_insertadas: int
    filas_actualizadas: int
    errores: int
    mensaje: str | None
