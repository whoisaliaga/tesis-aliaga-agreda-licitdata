"""Dobles de prueba de ingesta."""
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal

from licitdata.modules.ingesta.domain.errors import SincronizacionEnCurso
from licitdata.modules.ingesta.domain.models import Proceso, ResultadoSincronizacion


def proceso(codigo: str = "TEST-ING-1", nombre: str = "Servicios de nube") -> Proceso:
    return Proceso(
        codigo_externo=codigo,
        nombre=nombre,
        descripcion="Servicios en la nube para la entidad",
        organismo="ALCALDIA DE PRUEBA",
        nit_entidad="900123",
        estado_codigo=101,
        tipo_codigo="LIC-PUB",
        moneda_iso="COP",
        monto_estimado=Decimal("1000.00"),
        fecha_publicacion=datetime(2026, 1, 1, tzinfo=UTC),
        fecha_cierre=None,
        fecha_adjudicacion=None,
        departamento_codigo="05",
        ciudad="Medellín",
        url_proceso="https://example.test",
        id_portafolio="CO1.BDOS.1",
        referencia_proceso="REF-1",
        codigo_unspsc=None,
        nombre_proveedor_adjudicado=None,
        nit_proveedor_adjudicado=None,
        valor_adjudicado=None,
        fase=None,
        tipo_contrato=None,
        adjudicado=False,
        estado_procedimiento="Publicado",
        manifestaciones_count=0,
        respuestas_count=4,
        proveedores_unicos_count=3,
        visualizaciones=0,
        fecha_ultima_publicacion=datetime(2026, 1, 10, tzinfo=UTC),
        numero_lotes=1,
        duracion=12,
        unidad_duracion="mes",
        justificacion_modalidad=None,
        nombre_adjudicador=None,
        area_codigos=[1],
        datos_origen={"id_del_proceso": codigo},
    )


class FakeFuente:
    def __init__(self, paginas: list[list[dict]] | None = None) -> None:
        self.paginas = paginas or []

    def iterar(self, desde: date, hasta: date, limite: int | None = None):
        entregadas = 0
        for pagina in self.paginas:
            if limite is not None:
                restantes = limite - entregadas
                if restantes <= 0:
                    return
                pagina = pagina[:restantes]
            entregadas += len(pagina)
            yield pagina

    def iterar_actualizados(self, desde: date, hasta: date, limite: int | None = None):
        yield from self.iterar(desde, hasta, limite)

    def iterar_abiertos(self, limite: int | None = None):
        return
        yield  # pragma: no cover


class FakeIngestaRepository:
    def __init__(self) -> None:
        self.en_curso = False
        self.sincronizaciones: dict[int, ResultadoSincronizacion] = {}
        self.procesos: dict[str, Proceso] = {}
        self.upsert_llamadas = 0
        self.upserts_por_codigo: dict[str, int] = {}
        self.participacion: set[str] = set()
        self.retenidas = 0
        self.departamentos = {"antioquia": "05"}
        self.areas = [(1, ["nube", "cloud"]), (2, ["seguridad"])]

    def iniciar(self, desde: date, hasta: date) -> ResultadoSincronizacion:
        if self.en_curso:
            raise SincronizacionEnCurso("Ya hay una sincronización en curso")
        self.en_curso = True
        sync_id = self._siguiente_id()
        resultado = ResultadoSincronizacion(
            id=sync_id,
            estado="en_curso",
            inicio=datetime.now(UTC),
            fin=None,
            ventana_desde=desde,
            ventana_hasta=hasta,
            filas_leidas=0,
            filas_insertadas=0,
            filas_actualizadas=0,
            errores=0,
            mensaje=None,
        )
        self.sincronizaciones[sync_id] = resultado
        return resultado

    def encolar(self, desde: date, hasta: date) -> ResultadoSincronizacion:
        for sync in list(self.sincronizaciones.values()):
            if sync.estado == "pendiente":
                self.sincronizaciones[sync.id] = replace(
                    sync,
                    estado="error",
                    fin=datetime.now(UTC),
                    mensaje="Reemplazada por una sincronización más reciente",
                )
        sync_id = self._siguiente_id()
        resultado = ResultadoSincronizacion(
            id=sync_id,
            estado="pendiente",
            inicio=datetime.now(UTC),
            fin=None,
            ventana_desde=desde,
            ventana_hasta=hasta,
            filas_leidas=0,
            filas_insertadas=0,
            filas_actualizadas=0,
            errores=0,
            mensaje=None,
        )
        self.sincronizaciones[sync_id] = resultado
        return resultado

    def reclamar_pendiente(self):
        pendientes = sorted(
            (s for s in self.sincronizaciones.values() if s.estado == "pendiente"),
            key=lambda item: item.id,
        )
        if not pendientes:
            return None
        pendiente = pendientes[0]
        self.sincronizaciones[pendiente.id] = replace(pendiente, estado="en_curso")
        return pendiente.id, pendiente.ventana_desde, pendiente.ventana_hasta

    def _siguiente_id(self) -> int:
        return max(self.sincronizaciones, default=0) + 1

    def finalizar(self, sync_id, *, estado, leidas, insertadas, actualizadas, errores, mensaje=None):
        actual = self.sincronizaciones[sync_id]
        self.sincronizaciones[sync_id] = ResultadoSincronizacion(
            id=actual.id,
            estado=estado,
            inicio=actual.inicio,
            fin=datetime.now(UTC),
            ventana_desde=actual.ventana_desde,
            ventana_hasta=actual.ventana_hasta,
            filas_leidas=leidas,
            filas_insertadas=insertadas,
            filas_actualizadas=actualizadas,
            errores=errores,
            mensaje=mensaje,
        )
        self.en_curso = False

    def marcar_participacion(self, codigos: list[str]) -> int:
        nuevas = [
            codigo
            for codigo in codigos
            if codigo in self.procesos and codigo not in self.participacion
        ]
        self.participacion.update(nuevas)
        return len(nuevas)

    def retener_cerradas(self, meses: int = 24, hard: bool = False) -> int:
        return 0

    def upsert(self, procesos):
        self.upsert_llamadas += 1
        insertadas = 0
        for proceso_ in procesos:
            if proceso_.codigo_externo not in self.procesos:
                insertadas += 1
            self.upserts_por_codigo[proceso_.codigo_externo] = (
                self.upserts_por_codigo.get(proceso_.codigo_externo, 0) + 1
            )
            self.procesos[proceso_.codigo_externo] = proceso_
        return insertadas, len(procesos) - insertadas

    def listar(self, offset, limit):
        ordenados = sorted(
            self.sincronizaciones.values(), key=lambda item: item.id, reverse=True
        )
        return ordenados[offset : offset + limit], len(ordenados)

    def obtener(self, sync_id):
        return self.sincronizaciones.get(sync_id)

    def cargar_departamentos(self):
        return self.departamentos

    def cargar_areas(self):
        return self.areas
