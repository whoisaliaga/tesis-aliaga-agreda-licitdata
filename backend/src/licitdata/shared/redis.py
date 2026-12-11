"""Cliente Redis opcional.

Redis acelera y reparte estado entre instancias. Sin `REDIS_URL` la API sigue
con el comportamiento por proceso (solo en desarrollo: en producción la
variable es obligatoria). Si Redis está configurado y no responde, el límite
de regeneraciones **falla cerrado**: rechaza la operación en vez de servirla
sin cupo, porque es un guard de coste.
"""
import logging
from functools import lru_cache

import redis

from .config import get_settings

logger = logging.getLogger("licitdata.redis")


@lru_cache
def get_redis() -> "redis.Redis | None":
    url = get_settings().redis_url
    if not url:
        return None
    return redis.Redis.from_url(
        url, socket_timeout=0.5, socket_connect_timeout=0.5, decode_responses=True
    )
