"""Licitaciones en memoria para contrato HTTP."""
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from licitdata.modules.licitaciones.domain.models import (
    EstadoConteo,
    FiltrosLicitacion,
    LicitacionDetalle,
    LicitacionResumen,
)


def _resumen(codigo: str, nombre: str, estado: int, seguida: bool = False) -> LicitacionResumen:
    return LicitacionResumen(
        id=1 if codigo == "TEST-001" else 2,
        codigo_externo=codigo,
        nombre=nombre,
        organismo="ALCALDIA DE PRUEBA",
        estado_codigo=estado,
        estado_nombre="Presentación de oferta" if estado == 101 else "Adjudicado",
        estado_procedimiento="Publicado",
        tipo_codigo="LIC-PUB",
        fecha_publicacion=datetime(2026, 1, 1, tzinfo=UTC),
        fecha_cierre=datetime(2026, 2, 1, tzinfo=UTC),
        fecha_ultima_publicacion=datetime(2026, 1, 10, tzinfo=UTC),
        monto_estimado=Decimal("1000000.00"),
        moneda_iso="COP",
        oferentes_count=3,
        respuestas_count=5,
        proveedores_unicos_count=3,
        manifestaciones_count=0,
        visualizaciones=10,
        numero_lotes=1,
        duracion=12,
        unidad_duracion="mes",
        adjudicado=estado == 105,
        justificacion_modalidad=None,
        nombre_adjudicador=None,
        abierta=estado not in (105, 106),
        participamos=False,
        seguida=seguida,
    )


class FakeLicitacionesRepository:
    def __init__(self) -> None:
        self.seguidas: set[str] = set()
        self.estadisticas_llamadas: list[tuple[int | None, bool | None]] = []
        self.ultimos_filtros: FiltrosLicitacion | None = None

    def _items(self) -> list[LicitacionResumen]:
        return [
            _resumen("TEST-001", "Servicios de nube", 101, "TEST-001" in self.seguidas),
            _resumen("TEST-002", "Compra de equipos", 105, "TEST-002" in self.seguidas),
        ]

    def listar(
        self, filtros: FiltrosLicitacion, usuario_id: UUID
    ) -> tuple[list[LicitacionResumen], int]:
        self.ultimos_filtros = filtros
        items = self._items()
        if filtros.solo_seguidas:
            items = [item for item in items if item.seguida]
        if filtros.solo_abiertas:
            items = [item for item in items if item.abierta]
        if filtros.solo_participadas:
            items = [item for item in items if item.participamos]
        return items, len(items)

    def exportar(
        self, filtros: FiltrosLicitacion, usuario_id: UUID, limite: int = 10000
    ) -> list[LicitacionResumen]:
        self.ultimos_filtros = filtros
        return self._items()[:limite]

    def obtener(self, codigo: str, usuario_id: UUID) -> LicitacionDetalle | None:
        if codigo != "TEST-001":
            return None
        base = _resumen(codigo, "Servicios de nube", 101, codigo in self.seguidas)
        return LicitacionDetalle(
            id=base.id,
            codigo_externo=base.codigo_externo,
            nombre=base.nombre,
            descripcion="Servicios de nube",
            organismo=base.organismo,
            nit_entidad="900123",
            estado_codigo=base.estado_codigo,
            estado_nombre=base.estado_nombre,
            estado_procedimiento=base.estado_procedimiento,
            tipo_codigo=base.tipo_codigo,
            moneda_iso=base.moneda_iso,
            monto_estimado=base.monto_estimado,
            fecha_publicacion=base.fecha_publicacion,
            fecha_cierre=base.fecha_cierre,
            fecha_ultima_publicacion=base.fecha_ultima_publicacion,
            fecha_adjudicacion=None,
            departamento_codigo="05",
            departamento_nombre="Antioquia",
            ciudad="Medellín",
            url_proceso="https://example.test",
            id_portafolio="CO1.BDOS.1",
            referencia_proceso="REF-1",
            codigo_unspsc="81111500",
            nombre_proveedor_adjudicado=None,
            nit_proveedor_adjudicado=None,
            valor_adjudicado=None,
            fase="Presentación de oferta",
            tipo_contrato="Servicios",
            oferentes_count=base.oferentes_count,
            respuestas_count=base.respuestas_count,
            proveedores_unicos_count=base.proveedores_unicos_count,
            manifestaciones_count=base.manifestaciones_count,
            visualizaciones=base.visualizaciones,
            numero_lotes=base.numero_lotes,
            duracion=base.duracion,
            unidad_duracion=base.unidad_duracion,
            adjudicado=base.adjudicado,
            justificacion_modalidad=base.justificacion_modalidad,
            nombre_adjudicador=base.nombre_adjudicador,
            area_codigos=[1],
            abierta=base.abierta,
            participamos=base.participamos,
            seguida=base.seguida,
        )

    def seguir(self, usuario_id: UUID, codigo: str) -> bool:
        if codigo != "TEST-001":
            return False
        self.seguidas.add(codigo)
        return True

    def dejar_de_seguir(self, usuario_id: UUID, codigo: str) -> bool:
        if codigo != "TEST-001":
            return False
        self.seguidas.discard(codigo)
        return True

    def estadisticas(
        self, area: int | None, sin_clasificar: bool | None
    ) -> list[EstadoConteo]:
        self.estadisticas_llamadas.append((area, sin_clasificar))
        return [
            EstadoConteo(codigo=101, nombre="Presentación de oferta", total=1),
            EstadoConteo(codigo=105, nombre="Adjudicado", total=1),
        ]
