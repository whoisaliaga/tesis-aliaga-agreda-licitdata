"""Composición del servicio de vigilancia (usada por el worker)."""
from psycopg_pool import ConnectionPool

from licitdata.shared.config import get_settings

from ..application.service import VigilanciaService
from ..domain.models import ConfiguracionVigilancia
from .analizador import crear_analizador
from .criterios import PostgresCriteriosRepository
from .repository import PostgresVigilanciaRepository
from .telegram import TelegramClient


def crear_servicio(pool: ConnectionPool) -> VigilanciaService:
    settings = get_settings()
    config = ConfiguracionVigilancia.from_settings(settings)
    criterios = PostgresCriteriosRepository(pool)
    return VigilanciaService(
        repository=PostgresVigilanciaRepository(pool),
        analizador=crear_analizador(pool, config, criterios),
        telegram=TelegramClient(settings.telegram_bot_token, settings.telegram_chat_id),
        config=config,
        criterios=criterios,
    )
