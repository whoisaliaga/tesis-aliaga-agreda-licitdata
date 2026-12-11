"""Orquestación del análisis Presente."""
import logging
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from licitdata.modules.documentos.application.service import DocumentosService
from licitdata.modules.ingesta.domain.catalogos_secop import tokens
from licitdata.modules.ingesta.domain.evidencia import TrazaRecopilacion
from licitdata.modules.ofertas.application.service import OfertasService
from licitdata.shared.errors import NotFoundError
from licitdata.shared.metrics import (
    ANALISIS_DURACION,
    ANALISIS_RESULTADOS,
    ANALISIS_SIN_IA,
)

from ..domain.models import Analisis, ContextoLicitacion
from .extractor import ExtractorTextos
from .ports import AnalisisRepository, AnalizadorIA, IANoConfigurada

logger = logging.getLogger("licitdata.analisis")
_BOGOTA = ZoneInfo("America/Bogota")
_ESTADOS_EN_CURSO = {"recopilando", "analizando"}
# Ventana de estancamiento: debe ser MAYOR que el timeout de la llamada a la
# IA (60 s), para que un análisis en curso no se reclame mientras la IA
# todavía está trabajando. Debe coincidir con el intervalo de reclamo en
# PostgresAnalisisRepository.
PLAZO_ESTANCADO = timedelta(minutes=5)
# Cada cuánto se refresca `updated_at` mientras la IA responde.
INTERVALO_LATIDO_S = 30.0
_MENSAJE_SIN_IA = (
    "La IA no está configurada. Define la API key en Administración → Configuración IA."
)


def _en_curso_vigente(analisis: Analisis) -> bool:
    """En curso y con actividad reciente; si no, se considera estancado y se reclama."""
    if analisis.estado not in _ESTADOS_EN_CURSO:
        return False
    if analisis.updated_at is None:
        return True
    return datetime.now(UTC) - analisis.updated_at < PLAZO_ESTANCADO


class AnalisisService:
    def __init__(
        self,
        repository: AnalisisRepository,
        documentos: DocumentosService,
        ofertas: OfertasService,
        extractor: ExtractorTextos,
        analizador: AnalizadorIA,
        *,
        intervalo_latido_s: float = INTERVALO_LATIDO_S,
    ) -> None:
        self._repo = repository
        self._documentos = documentos
        self._ofertas = ofertas
        self._extractor = extractor
        self._analizador = analizador
        self._intervalo_latido = intervalo_latido_s

    def iniciar(self, codigo: str, usuario_id) -> tuple[Analisis, bool]:
        licitacion = self._licitacion(codigo)
        actual = self._repo.obtener(licitacion.id)

        if actual is not None:
            if _en_curso_vigente(actual):
                return self._con_estado(actual, licitacion), False
            if actual.estado in {"listo", "sin_ia", "error"}:
                return self._con_estado(actual, licitacion), False

        preparado, reclamado = self._repo.preparar(licitacion.id, usuario_id)
        return self._con_estado(preparado, licitacion), reclamado

    def regenerar(self, codigo: str, usuario_id) -> tuple[Analisis, bool]:
        licitacion = self._licitacion(codigo)
        actual = self._repo.obtener(licitacion.id)
        if actual is not None and _en_curso_vigente(actual):
            return self._con_estado(actual, licitacion), False

        preparado, reclamado = self._repo.preparar(licitacion.id, usuario_id)
        return self._con_estado(preparado, licitacion), reclamado

    def obtener(self, codigo: str) -> Analisis:
        licitacion = self._licitacion(codigo)
        analisis = self._repo.obtener(licitacion.id)
        if analisis is None:
            raise NotFoundError("No existe análisis para esta licitación")
        return self._con_estado(analisis, licitacion)

    def verificar_licitacion(self, codigo: str) -> ContextoLicitacion:
        """Comprueba que la licitación existe sin tocar el análisis.

        La validación previa a consumir cupo debe fallar solo si la
        licitación no existe: si el análisis todavía no se ha creado, la
        operación lo genera.
        """
        return self._licitacion(codigo)

    def listar(self, limite: int = 20) -> list[Analisis]:
        return self._repo.listar(limite)

    def revisar(self, codigo: str, usuario_id, notas: str | None) -> Analisis:
        licitacion = self._licitacion(codigo)
        analisis = self._repo.obtener(licitacion.id)
        if analisis is None:
            raise NotFoundError("No existe análisis para esta licitación")
        self._repo.marcar_revisado(analisis.id, usuario_id, notas)
        actualizado = self._repo.obtener(licitacion.id)
        if actualizado is None:
            raise NotFoundError("No existe análisis para esta licitación")
        return self._con_estado(actualizado, licitacion)

    def ejecutar(self, analisis_id: int, codigo: str, usuario_id) -> None:
        licitacion = self._repo.licitacion(codigo)
        if licitacion is None:
            self._repo.actualizar_estado(analisis_id, "error", "Licitación no encontrada")
            return

        self._repo.actualizar_estado(analisis_id, "recopilando")
        incidencias: list[str] = []
        traza = TrazaRecopilacion()

        try:
            antes = len(traza)
            try:
                self._documentos.sincronizar(codigo, traza)
            except Exception as exc:
                logger.exception("No se pudieron recopilar documentos")
                incidencias.append(f"Documentos: {exc}")
                if len(traza) == antes:
                    traza.error(
                        "SECOP Archivos", "", f"proceso={codigo}", str(exc)
                    )

            try:
                self._documentos.descargar_pendientes(codigo)
            except Exception as exc:
                logger.exception("No se pudieron descargar documentos")
                incidencias.append(f"Descarga: {exc}")
                traza.error(
                    "SECOP Archivos", "", f"proceso={codigo}", f"Descarga: {exc}"
                )

            antes = len(traza)
            try:
                self._ofertas.sincronizar_licitacion(codigo, traza)
            except Exception as exc:
                logger.exception("No se pudieron recopilar oferentes")
                incidencias.append(f"Oferentes: {exc}")
                if len(traza) == antes:
                    traza.error(
                        "SECOP II - Proponentes",
                        "hgi6-6wh3",
                        f"id_procedimiento='{codigo}'",
                        str(exc),
                    )

            try:
                self._extractor.extraer_pendientes(
                    licitacion.id,
                    latido=lambda: self._repo.actualizar_estado(
                        analisis_id, "recopilando"
                    ),
                )
            except Exception as exc:
                logger.exception("No se pudo extraer el texto de los documentos")
                incidencias.append(f"Texto: {exc}")

            contexto = self._contexto(licitacion, incidencias, traza)
            self._repo.guardar_contexto(
                analisis_id, contexto, self._repo.hash_insumos(licitacion.id)
            )

            if not self._analizador.disponible():
                self._repo.actualizar_estado(
                    analisis_id, "sin_ia", error=_MENSAJE_SIN_IA
                )
                return

            self._repo.actualizar_estado(analisis_id, "analizando")
            with self._latido(analisis_id):
                resultado_ia = self._analizador.analizar(
                    self._contexto_ia(licitacion.id, contexto)
                )
            resultado = resultado_ia.datos
            recomendacion = resultado.get("recomendacion") or {}
            resumen = resultado.get("resumenEjecutivo") or resultado.get("resumen_ejecutivo")
            uso = resultado_ia.uso
            self._repo.guardar_resultado(
                analisis_id,
                resultado,
                resumen,
                recomendacion.get("decision"),
                recomendacion.get("confianza"),
                uso={
                    "modelo": uso.modelo,
                    "prompt_version": uso.prompt_version,
                    "tokens_entrada": uso.tokens_entrada,
                    "tokens_salida": uso.tokens_salida,
                    "latencia_ms": uso.latencia_ms,
                },
                advertencias=resultado_ia.advertencias,
            )
        except IANoConfigurada as exc:
            self._repo.actualizar_estado(analisis_id, "sin_ia", error=str(exc))
        except Exception as exc:
            logger.exception("Análisis %s falló", analisis_id)
            self._repo.actualizar_estado(analisis_id, "error", error=str(exc)[:1000])
        finally:
            self._documentos.cerrar()
            self._ofertas.cerrar()

    def procesar_siguiente(self) -> bool:
        """Ejecuta el siguiente análisis en cola; False si no hay ninguno."""
        reclamado = self._repo.reclamar_siguiente()
        if reclamado is None:
            return False
        inicio = time.perf_counter()
        analisis_id, codigo, usuario_id = reclamado
        try:
            self.ejecutar(analisis_id, codigo, usuario_id)
        except Exception as exc:  # noqa: BLE001 - un fallo no debe tumbar al worker
            logger.exception("El análisis %s falló", analisis_id)
            self._repo.actualizar_estado(analisis_id, "error", str(exc)[:500])
        finally:
            self._registrar_resultado(analisis_id, inicio)
        return True

    def _registrar_resultado(self, analisis_id: int, inicio: float) -> None:
        """Publica el resultado del análisis en las métricas del proceso."""
        ANALISIS_DURACION.observe(time.perf_counter() - inicio)
        estado = self._repo.obtener(analisis_id)
        resultado = estado.estado if estado is not None else "error"
        ANALISIS_RESULTADOS.labels(resultado).inc()
        if resultado == "sin_ia":
            ANALISIS_SIN_IA.inc()

    def reanudar_interrumpidos(self) -> int:
        return self._repo.reanudar_interrumpidos()

    def cerrar(self) -> None:
        self._documentos.cerrar()
        self._ofertas.cerrar()

    # ── Internos ─────────────────────────────────────────────────────────────

    @contextmanager
    def _latido(self, analisis_id: int) -> Iterator[None]:
        """Mantiene vivo el análisis mientras la IA responde.

        Sin este refresco, `updated_at` quedaba congelado durante toda la
        llamada y otro worker podía reclamar el análisis (y pagar una segunda
        llamada a la IA) mientras el primero seguía trabajando.
        """
        parar = threading.Event()

        def refrescar() -> None:
            while not parar.wait(self._intervalo_latido):
                try:
                    # Solo refresca `updated_at` si el análisis sigue en
                    # curso: un latido tardío no puede devolverlo a
                    # 'analizando' después del estado final.
                    self._repo.refrescar_latido(analisis_id)
                except Exception:  # noqa: BLE001 - el latido no debe tumbar el análisis
                    logger.exception("No se pudo refrescar el estado del análisis")

        hilo = threading.Thread(
            target=refrescar, name=f"latido-analisis-{analisis_id}", daemon=True
        )
        hilo.start()
        try:
            yield
        finally:
            parar.set()
            hilo.join(timeout=1.0)

    def _licitacion(self, codigo: str) -> ContextoLicitacion:
        licitacion = self._repo.licitacion(codigo)
        if licitacion is None:
            raise NotFoundError("Licitación no encontrada")
        return licitacion

    def _con_estado(self, analisis: Analisis, licitacion: ContextoLicitacion) -> Analisis:
        if not analisis.input_hash:
            return analisis
        actual = self._repo.hash_insumos(licitacion.id)
        return replace(analisis, desactualizado=actual != analisis.input_hash)

    def _contexto(
        self,
        licitacion: ContextoLicitacion,
        incidencias: list[str],
        traza: TrazaRecopilacion | None = None,
    ) -> dict:
        documentos = self._repo.documentos_contexto(licitacion.id)
        oferentes = self._repo.oferentes(licitacion.id)
        textos = self._repo.textos(licitacion.id)
        faltantes = [
            f"{fila['nombre']}: {fila['texto_error'] or fila['texto_metodo'] or 'sin texto'}"
            for fila in self._repo.faltantes(licitacion.id)
        ]
        faltantes.extend(incidencias)

        if not documentos:
            faltantes.append("No hay documentos indexados para este proceso.")
        if not oferentes:
            faltantes.append("No hay oferentes registrados.")
        if documentos and not any(documento.get("caracteres") for documento in documentos):
            faltantes.append("Ningún documento tiene texto extraído.")
        if licitacion.fecha_cierre is None:
            faltantes.append("El proceso no tiene fecha de cierre.")

        texto_total = " ".join(
            [
                licitacion.nombre,
                licitacion.descripcion or "",
                *[texto.texto for texto in textos],
            ]
        )
        palabras_texto = tokens(texto_total)
        coincidencias = self._coincidencias_catalogo(palabras_texto)

        dias_cierre = None
        if licitacion.fecha_cierre is not None:
            cierre = licitacion.fecha_cierre.astimezone(_BOGOTA).date()
            hoy = datetime.now(_BOGOTA).date()
            dias_cierre = (cierre - hoy).days

        return {
            "licitacion": {
                "codigo": licitacion.codigo,
                "nombre": licitacion.nombre,
                "organismo": licitacion.organismo,
                "estadoCodigo": licitacion.estado_codigo,
                "fechaCierre": licitacion.fecha_cierre.isoformat()
                if licitacion.fecha_cierre
                else None,
                "diasCierre": dias_cierre,
                "montoEstimado": float(licitacion.monto_estimado)
                if isinstance(licitacion.monto_estimado, (int, float, Decimal))
                else None,
                "moneda": licitacion.moneda_iso,
                "urlProceso": licitacion.url_proceso,
            },
            "documentos": [
                {
                    "id": fila["id"],
                    "nombre": fila["nombre"],
                    "estado": fila["estado"],
                    "metodo": fila["texto_metodo"],
                    "paginas": fila["texto_paginas"],
                    "caracteres": fila["caracteres"],
                    "error": fila["texto_error"],
                }
                for fila in documentos
            ],
            "oferentes": oferentes,
            "catalogo": coincidencias,
            "faltantes": faltantes,
            "recopilacion": traza.como_dict() if traza is not None else [],
            "totales": {
                "documentos": len(documentos),
                "conTexto": sum(1 for fila in documentos if fila.get("caracteres")),
                "oferentes": len(oferentes),
                "caracteresTexto": sum(len(texto.texto) for texto in textos),
            },
            "generadoEn": datetime.now(UTC).isoformat(),
        }

    def _contexto_ia(self, licitacion_id: int, contexto: dict) -> dict:
        """Contexto completo para la IA: `contexto` persistido + textos extraídos."""
        textos = self._repo.textos(licitacion_id)
        datos = {
            clave: valor
            for clave, valor in contexto.items()
            if clave != "recopilacion"
        }
        return {
            **datos,
            "catalogoServicios": self._repo.servicios_catalogo(),
            "textos": [
                {
                    "documento": texto.nombre,
                    "paginas": texto.paginas,
                    "metodo": texto.metodo,
                    "texto": texto.texto,
                }
                for texto in textos
            ],
        }

    def _coincidencias_catalogo(self, palabras_texto: set[str]) -> list[dict]:
        coincidencias: list[dict] = []
        for servicio in self._repo.servicios_catalogo():
            terminos = []
            for palabra in servicio["palabras_clave"] or []:
                palabra_tokens = tokens(palabra)
                if palabra_tokens and palabra_tokens <= palabras_texto:
                    terminos.append(palabra)
            if len(terminos) >= 2:
                coincidencias.append(
                    {
                        "servicioId": servicio["id"],
                        "linea": servicio["linea"],
                        "nombre": servicio["nombre"],
                        "puntaje": len(terminos),
                        "terminos": terminos[:8],
                    }
                )
        coincidencias.sort(key=lambda item: item["puntaje"], reverse=True)
        return coincidencias[:10]
