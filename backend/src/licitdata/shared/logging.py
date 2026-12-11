"""Configuración de logging de la aplicación."""
import json
import logging
import re
import sys
from datetime import UTC, datetime

# Atributos que todo LogRecord trae; lo demás llegó por `extra=`.
_ESTANDAR = frozenset(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {
    "message",
    "asctime",
    "taskName",
}

# Redacción de credenciales en logs. El proyecto evita loguear secretos, pero
# un mensaje de excepción de una librería puede arrastrar una URL con token;
# esta capa es la última barrera antes de que el texto llegue a Loki.
_CLAVE_SENSIBLE = re.compile(
    r"(?i)(token|api[_-]?key|password|secret|authorization|cookie)"
)
_VALOR_SENSIBLE = re.compile(
    r"(?i)\b(token|api[_-]?key|password|secret|authorization|cookie)=([^&\s\"']+)"
)
_BEARER = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]+")


def _redactar(texto: str) -> str:
    texto = _BEARER.sub("Bearer ***", texto)
    return _VALOR_SENSIBLE.sub(lambda m: f"{m.group(1)}=***", texto)



class JsonFormatter(logging.Formatter):
    """Una línea JSON por registro, para que Loki indexe nivel y logger."""

    def format(self, record: logging.LogRecord) -> str:
        datos: dict[str, object] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname,
            "logger": record.name,
            "msg": _redactar(record.getMessage()),
        }
        for clave, valor in vars(record).items():
            if clave in _ESTANDAR or clave.startswith("_"):
                continue
            if _CLAVE_SENSIBLE.search(clave):
                datos[clave] = "***"
            elif isinstance(valor, str):
                datos[clave] = _redactar(valor)
            else:
                datos[clave] = valor
        if record.exc_info:
            datos["exc"] = _redactar(self.formatException(record.exc_info))
        return json.dumps(datos, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO", formato: str = "json") -> None:
    handler = logging.StreamHandler(sys.stdout)
    if formato == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)-8s %(name)s %(message)s")
        )
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        handlers=[handler],
        force=True,
    )
