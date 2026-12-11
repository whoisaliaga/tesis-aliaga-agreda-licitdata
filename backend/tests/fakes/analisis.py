"""Fakes del módulo de análisis Presente."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from licitdata.modules.analisis.domain.models import (
    Analisis,
    ContextoLicitacion,
    TextoDocumento,
)
from licitdata.modules.ia.domain.models import ResultadoIA, UsoIA
from licitdata.modules.ingesta.domain.evidencia import ConsultaFuente


def contexto_licitacion(**cambios) -> ContextoLicitacion:
    base = ContextoLicitacion(
        id=1,
        codigo="TEST-001",
        nombre="Servicios de nube y ciberseguridad",
        descripcion="Provisión de servicios cloud, SOC y mesa de ayuda",
        organismo="Entidad de Prueba",
        estado_codigo=5,
        tipo_codigo="LP",
        fecha_cierre=datetime(2030, 1, 10, 17, 0, tzinfo=UTC),
        fecha_publicacion=datetime(2029, 12, 1, 8, 0, tzinfo=UTC),
        monto_estimado=1_500_000_000,
        moneda_iso="COP",
        url_proceso="https://community.secop.gov.co/",
        id_portafolio="PORT-1",
        updated_at=datetime(2029, 12, 2, tzinfo=UTC),
    )
    return replace(base, **cambios)


class FakeAnalisisRepository:
    def __init__(self, contextos: list[ContextoLicitacion] | None = None) -> None:
        self.contextos = {c.codigo: c for c in contextos or [contexto_licitacion()]}
        self.analisis: dict[int, Analisis] = {}
        self.documentos_datos: list[dict] = []
        self.oferentes_datos: list[dict] = []
        self.servicios_datos: list[dict] = []
        self.textos_extraidos: list[TextoDocumento] = []
        self.faltantes_datos: list[dict] = []
        self.hash = "hash-inicial"
        self._secuencia = 0

    def licitacion(self, codigo: str) -> ContextoLicitacion | None:
        return self.contextos.get(codigo)

    def obtener(self, licitacion_id: int) -> Analisis | None:
        return self.analisis.get(licitacion_id)

    def preparar(self, licitacion_id: int, usuario_id) -> tuple[Analisis, bool]:
        actual = self.analisis.get(licitacion_id)
        if actual is not None and actual.estado not in {"listo", "sin_ia", "error"}:
            estancado = (
                actual.updated_at is not None
                and datetime.now(UTC) - actual.updated_at > timedelta(minutes=10)
            )
            if not estancado:
                return actual, False

        self._secuencia += 1
        ahora = datetime.now(UTC)
        nuevo = Analisis(
            id=actual.id if actual else self._secuencia,
            licitacion_id=licitacion_id,
            codigo="TEST-001",
            nombre="Servicios de nube y ciberseguridad",
            perfil="presente",
            estado="pendiente",
            input_hash=None,
            contexto=None,
            resultado=None,
            resumen=None,
            recomendacion=None,
            confianza=None,
            error=None,
            modelo=None,
            advertencias=None,
            solicitado_por=str(usuario_id),
            created_at=actual.created_at if actual else ahora,
            updated_at=ahora,
            completed_at=None,
            revisado_por=None,
            revisado_en=None,
            notas_revision=None,
        )
        self.analisis[licitacion_id] = nuevo
        return nuevo, True

    def _guardar(self, analisis: Analisis) -> None:
        self.analisis[analisis.licitacion_id] = analisis

    def reclamar_siguiente(self):
        for analisis in self.analisis.values():
            if analisis.estado == "pendiente":
                self._guardar(replace(analisis, estado="recopilando"))
                return analisis.id, analisis.codigo, analisis.solicitado_por
        return None

    def reanudar_interrumpidos(self) -> int:
        cuenta = 0
        for analisis in list(self.analisis.values()):
            if analisis.estado in {"recopilando", "analizando"}:
                self._guardar(replace(analisis, estado="pendiente"))
                cuenta += 1
        return cuenta

    def actualizar_estado(
        self, analisis_id: int, estado: str, error: str | None = None
    ) -> None:
        for analisis in self.analisis.values():
            if analisis.id == analisis_id:
                self._guardar(
                    replace(analisis, estado=estado, error=error, updated_at=datetime.now(UTC))
                )

    def refrescar_latido(self, analisis_id: int) -> None:
        for analisis in self.analisis.values():
            if analisis.id == analisis_id and analisis.estado == "analizando":
                self._guardar(replace(analisis, updated_at=datetime.now(UTC)))

    def guardar_contexto(
        self, analisis_id: int, contexto: dict, input_hash: str
    ) -> None:
        for analisis in self.analisis.values():
            if analisis.id == analisis_id:
                self._guardar(
                    replace(
                        analisis,
                        contexto=contexto,
                        input_hash=input_hash,
                        updated_at=datetime.now(UTC),
                    )
                )

    def guardar_resultado(
        self,
        analisis_id: int,
        resultado: dict,
        resumen: str | None,
        recomendacion: str | None,
        confianza: int | None,
        uso: dict | None = None,
        advertencias: list | None = None,
    ) -> None:
        for analisis in self.analisis.values():
            if analisis.id == analisis_id:
                self._guardar(
                    replace(
                        analisis,
                        estado="listo",
                        resultado=resultado,
                        resumen=resumen,
                        recomendacion=recomendacion,
                        confianza=confianza,
                        error=None,
                        modelo=(uso or {}).get("modelo"),
                        advertencias=advertencias,
                        completed_at=datetime.now(UTC),
                    )
                )

    def marcar_revisado(
        self, analisis_id: int, usuario_id, notas: str | None
    ) -> None:
        for analisis in self.analisis.values():
            if analisis.id == analisis_id:
                self._guardar(
                    replace(
                        analisis,
                        revisado_por=str(usuario_id),
                        revisado_en=datetime.now(UTC),
                        notas_revision=notas,
                    )
                )

    def listar(self, limite: int) -> list[Analisis]:
        return list(self.analisis.values())[:limite]

    def oferentes(self, licitacion_id: int) -> list[dict]:
        return self.oferentes_datos

    def servicios_catalogo(self) -> list[dict]:
        return self.servicios_datos

    def documentos_contexto(self, licitacion_id: int) -> list[dict]:
        return self.documentos_datos

    def faltantes(self, licitacion_id: int) -> list[dict]:
        return self.faltantes_datos

    def textos(self, licitacion_id: int) -> list[TextoDocumento]:
        return self.textos_extraidos

    def hash_insumos(self, licitacion_id: int) -> str:
        return self.hash


class FakeDocumentosService:
    def __init__(self, fallar: bool = False) -> None:
        self.fallar = fallar
        self.sincronizados = 0
        self.descargados = 0
        self.cerrado = False

    def sincronizar(self, codigo: str, traza=None) -> int:
        if self.fallar:
            raise RuntimeError("sin portafolio")
        self.sincronizados += 1
        if traza is not None:
            traza.registrar(
                ConsultaFuente(
                    fuente="SECOP Archivos",
                    dataset="dmgg-8hin",
                    consulta="proceso='CO1.BDOS.1'",
                    filas=1,
                    actualizado_en=datetime(2026, 10, 25, 8, 44, tzinfo=UTC),
                )
            )
        return 1

    def descargar_pendientes(self, codigo: str) -> int:
        self.descargados += 1
        return 1

    def cerrar(self) -> None:
        self.cerrado = True


class FakeOfertasService:
    def __init__(self, fallar: bool = False) -> None:
        self.fallar = fallar
        self.sincronizados = 0
        self.cerrado = False

    def sincronizar_licitacion(self, codigo: str, traza=None) -> int:
        if self.fallar:
            raise RuntimeError("soda no disponible")
        self.sincronizados += 1
        if traza is not None:
            traza.registrar(
                ConsultaFuente(
                    fuente="SECOP II - Proponentes",
                    dataset="hgi6-6wh3",
                    consulta="id_procedimiento IN (1)",
                    filas=2,
                )
            )
        return 2

    def cerrar(self) -> None:
        self.cerrado = True


class FakeExtractor:
    def __init__(self, fallar: bool = False) -> None:
        self.fallar = fallar
        self.ejecutado = False

    def extraer_pendientes(self, licitacion_id: int, latido=None) -> dict:
        if self.fallar:
            raise RuntimeError("pdf corrupto")
        self.ejecutado = True
        return {"extraidos": 1, "errores": 0}


class FakeAnalizador:
    def __init__(self, disponible: bool = False) -> None:
        self._disponible = disponible
        self.contexto: dict | None = None

    def disponible(self) -> bool:
        return self._disponible

    def analizar(self, contexto: dict) -> ResultadoIA:
        self.contexto = contexto
        return ResultadoIA(
            datos={
                "resumenEjecutivo": "Proceso viable con aliado de SOC.",
                "recomendacion": {"decision": "participar", "confianza": 72},
            },
            uso=UsoIA(modelo="fake", prompt_version="test"),
        )


def usuario_id():
    return uuid4()


class FakeRevisiones:
    def __init__(self) -> None:
        self.filas: list[dict] = []

    def agregar(self, licitacion_id, usuario_id, acuerdo, decision_ia, notas) -> None:
        self.filas.append(
            {"licitacion_id": licitacion_id, "acuerdo": acuerdo, "notas": notas}
        )

    def licitacion_id(self, codigo: str) -> int | None:
        return 1

    def listar(self, licitacion_id: int) -> list[dict]:
        return []
