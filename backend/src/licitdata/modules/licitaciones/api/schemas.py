"""Schemas HTTP de licitaciones."""
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, field_serializer
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class LicitacionResumenOut(ApiModel):
    id: int
    codigo_externo: str
    nombre: str
    organismo: str | None = None
    estado_codigo: int
    estado_nombre: str
    estado_procedimiento: str | None = None
    tipo_codigo: str
    fecha_publicacion: datetime | None = None
    fecha_cierre: datetime | None = None
    fecha_ultima_publicacion: datetime | None = None
    monto_estimado: Decimal | None = None
    moneda_iso: str | None = None
    oferentes_count: int
    respuestas_count: int
    proveedores_unicos_count: int
    manifestaciones_count: int
    visualizaciones: int
    numero_lotes: int | None = None
    duracion: int | None = None
    unidad_duracion: str | None = None
    adjudicado: bool | None = None
    justificacion_modalidad: str | None = None
    nombre_adjudicador: str | None = None
    abierta: bool
    participamos: bool
    seguida: bool

    @field_serializer("monto_estimado")
    def _monto(self, valor: Decimal | None) -> float | None:
        return float(valor) if valor is not None else None


class LicitacionDetalleOut(LicitacionResumenOut):
    descripcion: str | None = None
    nit_entidad: str | None = None
    fecha_adjudicacion: datetime | None = None
    departamento_codigo: str | None = None
    departamento_nombre: str | None = None
    ciudad: str | None = None
    url_proceso: str | None = None
    id_portafolio: str | None = None
    referencia_proceso: str | None = None
    codigo_unspsc: str | None = None
    nombre_proveedor_adjudicado: str | None = None
    nit_proveedor_adjudicado: str | None = None
    valor_adjudicado: Decimal | None = None
    fase: str | None = None
    tipo_contrato: str | None = None
    area_codigos: list[int]

    @field_serializer("valor_adjudicado")
    def _valor(self, valor: Decimal | None) -> float | None:
        return float(valor) if valor is not None else None


class PaginaLicitacionesOut(ApiModel):
    items: list[LicitacionResumenOut]
    page: int
    page_size: int
    total_records: int
    total_pages: int


class EstadoConteoOut(ApiModel):
    codigo: int
    nombre: str
    total: int
