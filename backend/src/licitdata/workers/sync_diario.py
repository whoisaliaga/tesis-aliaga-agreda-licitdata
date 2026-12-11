"""Worker de sincronización diaria de SECOP."""
import argparse
import logging
import time
from datetime import UTC, date, datetime, timedelta

from licitdata.modules.auditoria.application.service import AuditoriaService
from licitdata.modules.auditoria.infrastructure.repository import PostgresAuditoriaRepository
from licitdata.modules.documentos.application.service import DocumentosService
from licitdata.modules.documentos.infrastructure.archivos import SecopArchivosClient
from licitdata.modules.documentos.infrastructure.repository import PostgresDocumentosRepository
from licitdata.modules.identidad.domain.errors import ReglaNegocio
from licitdata.modules.identidad.infrastructure.repository import PostgresIdentidadRepository
from licitdata.modules.ingesta.application.service import IngestaService
from licitdata.modules.ingesta.domain.errors import SincronizacionEnCurso
from licitdata.modules.ingesta.infrastructure.repository import PostgresIngestaRepository
from licitdata.modules.ingesta.infrastructure.soda import SodaClient, cerrar_clientes
from licitdata.modules.notificaciones.application.service import NotificacionesService
from licitdata.modules.notificaciones.infrastructure.repository import (
    PostgresNotificacionesRepository,
)
from licitdata.modules.ofertas.application.service import OfertasService
from licitdata.modules.ofertas.infrastructure.repository import PostgresOfertasRepository
from licitdata.modules.ofertas.infrastructure.soda import SodaOfertas
from licitdata.modules.vigilancia.infrastructure.composicion import (
    crear_servicio as crear_vigilancia,
)
from licitdata.shared.config import get_settings, validar_configuracion
from licitdata.shared.db import close_pool, get_pool
from licitdata.shared.logging import configure_logging
from licitdata.shared.metrics import (
    SINCRONIZACION_DURACION,
    SINCRONIZACION_FILAS,
    SINCRONIZACION_RESULTADOS,
    VIGILANCIA_ALERTAS,
    VIGILANCIA_DECISIONES,
    VIGILANCIA_POSPUESTAS,
    iniciar_servidor_métricas,
)
from licitdata.shared.storage import get_almacenamiento

logger = logging.getLogger("licitdata.worker.sync")

# Cada cuánto el worker mira si hay una sincronización encolada.
_INTERVALO_SONDA = 60


def ejecutar_una_vez() -> None:
    settings = get_settings()
    hasta = date.today()
    desde = hasta - timedelta(days=settings.sync_dias_atras)

    fuente = SodaClient(
        settings.secop_base_url,
        app_token=settings.secop_app_token,
        page_size=settings.soda_page_size,
        timeout=settings.soda_timeout,
    )
    try:
        servicio = IngestaService(
            fuente,
            PostgresIngestaRepository(get_pool()),
            fuente_proponentes=fuente,
            nits_empresa=settings.nits_empresa,
            retencion_meses=settings.retencion_meses,
        )
        inicio = time.perf_counter()
        resultado = servicio.sincronizar(desde, hasta)
        SINCRONIZACION_DURACION.observe(time.perf_counter() - inicio)
        SINCRONIZACION_RESULTADOS.labels(resultado.estado).inc()
        SINCRONIZACION_FILAS.labels("leidas").inc(resultado.filas_leidas)
        SINCRONIZACION_FILAS.labels("insertadas").inc(resultado.filas_insertadas)
        SINCRONIZACION_FILAS.labels("actualizadas").inc(resultado.filas_actualizadas)
        SINCRONIZACION_FILAS.labels("errores").inc(resultado.errores)
        logger.info(
            "Sincronización %s: leídas=%s insertadas=%s actualizadas=%s errores=%s",
            resultado.id,
            resultado.filas_leidas,
            resultado.filas_insertadas,
            resultado.filas_actualizadas,
            resultado.errores,
        )
        ofertas = OfertasService(
            SodaOfertas(fuente), PostgresOfertasRepository(get_pool())
        )
        logger.info("Oferentes sincronizados: %s", ofertas.sincronizar_alcance())
        notificaciones = NotificacionesService(
            PostgresNotificacionesRepository(get_pool())
        )
        logger.info("Alertas de cierre creadas: %s", notificaciones.generar_alertas())

        documentos = DocumentosService(
            SecopArchivosClient(fuente),
            PostgresDocumentosRepository(get_pool()),
            get_almacenamiento(),
            max_mb=settings.documento_max_mb,
            max_descarga=settings.documentos_max_descarga,
        )
        resumen = documentos.sincronizar_abiertas()
        logger.info(
            "Documentos indexados: revisados=%s procesos=%s archivos=%s errores=%s",
            resumen["revisados"],
            resumen["procesos"],
            resumen["archivos"],
            resumen["errores"],
        )
    except SincronizacionEnCurso:
        logger.warning("Ya hay una sincronización en curso; se omite este ciclo")
    except ReglaNegocio as exc:
        logger.error("Ventana inválida: %s", exc)
    finally:
        fuente.close()


def ejecutar_pendiente(repo=None, servicio: IngestaService | None = None) -> bool:
    """Reclama y ejecuta la sincronización encolada, si hay alguna.

    Devuelve True cuando hubo una sincronización que ejecutar. El repositorio
    y el servicio se pueden inyectar para probar el camino sin base de datos.
    """
    settings = get_settings()
    repo = repo or PostgresIngestaRepository(get_pool())
    reclamada = repo.reclamar_pendiente()
    if reclamada is None:
        return False
    sync_id, desde, hasta = reclamada
    logger.info("Sincronización %s reclamada de la cola", sync_id)

    if servicio is None:
        fuente = SodaClient(
            settings.secop_base_url,
            app_token=settings.secop_app_token,
            page_size=settings.soda_page_size,
            timeout=settings.soda_timeout,
        )
        servicio = IngestaService(
            fuente,
            repo,
            fuente_proponentes=fuente,
            nits_empresa=settings.nits_empresa,
            retencion_meses=settings.retencion_meses,
        )
    try:
        inicio = time.perf_counter()
        resultado = servicio.ejecutar(sync_id, desde, hasta)
        SINCRONIZACION_DURACION.observe(time.perf_counter() - inicio)
        SINCRONIZACION_RESULTADOS.labels(resultado.estado).inc()
        SINCRONIZACION_FILAS.labels("leidas").inc(resultado.filas_leidas)
        SINCRONIZACION_FILAS.labels("insertadas").inc(resultado.filas_insertadas)
        SINCRONIZACION_FILAS.labels("actualizadas").inc(resultado.filas_actualizadas)
        SINCRONIZACION_FILAS.labels("errores").inc(resultado.errores)
        logger.info(
            "Sincronización %s: leídas=%s insertadas=%s actualizadas=%s errores=%s",
            sync_id,
            resultado.filas_leidas,
            resultado.filas_insertadas,
            resultado.filas_actualizadas,
            resultado.errores,
        )
    finally:
        servicio.cerrar()
    return True


def depurar_identidad() -> None:
    """Aplica la retención de la auditoría y de los tokens inservibles.

    Tres tablas: la auditoría de accesos, la bitácora de actividad y los
    tokens que ya no sirven. Cada una con su propia ventana.
    """
    settings = get_settings()
    borrados = PostgresIdentidadRepository(get_pool()).depurar(
        eventos_dias=settings.auth_eventos_retencion_dias,
        tokens_dias=settings.tokens_retencion_dias,
    )
    actividad = (
        AuditoriaService(PostgresAuditoriaRepository(get_pool()))
        .depurar(dias=settings.actividad_retencion_dias)
    )
    logger.info("Retención de identidad aplicada: %s (actividad: %s)", borrados, actividad)


def registrar_metricas_vigilancia(pasada) -> None:
    ia = pasada.evaluados - pasada.resueltos_reglas
    if pasada.resueltos_reglas:
        VIGILANCIA_DECISIONES.labels(origen="reglas").inc(pasada.resueltos_reglas)
    if ia > 0:
        VIGILANCIA_DECISIONES.labels(origen="ia").inc(ia)
    if pasada.pospuestos_ia:
        VIGILANCIA_POSPUESTAS.inc(pasada.pospuestos_ia)


def registrar_metricas_envios(envios) -> None:
    if envios.enviados:
        VIGILANCIA_ALERTAS.labels(resultado="enviada").inc(envios.enviados)
    if envios.fallidos:
        VIGILANCIA_ALERTAS.labels(resultado="fallida").inc(envios.fallidos)


def _pasada_vigilancia(vigilancia) -> None:
    """Ejecuta un screening y un despacho de envíos, y registra el resultado."""
    ahora = datetime.now(UTC)
    pasada = vigilancia.ejecutar(ahora)
    registrar_metricas_vigilancia(pasada)
    if pasada.evaluados or pasada.notificados or pasada.errores:
        logger.info(
            "Vigilancia: candidatos=%s evaluados=%s reglas=%s pospuestos=%s "
            "notificados=%s errores=%s",
            pasada.candidatos,
            pasada.evaluados,
            pasada.resueltos_reglas,
            pasada.pospuestos_ia,
            pasada.notificados,
            pasada.errores,
        )
    envios = vigilancia.despachar(ahora)
    registrar_metricas_envios(envios)
    if envios.enviados or envios.fallidos:
        logger.info(
            "Vigilancia envíos: enviados=%s fallidos=%s",
            envios.enviados,
            envios.fallidos,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m licitdata.workers.sync_diario")
    parser.add_argument("--once", action="store_true", help="Ejecuta un ciclo y termina")
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)
    validar_configuracion(settings)
    if settings.metrics_enabled:
        # El estado de las colas lo expone la API: duplicarlo en cada proceso
        # multiplicaría la misma serie.
        iniciar_servidor_métricas(settings.metrics_port)
    en_sync = settings.sync_enabled
    if not en_sync:
        logger.warning("SYNC_ENABLED=false: la sincronización diaria está desactivada")
    else:
        liberadas = PostgresIngestaRepository(get_pool()).liberar_interrumpidas()
        if liberadas:
            logger.warning("Sincronizaciones interrumpidas liberadas: %s", liberadas)
        logger.info(
            "Worker de ingesta iniciado (ventana=%s días, intervalo=%sh, sonda=%ss)",
            settings.sync_dias_atras,
            settings.sync_interval_hours,
            _INTERVALO_SONDA,
        )

    # La vigilancia es independiente de SYNC_ENABLED: puede correr con la
    # ingesta apagada y se apaga con su propio interruptor.
    vigilancia = None
    if settings.vigilancia_enabled:
        try:
            vigilancia = crear_vigilancia(get_pool())
            logger.info(
                "Vigilancia habilitada (cada %s min, tope %s screenings/día)",
                settings.vigilancia_intervalo_minutos,
                settings.vigilancia_max_screenings_dia,
            )
        except Exception:
            logger.exception("No se pudo inicializar la vigilancia; se omite")

    proxima_corrida_diaria = time.monotonic()
    proxima_depuracion = time.monotonic()
    proxima_vigilancia = time.monotonic()
    try:
        while True:
            if time.monotonic() >= proxima_depuracion:
                # Pase lo que pase se reintenta mañana, no en cada sonda.
                proxima_depuracion = time.monotonic() + 24 * 3600
                try:
                    depurar_identidad()
                except Exception:
                    logger.exception("La retención de identidad falló")
            if en_sync:
                try:
                    if not ejecutar_pendiente() and time.monotonic() >= proxima_corrida_diaria:
                        ejecutar_una_vez()
                        proxima_corrida_diaria = (
                            time.monotonic() + settings.sync_interval_hours * 3600
                        )
                except Exception:
                    logger.exception("Ciclo de sincronización falló; se reintenta en el próximo")
            if vigilancia is not None and time.monotonic() >= proxima_vigilancia:
                proxima_vigilancia = time.monotonic() + max(
                    1, settings.vigilancia_intervalo_minutos
                ) * 60
                try:
                    _pasada_vigilancia(vigilancia)
                except Exception:
                    logger.exception("La pasada de vigilancia falló; se reintenta")
            if args.once:
                return 0
            time.sleep(_INTERVALO_SONDA)
    finally:
        cerrar_clientes()
        close_pool()


if __name__ == "__main__":
    raise SystemExit(main())
