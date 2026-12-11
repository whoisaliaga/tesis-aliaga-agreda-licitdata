"""Límite de intentos en memoria: comportamiento y cota de memoria."""
import time

import redis

from licitdata.shared.ratelimit import CuotaLlamadas, InMemoryRateLimiter


def test_una_clave_sin_intentos_no_devuelve_espera():
    limitador = InMemoryRateLimiter(max_attempts=5, window_seconds=300)

    assert limitador.retry_after("nadie@example.test") == 0


def test_consultar_una_clave_desconocida_no_crea_entradas():
    """Consultar no debe hacer crecer el registro: era la fuga de memoria."""
    limitador = InMemoryRateLimiter()

    for indice in range(50):
        limitador.retry_after(f"usuario{indice}@example.test")

    assert limitador.claves_registradas == 0


def test_bloquea_despues_de_los_intentos_permitidos():
    limitador = InMemoryRateLimiter(max_attempts=3, window_seconds=300)

    for _ in range(3):
        limitador.record_failure("ana@example.test")

    assert limitador.retry_after("ana@example.test") > 0


def test_los_intentos_fuera_de_la_ventana_se_olvidan():
    limitador = InMemoryRateLimiter(max_attempts=2, window_seconds=1)

    limitador.record_failure("ana@example.test")
    limitador.record_failure("ana@example.test")
    assert limitador.retry_after("ana@example.test") > 0

    time.sleep(1.1)

    assert limitador.retry_after("ana@example.test") == 0
    assert limitador.claves_registradas == 0


def test_reset_libera_la_clave():
    limitador = InMemoryRateLimiter(max_attempts=1, window_seconds=300)
    limitador.record_failure("ana@example.test")

    limitador.reset("ana@example.test")

    assert limitador.retry_after("ana@example.test") == 0
    assert limitador.claves_registradas == 0


def test_el_registro_no_supera_el_tope():
    """El número de claves registradas está acotado aunque fallen muchas."""
    limitador = InMemoryRateLimiter(max_attempts=5, window_seconds=300, max_keys=100)

    for indice in range(500):
        limitador.record_failure(f"usuario{indice}@example.test")

    assert limitador.claves_registradas <= 100


def test_la_purga_respeta_la_ventana():
    """Las claves con intentos vivos se conservan; las vencidas se van."""
    limitador = InMemoryRateLimiter(max_attempts=5, window_seconds=300, max_keys=10)

    limitador.record_failure("vigente@example.test")
    for indice in range(50):
        limitador.record_failure(f"viejo{indice}@example.test")

    assert limitador.claves_registradas <= 10
    assert limitador.retry_after("vigente@example.test") == 0


def test_la_cuota_no_se_pasa_con_peticiones_simultaneas():
    """El consumo es atómico: ninguna ráfaga concurrente se salta el cupo."""
    from concurrent.futures import ThreadPoolExecutor

    cuota = CuotaLlamadas("prueba_concurrencia", maximo=5, window_seconds=60)

    with ThreadPoolExecutor(max_workers=16) as pool:
        resultados = list(pool.map(lambda _: cuota.consumir("ana"), range(60)))

    assert sum(1 for resultado in resultados if resultado.permitido) == 5
    assert all(
        resultado.espera_s > 0 for resultado in resultados if not resultado.permitido
    )


def test_la_cuota_devuelve_la_espera_restante():
    cuota = CuotaLlamadas("prueba_espera", maximo=1, window_seconds=60)

    assert cuota.consumir("ana").permitido is True

    segunda = cuota.consumir("ana")

    assert segunda.permitido is False
    assert segunda.espera_s > 0


def test_la_ventana_deslizante_no_libera_el_cupo_de_golpe():
    """La ventana es deslizante: las consumiciones viejas salen una a una.

    Con una ventana fija, al vencer la primera expirarían todas y el usuario
    recuperaría el cupo completo de golpe.
    """
    cuota = CuotaLlamadas("prueba_deslizante", maximo=2, window_seconds=1)

    assert cuota.consumir("ana").permitido is True
    time.sleep(0.5)
    assert cuota.consumir("ana").permitido is True

    # Pasada la ventana, solo caduca la primera consumición: queda una.
    time.sleep(0.7)
    assert cuota.consumir("ana").permitido is True
    assert cuota.consumir("ana").permitido is False


def test_devolver_libera_la_unidad_consumida():
    """Si el trabajo no llegó a hacerse, la unidad vuelve al cupo."""
    cuota = CuotaLlamadas("prueba_devolucion", maximo=1, window_seconds=60)

    assert cuota.consumir("ana").permitido is True
    cuota.devolver("ana")

    assert cuota.consumir("ana").permitido is True


def test_cada_devolucion_descuenta_una_unidad():
    """Sin Redis el reembolso descuenta un intento por devolución."""
    cuota = CuotaLlamadas("prueba_devolucion_multiple", maximo=2, window_seconds=60)

    assert cuota.consumir("ana").permitido is True
    assert cuota.consumir("ana").permitido is True

    cuota.devolver("ana")
    assert cuota.consumir("ana").permitido is True

    cuota.devolver("ana")
    assert cuota.consumir("ana").permitido is True


def test_el_reembolso_no_propaga_el_fallo_de_redis(monkeypatch):
    """El reembolso es best effort: su fallo no puede tapar el error original."""
    from licitdata.shared import ratelimit

    class RedisMedio:
        def eval(self, *args, **kwargs):
            return (1, 0)

        def zrem(self, *args, **kwargs):
            raise redis.RedisError("conexión perdida")

    monkeypatch.setattr(ratelimit, "get_redis", lambda: RedisMedio())
    cuota = CuotaLlamadas("prueba_reembolso_caido", maximo=1, window_seconds=60)

    assert cuota.consumir("ana").permitido is True

    cuota.devolver("ana")


def test_el_reembolso_no_propaga_un_fallo_inesperado(monkeypatch):
    """Ni un fallo inesperado del reembolso puede interrumpir el trabajo."""
    from licitdata.shared import ratelimit

    class RedisMedio:
        def eval(self, *args, **kwargs):
            return (1, 0)

        def zrem(self, *args, **kwargs):
            raise RuntimeError("fallo inesperado")

    monkeypatch.setattr(ratelimit, "get_redis", lambda: RedisMedio())
    cuota = CuotaLlamadas("prueba_reembolso_inesperado", maximo=1, window_seconds=60)

    assert cuota.consumir("ana").permitido is True

    cuota.devolver("ana")


def test_la_cuota_falla_cerrada_si_redis_no_responde():
    """Con Redis caído la cuota se rechaza: servirla sin guard multiplicaría el gasto.

    Caer a un contador local por réplica dejaría pasar `maximo` por cada
    réplica justo cuando el límite debe proteger el presupuesto de IA.
    """
    from licitdata.shared import ratelimit

    class RedisCaido:
        def eval(self, *args, **kwargs):
            raise redis.RedisError("conexión perdida")

    original = ratelimit.get_redis
    ratelimit.get_redis = lambda: RedisCaido()  # type: ignore[assignment]
    try:
        cuota = CuotaLlamadas("prueba_caida", maximo=5, window_seconds=60)
        resultado = cuota.consumir("ana")
    finally:
        ratelimit.get_redis = original  # type: ignore[assignment]

    assert resultado.permitido is False
    assert resultado.degradado is True


def test_el_limitador_de_login_falla_cerrado_si_redis_no_responde():
    from licitdata.shared import ratelimit

    class RedisCaido:
        def zremrangebyscore(self, *args, **kwargs):
            raise redis.RedisError("conexión perdida")

        def zrange(self, *args, **kwargs):
            raise redis.RedisError("conexión perdida")

        def zcard(self, *args, **kwargs):
            raise redis.RedisError("conexión perdida")

    original = ratelimit.get_redis
    ratelimit.get_redis = lambda: RedisCaido()  # type: ignore[assignment]
    try:
        cerrado = ratelimit.RedisRateLimiter("login", 5, 300, fail_closed=True)
        abierto = ratelimit.RedisRateLimiter("refresh", 5, 300, fail_closed=False)

        assert cerrado.retry_after("k") == 300
        assert abierto.retry_after("k") == 0
    finally:
        ratelimit.get_redis = original  # type: ignore[assignment]
