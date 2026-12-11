"""Redis opcional: rate limit compartido, caché y degradación."""
import fakeredis
import pytest
import redis

from licitdata.shared import cache, ratelimit
from licitdata.shared.ratelimit import RedisRateLimiter


@pytest.fixture
def servidor():
    return fakeredis.FakeServer()


def _cliente(servidor):
    return fakeredis.FakeRedis(server=servidor, decode_responses=True)


def test_dos_instancias_comparten_el_conteo(monkeypatch, servidor):
    monkeypatch.setattr(ratelimit, "get_redis", lambda: _cliente(servidor))
    a = RedisRateLimiter("t", max_attempts=3, window_seconds=300)
    b = RedisRateLimiter("t", max_attempts=3, window_seconds=300)

    for _ in range(3):
        a.record_failure("ana")

    assert b.retry_after("ana") > 0


def test_reset_libera_la_clave(monkeypatch, servidor):
    monkeypatch.setattr(ratelimit, "get_redis", lambda: _cliente(servidor))
    limitador = RedisRateLimiter("t", max_attempts=1, window_seconds=300)
    limitador.record_failure("ana")

    limitador.reset("ana")

    assert limitador.retry_after("ana") == 0


def test_sin_redis_usa_el_limite_local(monkeypatch):
    monkeypatch.setattr(ratelimit, "get_redis", lambda: None)
    limitador = RedisRateLimiter("t", max_attempts=2, window_seconds=300)
    limitador.record_failure("ana")
    limitador.record_failure("ana")

    assert limitador.retry_after("ana") > 0


def test_con_redis_caido_sigue_contando_localmente(monkeypatch, servidor):
    servidor.connected = False
    monkeypatch.setattr(ratelimit, "get_redis", lambda: _cliente(servidor))
    limitador = RedisRateLimiter("t", max_attempts=2, window_seconds=300)

    limitador.record_failure("ana")
    limitador.record_failure("ana")

    assert limitador.retry_after("ana") > 0


def test_cache_calcula_una_sola_vez(monkeypatch, servidor):
    monkeypatch.setattr(cache, "get_redis", lambda: _cliente(servidor))
    llamadas = []

    def calcular() -> str:
        llamadas.append(1)
        return '{"a":1}'

    assert cache.cached_json("k", 60, calcular) == '{"a":1}'
    assert cache.cached_json("k", 60, calcular) == '{"a":1}'
    assert len(llamadas) == 1


def test_cache_con_redis_caido_calcula_siempre(monkeypatch, servidor):
    servidor.connected = False
    monkeypatch.setattr(cache, "get_redis", lambda: _cliente(servidor))

    assert cache.cached_json("k", 60, lambda: "{}") == "{}"


def test_los_errores_de_redis_son_redis_error():
    assert issubclass(redis.ConnectionError, redis.RedisError)
