"""Worker de análisis: toma los análisis en cola y los ejecuta fuera de la API."""
import argparse
import logging
import signal
import time

from licitdata.modules.analisis.infrastructure.composicion import crear_servicio
from licitdata.modules.ingesta.infrastructure.soda import cerrar_clientes
from licitdata.shared.config import get_settings, validar_configuracion
from licitdata.shared.db import close_pool, get_pool
from licitdata.shared.logging import configure_logging
from licitdata.shared.metrics import ANALISIS_REANUDADOS, iniciar_servidor_métricas

logger = logging.getLogger("licitdata.worker.analisis")

_INTERVALO_SEGUNDOS = 3
_detener = False


def _solicitar_parada(*_args) -> None:
    global _detener
    _detener = True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m licitdata.workers.analisis")
    parser.add_argument("--once", action="store_true", help="Procesa la cola y termina")
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)
    validar_configuracion(settings)
    if settings.metrics_enabled:
        # El estado de las colas lo expone la API: duplicarlo en cada proceso
        # multiplicaría la misma serie.
        iniciar_servidor_métricas(settings.metrics_port)
    signal.signal(signal.SIGTERM, _solicitar_parada)
    signal.signal(signal.SIGINT, _solicitar_parada)

    servicio = crear_servicio(get_pool())
    reanudados = servicio.reanudar_interrumpidos()
    if reanudados:
        ANALISIS_REANUDADOS.inc(reanudados)
    logger.info("Worker de análisis iniciado (reanudados=%s)", reanudados)

    try:
        while not _detener:
            try:
                if servicio.procesar_siguiente():
                    continue
            except Exception:
                logger.exception("Error al procesar la cola de análisis")
            if args.once:
                return 0
            time.sleep(_INTERVALO_SEGUNDOS)
    finally:
        servicio.cerrar()
        cerrar_clientes()
        close_pool()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
