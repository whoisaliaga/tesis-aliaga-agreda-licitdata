"""Rate limit: en Redis cuando está configurado, en memoria si no.

El límite en memoria es por proceso; con varias instancias cada una cuenta por
su lado. `RedisRateLimiter` comparte el conteo y, si Redis falla, cae al
límite local en lugar de dejar pasar todo o bloquear el login.

El registro de intentos está acotado: cada clave consultada creaba una entrada
vacía y las claves vencidas nunca se eliminaban, de modo que el proceso
crecía sin límite con el uso.
"""
import logging
import math
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass

import redis

from .metrics import CUOTA_ANALISIS_DEGRADADA, CUOTA_ANALISIS_RECHAZOS
from .redis import get_redis

logger = logging.getLogger("licitdata.ratelimit")


class InMemoryRateLimiter:
    def __init__(
        self,
        max_attempts: int = 5,
        window_seconds: int = 300,
        max_keys: int = 10_000,
    ) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._lock = threading.Lock()
        self._failures: dict[str, list[float]] = {}

    def _purgar(self, ahora: float) -> None:
        """Saca las claves sin actividad; si sobran, deja las más recientes."""
        if len(self._failures) <= self.max_keys:
            return
        vencidas = [
            clave
            for clave, veces in self._failures.items()
            if not veces or ahora - veces[-1] >= self.window_seconds
        ]
        for clave in vencidas:
            del self._failures[clave]
        if len(self._failures) <= self.max_keys:
            return
        ordenadas = sorted(
            self._failures.items(), key=lambda par: par[1][-1] if par[1] else 0.0
        )
        sobrantes = len(self._failures) - self.max_keys
        for clave, _ in ordenadas[:sobrantes]:
            del self._failures[clave]

    def retry_after(self, key: str) -> int:
        now = time.time()
        with self._lock:
            times = [t for t in self._failures.get(key, []) if now - t < self.window_seconds]
            if times:
                self._failures[key] = times
            else:
                # Una clave sin intentos vivos no se registra: si no, el
                # diccionario crece con cada consulta.
                self._failures.pop(key, None)
            self._purgar(now)
            if len(times) >= self.max_attempts:
                return int(self.window_seconds - (now - times[0])) + 1
            return 0

    def record_failure(self, key: str) -> None:
        now = time.time()
        with self._lock:
            self._failures.setdefault(key, []).append(now)
            self._purgar(now)

    def consumir(self, key: str) -> int:
        """Consume una unidad del cupo de forma atómica; devuelve la espera."""
        now = time.time()
        with self._lock:
            times = [t for t in self._failures.get(key, []) if now - t < self.window_seconds]
            if times:
                self._failures[key] = times
            else:
                self._failures.pop(key, None)
            if len(times) >= self.max_attempts:
                return int(self.window_seconds - (now - times[0])) + 1
            self._failures.setdefault(key, []).append(now)
            self._purgar(now)
            return 0

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def reiniciar(self) -> None:
        """Vacía el registro; solo para arranques y pruebas."""
        with self._lock:
            self._failures.clear()

    @property
    def claves_registradas(self) -> int:
        with self._lock:
            return len(self._failures)


class RedisRateLimiter:
    """Ventana deslizante en un sorted set por clave, con respaldo local."""

    def __init__(
        self,
        nombre: str,
        max_attempts: int,
        window_seconds: int,
        *,
        fail_closed: bool = False,
    ) -> None:
        self._nombre = nombre
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        # Con `fail_closed`, si Redis está configurado pero no responde, el
        # limitador bloquea durante la ventana en lugar de degradar al conteo
        # por proceso. Se usa en login y reset: un Redis caído no debe abrir
        # la puerta a fuerza bruta distribuida.
        self.fail_closed = fail_closed
        self._local = InMemoryRateLimiter(max_attempts, window_seconds)

    def _clave(self, key: str) -> str:
        return f"rl:{self._nombre}:{key}"

    def retry_after(self, key: str) -> int:
        cliente = get_redis()
        if cliente is None:
            return self._local.retry_after(key)
        try:
            ahora = time.time()
            clave = self._clave(key)
            cliente.zremrangebyscore(clave, 0, ahora - self.window_seconds)
            intentos = cliente.zrange(clave, 0, 0, withscores=True)
            if cliente.zcard(clave) >= self.max_attempts and intentos:
                return int(self.window_seconds - (ahora - float(intentos[0][1]))) + 1
            return 0
        except redis.RedisError:
            logger.warning("Redis no responde; rate limit degradado", exc_info=True)
            if self.fail_closed:
                return self.window_seconds
            return self._local.retry_after(key)

    def record_failure(self, key: str) -> None:
        cliente = get_redis()
        # El respaldo local siempre cuenta: si Redis cae, el historial sigue.
        self._local.record_failure(key)
        if cliente is None:
            return
        try:
            clave = self._clave(key)
            pipe = cliente.pipeline()
            pipe.zadd(clave, {uuid.uuid4().hex: time.time()})
            pipe.expire(clave, self.window_seconds)
            pipe.execute()
        except redis.RedisError:
            logger.warning("Redis no responde; fallo solo registrado local", exc_info=True)

    def reset(self, key: str) -> None:
        self._local.reset(key)
        cliente = get_redis()
        if cliente is None:
            return
        try:
            cliente.delete(self._clave(key))
        except redis.RedisError:
            logger.warning("Redis no responde; reset solo local", exc_info=True)


    def purgar(self) -> None:
        """Borra todas las claves de este limitador (uso administrativo y pruebas)."""
        self._local.reiniciar()
        cliente = get_redis()
        if cliente is None:
            return
        try:
            for clave in cliente.scan_iter(f"{self._clave('')}*"):
                cliente.delete(clave)
        except redis.RedisError:
            logger.warning("Redis no responde; purga solo local", exc_info=True)

    def reiniciar(self) -> None:
        self._local.reiniciar()


login_limiter = RedisRateLimiter(
    "login", max_attempts=5, window_seconds=300, fail_closed=True
)
# Cota por IP: frena el password spraying sobre muchas cuentas desde un origen.
login_ip_limiter = RedisRateLimiter(
    "login_ip", max_attempts=20, window_seconds=300, fail_closed=True
)
refresh_limiter = RedisRateLimiter("refresh", max_attempts=60, window_seconds=300)
reset_limiter = RedisRateLimiter(
    "reset", max_attempts=5, window_seconds=900, fail_closed=True
)
# Códigos TOTP: cinco intentos por IP y cinco minutos, y falla cerrado.
mfa_limiter = RedisRateLimiter(
    "mfa", max_attempts=5, window_seconds=300, fail_closed=True
)


@dataclass(frozen=True)
class ResultadoCuota:
    """Veredicto de un consumo de cuota.

    `degradado` marca el caso en que Redis está configurado pero no
    responde. La cuota es un guard de coste: si no se puede aplicar, la
    operación se rechaza (fallo cerrado) en vez de servirse sin límite.
    """

    permitido: bool
    espera_s: int = 0
    degradado: bool = False


class ContadorDeslizante:
    """Contador de ventana deslizante por clave.

    Réplica en memoria del script Lua de `CuotaLlamadas`: cuenta todos los
    intentos (también los rechazados) y descarta los que salen de la ventana.
    """

    def __init__(self, maximo: int, window_seconds: int) -> None:
        self.maximo = maximo
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._eventos: dict[str, deque[float]] = {}

    def consumir(self, key: str) -> int:
        """Registra un intento; devuelve 0 si hay cupo o los segundos de espera."""
        ahora = time.monotonic()
        with self._lock:
            eventos = self._eventos.setdefault(key, deque())
            self._podar(eventos, ahora)
            eventos.append(ahora)
            if len(eventos) <= self.maximo:
                return 0
            return max(1, math.ceil(self.window_seconds - (ahora - eventos[0])))

    def devolver(self, key: str) -> None:
        """Descuenta el último intento: el trabajo no llegó a realizarse."""
        with self._lock:
            eventos = self._eventos.get(key)
            if eventos:
                eventos.pop()

    def reiniciar(self) -> None:
        with self._lock:
            self._eventos.clear()

    def _podar(self, eventos: deque[float], ahora: float) -> None:
        while eventos and ahora - eventos[0] >= self.window_seconds:
            eventos.popleft()


class CuotaLlamadas:
    """Cupo de llamadas por clave dentro de una ventana deslizante.

    A diferencia del limitador de intentos fallidos, aquí cada llamada cuenta
    como consumo: sirve para acotar operaciones caras (regenerar un análisis).

    Semántica: como máximo `maximo` consumos en cualquier intervalo de
    `window_seconds`. La ventana es deslizante, igual que en el limitador
    base: una ráfaga que cruza el límite de la ventana no puede pedir el cupo
    completo dos veces seguidas. Los intentos rechazados también cuentan, para
    que reintentar no reinicie la ventana.

    Atomicidad y disponibilidad:

    - Con Redis, un único script Lua (ZREMRANGEBYSCORE + ZADD + ZCARD +
      PEXPIRE) decide y registra en una sola operación, y el TTL se renueva
      siempre: una clave sin caducidad no puede dejar el cupo bloqueado.
    - Sin Redis configurado, un contador local con lock. El cupo es entonces
      por proceso.
    - Con Redis configurado pero caído, la cuota **falla cerrada**: el
      llamador recibe `degradado=True` y rechaza la operación. Caer a un
      contador local multiplicaría el cupo por el número de réplicas justo
      cuando el guard de coste debe proteger el presupuesto de IA.

    Reembolso: el reembolso es **por unidad**, no por clave. Cada clave
    guarda la colección de identificadores de sus consumos permitidos, así
    que dos peticiones concurrentes del mismo usuario no se pisan y cada
    `devolver` devuelve una unidad distinta. Los intentos **rechazados**
    siguen contando en la ventana (para que reintentar no la reinicie), pero
    su identificador no se registra: un reembolso nunca puede devolver el
    intento que no llegó a hacer trabajo.
    """

    _SCRIPT = """
    local tipo = redis.call('TYPE', KEYS[1])
    if type(tipo) == 'table' then tipo = tipo.ok end
    if tipo ~= 'none' and tipo ~= 'zset' then
        redis.call('DEL', KEYS[1])
    end
    local ahora = tonumber(ARGV[1])
    local ventana = tonumber(ARGV[2])
    local maximo = tonumber(ARGV[3])
    local miembro = ARGV[4]
    redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', ahora - ventana)
    redis.call('ZADD', KEYS[1], ahora, miembro)
    local total = redis.call('ZCARD', KEYS[1])
    redis.call('PEXPIRE', KEYS[1], ventana + 1000)
    if total > maximo then
        local masViejo = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
        local espera = math.ceil((tonumber(masViejo[2]) + ventana - ahora) / 1000)
        return {total, espera}
    end
    return {total, 0}
    """

    def __init__(self, nombre: str, maximo: int, window_seconds: int) -> None:
        self._nombre = nombre
        self.maximo = maximo
        self.window_seconds = window_seconds
        self._local = ContadorDeslizante(maximo, window_seconds)
        self._lock = threading.Lock()
        # Un identificador por consumo permitido, no uno por clave: el
        # reembolso tiene que poder devolver unidades distintas de la misma
        # clave (peticiones concurrentes del mismo usuario).
        self._miembros: dict[str, deque[tuple[str, float]]] = {}

    def _clave(self, key: str) -> str:
        return f"quota:{self._nombre}:{key}"

    def _registrar_miembro(self, key: str, miembro: str, momento: float) -> None:
        """Guarda el identificador de un consumo **permitido**.

        Los intentos rechazados no se registran: cuentan en la ventana de
        Redis, pero un reembolso no puede devolver el intento que no llegó a
        hacer trabajo.
        """
        with self._lock:
            pendientes = self._miembros.setdefault(key, deque())
            self._podar_miembros(pendientes, momento)
            pendientes.append((miembro, momento))

    def _podar_miembros(
        self, pendientes: deque[tuple[str, float]], momento: float
    ) -> None:
        """Saca los identificadores que ya salieron de la ventana."""
        while pendientes and momento - pendientes[0][1] >= self.window_seconds:
            pendientes.popleft()

    def _tomar_miembro(self, key: str) -> str | None:
        """Toma un identificador pendiente de reembolso de la clave.

        Devuelve `None` si la clave no tiene nada que devolver: un reembolso
        de más no hace nada y no toca las entradas de otras claves.
        """
        with self._lock:
            pendientes = self._miembros.get(key)
            if not pendientes:
                self._miembros.pop(key, None)
                return None
            return pendientes.popleft()[0]

    def consumir(self, key: str) -> ResultadoCuota:
        """Consume una unidad del cupo y devuelve el veredicto."""
        cliente = get_redis()
        if cliente is None:
            # Sin Redis el cupo es local y por proceso. En despliegue Redis
            # está configurado, así que este camino no multiplica el cupo.
            espera = self._local.consumir(key)
            return ResultadoCuota(permitido=espera == 0, espera_s=espera)

        ahora = int(time.time() * 1000)
        miembro = uuid.uuid4().hex
        try:
            total, espera = cliente.eval(
                self._SCRIPT,
                1,
                self._clave(key),
                ahora,
                self.window_seconds * 1000,
                self.maximo,
                miembro,
            )
        except redis.RedisError:
            logger.warning(
                "Redis no responde; la cuota de análisis falla cerrada", exc_info=True
            )
            CUOTA_ANALISIS_DEGRADADA.inc()
            return ResultadoCuota(permitido=False, degradado=True)

        if int(total) <= self.maximo:
            self._registrar_miembro(key, miembro, time.time())
            return ResultadoCuota(permitido=True)
        CUOTA_ANALISIS_RECHAZOS.inc()
        return ResultadoCuota(permitido=False, espera_s=max(1, int(espera)))

    def devolver(self, key: str) -> None:
        """Devuelve la unidad consumida: el trabajo no llegó a realizarse.

        Sin este reembolso, un fallo posterior al consumo (por ejemplo, que la
        base de datos no responda al preparar el análisis) consumía el cupo
        sin que existiera ningún análisis, y veinte fallos dejaban al
        analista fuera una hora entera.

        El reembolso es **por unidad**: cada llamada devuelve una unidad
        distinta de la clave, aunque várias peticiones del mismo usuario se
        solapen. Devolver de más no hace nada. Y es *best effort*: si Redis no
        responde, el fallo se registra pero no se propaga, para no tapar el
        error original del trabajo que sí falló.
        """
        self._local.devolver(key)
        miembro = self._tomar_miembro(key)
        if miembro is None:
            return
        cliente = get_redis()
        if cliente is None:
            return
        try:
            cliente.zrem(self._clave(key), miembro)
        except redis.RedisError:
            logger.warning(
                "Redis no responde; la unidad devuelta no se descontó", exc_info=True
            )
        except Exception:
            logger.warning(
                "No se pudo descontar la unidad devuelta del cupo", exc_info=True
            )

    def reiniciar(self, incluir_redis: bool = True) -> None:
        """Pone el contador en cero.

        `incluir_redis=False` deja los contadores de Redis intactos: la suite
        no debe borrar los contadores de cuota de un Redis de desarrollo.
        """
        self._local.reiniciar()
        self._miembros.clear()
        cliente = get_redis()
        if cliente is None or not incluir_redis:
            return
        try:
            for clave in cliente.scan_iter(f"quota:{self._nombre}:*"):
                cliente.delete(clave)
        except redis.RedisError:
            logger.warning("Redis no responde; purga solo local", exc_info=True)


# Cupo de regeneraciones de análisis por usuario y hora: cada una puede
# consumir tokens del proveedor de IA.
analisis_cuota = CuotaLlamadas("analisis", maximo=20, window_seconds=3600)
