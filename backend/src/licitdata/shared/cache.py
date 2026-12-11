"""Caché JSON sobre Redis; sin Redis, o con Redis caído, simplemente no cachea."""
import logging
from collections.abc import Callable
from typing import Any

import redis

from .redis import get_redis

logger = logging.getLogger("licitdata.cache")


def cached_json(clave: str, ttl_s: int, calcular: Callable[[], str]) -> str:
    """Devuelve el JSON de `clave` o lo calcula y lo guarda `ttl_s` segundos."""
    cliente = get_redis()
    if cliente is None:
        return calcular()
    try:
        valor: Any = cliente.get(clave)
        if valor is not None:
            return str(valor)
    except redis.RedisError:
        logger.warning("Redis no responde; sin caché", exc_info=True)
        return calcular()
    valor = calcular()
    try:
        cliente.set(clave, valor, ex=ttl_s)
    except redis.RedisError:
        logger.warning("Redis no responde; no se guardó en caché", exc_info=True)
    return str(valor)
