"""Modelo de lectura de licitaciones."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class EstadoConteo:
    codigo: int
    nombre: str
    total: int


@dataclass(frozen=True, slots=True)
class LicitacionResumen:
    id: int
    codigo_externo: str
    nombre: str
    organismo: str | None
    estado_codigo: int
    estado_nombre: str
    estado_procedimiento: str | None
    tipo_codigo: str
    fecha_publicacion: datetime | None
    fecha_cierre: datetime | None
    fecha_ultima_publicacion: datetime | None
    monto_estimado: Decimal | None
    moneda_iso: str | None
    oferentes_count: int
    respuestas_count: int
    proveedores_unicos_count: int
    manifestaciones_count: int
    visualizaciones: int
    numero_lotes: int | None
    duracion: int | None
    unidad_duracion: str | None
    adjudicado: bool | None
    justificacion_modalidad: str | None
    nombre_adjudicador: str | None
    abierta: bool
    participamos: bool
    seguida: bool


@dataclass(frozen=True, slots=True)
class LicitacionDetalle:
    id: int
    codigo_externo: str
    nombre: str
    descripcion: str | None
    organismo: str | None
    nit_entidad: str | None
    estado_codigo: int
    estado_nombre: str
    estado_procedimiento: str | None
    tipo_codigo: str
    moneda_iso: str | None
    monto_estimado: Decimal | None
    fecha_publicacion: datetime | None
    fecha_cierre: datetime | None
    fecha_ultima_publicacion: datetime | None
    fecha_adjudicacion: datetime | None
    departamento_codigo: str | None
    departamento_nombre: str | None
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
    oferentes_count: int
    respuestas_count: int
    proveedores_unicos_count: int
    manifestaciones_count: int
    visualizaciones: int
    numero_lotes: int | None
    duracion: int | None
    unidad_duracion: str | None
    adjudicado: bool | None
    justificacion_modalidad: str | None
    nombre_adjudicador: str | None
    area_codigos: list[int]
    abierta: bool
    participamos: bool
    seguida: bool


@dataclass(frozen=True, slots=True)
class PaginaLicitaciones:
    items: list[LicitacionResumen]
    page: int
    page_size: int
    total_records: int

    @property
    def total_pages(self) -> int:
        if self.total_records == 0:
            return 0
        return (self.total_records + self.page_size - 1) // self.page_size


@dataclass(frozen=True, slots=True)
class FiltrosLicitacion:
    page: int = 1
    page_size: int = 20
    search: str | None = None
    estados: tuple[int, ...] = ()
    tipo: str | None = None
    organismo: str | None = None
    fecha_desde: date | None = None
    fecha_hasta: date | None = None
    area: int | None = None
    sin_clasificar: bool | None = None
    monto_desde: Decimal | None = None
    monto_hasta: Decimal | None = None
    departamento: str | None = None
    ciudad: str | None = None
    con_fecha_cierre: bool | None = None
    oferentes_desde: int | None = None
    oferentes_hasta: int | None = None
    sort_by: str = "fecha_publicacion"
    sort_dir: str = "desc"
    solo_seguidas: bool = False
    solo_abiertas: bool = False
    solo_en_curso: bool = False
    solo_participadas: bool = False
    respuestas_desde: int | None = None
    respuestas_hasta: int | None = None
