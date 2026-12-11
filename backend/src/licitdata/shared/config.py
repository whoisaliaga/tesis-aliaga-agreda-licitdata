"""Configuración por entorno."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Entornos en los que se permiten los valores por defecto de desarrollo.
# Cualquier otro valor (incluido uno mal escrito) exige secretos reales: el
# validador falla cerrado en lugar de dejar pasar una configuración insegura.
_ENTORNOS_LOCALES = {"local", "test", "docker", "ci"}

# Valores por defecto publicados en env.example y docker-compose.yml.
# Usarlos en un entorno que exige secretos es un error de configuración.
_VALORES_POR_DEFECTO = {
    "JWT_SECRET": {"dev-only-secret-change-me-0123456789abcdef0123456789"},
    "SECRETS_KEY": {"dev-secrets-key-change-me-0123456789abcdef"},
    "S3_ACCESS_KEY": {"minioadmin"},
    "S3_SECRET_KEY": {"minioadmin123"},
}

_LONGITUD_MINIMA_SECRETO = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "LicitData API"
    environment: str = "local"
    log_level: str = "INFO"
    log_format: str = "json"
    slow_request_ms: int = 500
    exigir_secretos: bool = False
    metrics_enabled: bool = True
    metrics_port: int = 9100
    # La auditoría escribe en la base en cada petición autenticada. En `test`
    # se desactiva para que la suite no dependa de PostgreSQL.
    audit_activity_enabled: bool = True

    # Vacío = sin Redis: el rate limit queda por proceso y no hay caché. En
    # producción es obligatorio: sin Redis el límite de regeneraciones sería
    # por proceso y cada réplica contaría por su cuenta.
    redis_url: str = ""
    catalogos_ttl_s: int = 600

    database_url: str = "postgresql://postgres:postgres@localhost:5435/licitdata"
    db_pool_min: int = 1
    # Tamaño máximo del pool: debe acompañar al pool de hilos de anyio (40),
    # con 10 las peticiones se acumulaban en la cola del pool (1.679 ms de
    # espera con 40 peticiones simultáneas). Se puede ajustar con DB_POOL_MAX.
    db_pool_max: int = 25

    jwt_secret: str = ""
    secrets_key: str = ""
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    # Política de contraseñas: el mínimo nunca baja de 8.
    password_min_length: int = Field(default=12, ge=8, le=64)
    password_requiere_mixta: bool = False
    # Retención de la auditoría de accesos, de la bitácora de actividad y de
    # los tokens ya inservibles.
    auth_eventos_retencion_dias: int = 365
    # La bitácora de actividad crece con el uso: 180 días es medio año de
    # trazabilidad sin que la tabla se vuelva ingobernable.
    actividad_retencion_dias: int = 180
    tokens_retencion_dias: int = 30
    reset_token_minutes: int = 30

    secop_base_url: str = "https://www.datos.gov.co/resource"
    secop_app_token: str = ""
    soda_page_size: int = 1000
    soda_timeout: float = 90.0
    sync_dias_atras: int = 2
    sync_interval_hours: int = 24
    sync_enabled: bool = True
    retencion_meses: int = 24
    empresa_nits: str = "830027574,830027570,9002583362"

    # Vigilancia automática de oportunidades. Desactivada por defecto: sin
    # `VIGILANCIA_ENABLED=true` no se selecciona ni se evalúa nada.
    vigilancia_enabled: bool = False
    vigilancia_zona: str = "America/Bogota"
    # Ventana laboral: de 08:00 a 18:00, lunes a viernes (ISO 1..7).
    vigilancia_hora_inicio: int = 8
    vigilancia_hora_fin: int = 18
    vigilancia_dias: str = "1,2,3,4,5"
    vigilancia_intervalo_minutos: int = 60
    # Tope diario de llamadas al modelo: es el freno principal del costo.
    vigilancia_max_screenings_dia: int = 20
    vigilancia_lote: int = 10
    # Criterios mínimos del pre-filtro. Vacío = sin restricción.
    vigilancia_area_codigos: str = ""
    vigilancia_keywords: str = ""
    vigilancia_monto_minimo: float = 0.0
    # Puntaje mínimo para notificar.
    vigilancia_umbral: int = 70

    # API keys de los proveedores de IA: viven solo en el `.env`. El proveedor
    # activo y su modelo se eligen en Administración → Configuración IA.
    minimax_api_key: str = ""
    llmapi_api_key: str = ""
    openrouter_api_key: str = ""
    subq_api_key: str = ""

    # Canal Telegram. Desactivado por defecto y sin token por defecto.
    telegram_enabled: bool = False
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    telegram_max_intentos: int = 3

    s3_endpoint_url: str = "http://localhost:9200"
    s3_access_key: str = "minioadmin"
    # Valor por defecto de desarrollo; el validador lo rechaza fuera de desarrollo.
    s3_secret_key: str = "minioadmin123"  # noqa: S105
    storage_bucket: str = "documentos-licitdata"
    documento_max_mb: int = 50  # Tope por archivo; 0 desactiva el límite  # 0 = sin límite
    documentos_max_descarga: int = 40
    # Solo se descargan documentos de estos dominios, además de exigir https.
    descarga_hosts_permitidos: str = (
        "secop.gov.co,datos.gov.co,colombia.gov.co,contratacion.gov.co,colombiacompra.gov.co"
    )
    cookie_name: str = "licitdata_refresh"
    cookie_secure: bool = False
    expose_reset_links: bool = False
    refresh_reuse_grace_seconds: int = 10
    app_public_url: str = "http://localhost:8183"

    cors_allowed_origins: str = "http://localhost:8183,http://localhost:5173"
    # Hosts aceptados por el servidor. `*` sólo es válido en desarrollo: la
    # validación de producción exige una lista explícita.
    allowed_hosts: str = "*"

    @property
    def nits_empresa(self) -> list[str]:
        return [nit.strip() for nit in self.empresa_nits.split(",") if nit.strip()]

    @property
    def vigilancia_dias_set(self) -> set[int]:
        valores: set[int] = set()
        for parte in self.vigilancia_dias.split(","):
            parte = parte.strip()
            if not parte:
                continue
            try:
                dia = int(parte)
            except ValueError:
                continue
            if 1 <= dia <= 7:
                valores.add(dia)
        return valores

    @property
    def vigilancia_areas(self) -> list[int]:
        valores: list[int] = []
        for parte in self.vigilancia_area_codigos.split(","):
            parte = parte.strip()
            if not parte:
                continue
            try:
                valores.append(int(parte))
            except ValueError:
                continue
        return valores

    @property
    def vigilancia_keyword_list(self) -> list[str]:
        return [parte.strip() for parte in self.vigilancia_keywords.split(",") if parte.strip()]

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]

    @property
    def hosts_permitidos(self) -> list[str]:
        return [
            host.strip()
            for host in self.allowed_hosts.split(",")
            if host.strip()
        ] or ["*"]

    @property
    def hosts_descarga(self) -> tuple[str, ...]:
        return tuple(
            host.strip().lower().lstrip(".")
            for host in self.descarga_hosts_permitidos.split(",")
            if host.strip()
        )

    @property
    def exige_secretos(self) -> bool:
        """Verdadero cuando la configuración debe cumplir los requisitos de producción.

        Se activa con `EXIGIR_SECRETOS=true` o cuando el entorno no es uno de los
        conocidos como locales. Un entorno mal escrito, como `produccionn`, no
        desactiva la validación: el fallo es deliberadamente restrictivo.
        """
        if self.exigir_secretos:
            return True
        return self.environment.strip().lower() not in _ENTORNOS_LOCALES


def errores_configuracion(settings: Settings) -> list[str]:
    """Devuelve los errores de configuración que impiden operar en producción.

    En entornos locales no devuelve ninguno: los valores por defecto son válidos
    para desarrollo. La lista está vacía cuando la configuración es aceptable.
    """
    if not settings.exige_secretos:
        return []

    errores: list[str] = []

    for nombre, valor in (
        ("JWT_SECRET", settings.jwt_secret),
        ("SECRETS_KEY", settings.secrets_key),
    ):
        if not valor:
            errores.append(
                f"{nombre} no está definido. Generá uno con: "
                f'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
            continue
        if valor in _VALORES_POR_DEFECTO[nombre]:
            errores.append(
                f"{nombre} conserva el valor por defecto de desarrollo. "
                "Definí uno propio antes de desplegar."
            )
            continue
        if len(valor) < _LONGITUD_MINIMA_SECRETO:
            errores.append(
                f"{nombre} debe tener al menos {_LONGITUD_MINIMA_SECRETO} caracteres."
            )

    if settings.expose_reset_links:
        errores.append(
            "EXPOSE_RESET_LINKS debe ser false: en producción los enlaces de "
            "recuperación no se escriben en los logs."
        )
    if not settings.cookie_secure:
        errores.append(
            "COOKIE_SECURE debe ser true: la cookie de sesión requiere HTTPS."
        )
    if settings.app_public_url.strip().lower().startswith("http://"):
        errores.append("APP_PUBLIC_URL debe usar https:// en producción.")
    if not settings.redis_url.strip():
        errores.append(
            "REDIS_URL está vacío: el límite de regeneraciones quedaría por "
            "proceso y se multiplicaría por el número de réplicas."
        )
    if settings.s3_access_key in _VALORES_POR_DEFECTO["S3_ACCESS_KEY"]:
        errores.append("S3_ACCESS_KEY conserva el valor por defecto de desarrollo.")
    if settings.s3_secret_key in _VALORES_POR_DEFECTO["S3_SECRET_KEY"]:
        errores.append("S3_SECRET_KEY conserva el valor por defecto de desarrollo.")
    if settings.hosts_permitidos == ["*"]:
        errores.append(
            "ALLOWED_HOSTS debe listar los dominios reales: `*` acepta "
            "cualquier cabecera Host y no es válido en producción."
        )

    return errores


def validar_configuracion(settings: Settings | None = None) -> None:
    """Levanta RuntimeError si la configuración no es válida para el entorno."""
    settings = settings or get_settings()
    errores = errores_configuracion(settings)
    if not errores:
        return
    detalle = "\n".join(f"  - {error}" for error in errores)
    raise RuntimeError(
        "Configuración insegura para el entorno "
        f"'{settings.environment}'. Corregí lo siguiente:\n{detalle}"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
