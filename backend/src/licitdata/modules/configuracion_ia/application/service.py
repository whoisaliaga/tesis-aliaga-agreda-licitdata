"""Caso de uso de configuración de IA."""
import logging
from collections.abc import Mapping
from uuid import UUID

import httpx

from licitdata.modules.identidad.domain.errors import ReglaNegocio
from licitdata.shared.config import get_settings
from licitdata.shared.secrets import cifrar, descifrar

from ...ia.domain.models import CredencialesIA
from ..domain.models import ConfiguracionIA, EstadoProveedor
from ..domain.politica import PROVEEDOR_DEFAULT, PROVEEDORES, Proveedor, proveedor
from .ports import ConfiguracionIARepository

logger = logging.getLogger("licitdata.configuracion_ia")

MENSAJE_KEY_EN_ENV = (
    "La API key no se envía con la configuración: usá Validar y guardar"
)
ORIGEN_ENV = "env"
ORIGEN_INTERFAZ = "interfaz"


def _claves_del_entorno() -> dict[str, str]:
    settings = get_settings()
    return {
        "minimax": settings.minimax_api_key,
        "llmapi": settings.llmapi_api_key,
        "openrouter": settings.openrouter_api_key,
        "subq": settings.subq_api_key,
    }


class ConfiguracionIAService:
    """Modelo híbrido de keys: la del `.env` manda; si no hay, la de la interfaz.

    La key de la interfaz se guarda cifrada con `SECRETS_KEY`, solo después de
    validarla contra el proveedor. Nunca vuelve a exponerse completa.
    """

    def __init__(
        self,
        repository: ConfiguracionIARepository,
        api_key: str | None = None,
        *,
        claves: Mapping[str, str] | None = None,
    ) -> None:
        self._repo = repository
        crudas = dict(claves) if claves is not None else _claves_del_entorno()
        if api_key is not None:
            crudas[PROVEEDOR_DEFAULT] = api_key
        self._claves_env = {k: v.strip() for k, v in crudas.items() if v and v.strip()}

    def _claves(self) -> dict[str, tuple[str, str]]:
        """Key efectiva por proveedor con su origen: el `.env` manda."""
        efectivas: dict[str, tuple[str, str]] = {}
        for proveedor_clave, cifrada in self._repo.claves_cifradas().items():
            clave = descifrar(cifrada)
            if clave:
                efectivas[proveedor_clave] = (clave, ORIGEN_INTERFAZ)
        for proveedor_clave, clave in self._claves_env.items():
            efectivas[proveedor_clave] = (clave, ORIGEN_ENV)
        return efectivas

    def _activo(self) -> tuple[Proveedor, str]:
        fila = self._repo.obtener()
        actual = proveedor(fila.proveedor if fila else None)
        modelo = fila.modelo if fila and fila.modelo in actual.modelos else actual.modelo_default
        return actual, modelo

    def obtener(self) -> ConfiguracionIA:
        fila = self._repo.obtener()
        actual, modelo = self._activo()
        claves = self._claves()
        clave = claves.get(actual.clave, (None, None))[0]
        return ConfiguracionIA(
            proveedor=actual.clave,
            base_url=actual.base_url,
            modelo=modelo,
            api_key_configurada=clave is not None,
            api_key_mask=self._mascara(clave),
            actualizado_en=fila.actualizado_en if fila else None,
            modelos_disponibles=actual.modelos,
            proveedores=tuple(
                EstadoProveedor(
                    clave=p.clave,
                    nombre=p.nombre,
                    base_url=p.base_url,
                    variable_entorno=p.variable_entorno,
                    modelos=p.modelos,
                    api_key_configurada=p.clave in claves,
                    api_key_mask=self._mascara(claves.get(p.clave, (None, None))[0]),
                    origen=claves.get(p.clave, (None, None))[1],
                )
                for p in PROVEEDORES.values()
            ),
        )

    def credenciales(self) -> CredencialesIA | None:
        """Uso interno: nunca se expone por HTTP."""
        actual, modelo = self._activo()
        clave = self._claves().get(actual.clave, (None, None))[0]
        if clave is None:
            return None
        return CredencialesIA(
            base_url=actual.base_url,
            modelo=modelo,
            api_key=clave,
            parametros=dict(actual.parametros),
        )

    def actualizar(
        self,
        *,
        actor_id: UUID,
        modelo: str,
        api_key: str | None,
        proveedor_clave: str | None = None,
    ) -> ConfiguracionIA:
        if api_key is not None and api_key.strip():
            raise ReglaNegocio(MENSAJE_KEY_EN_ENV)

        if proveedor_clave is not None and proveedor_clave not in PROVEEDORES:
            raise ReglaNegocio(
                "Proveedor no permitido. Opciones: " + ", ".join(PROVEEDORES)
            )
        elegido = (
            PROVEEDORES[proveedor_clave] if proveedor_clave else self._activo()[0]
        )

        modelo = (modelo or "").strip()
        if not modelo:
            raise ReglaNegocio("El modelo es obligatorio")
        if modelo not in elegido.modelos:
            raise ReglaNegocio(
                "Modelo no permitido. Opciones: " + ", ".join(elegido.modelos)
            )

        # La columna cifrada queda como estaba: ya no se lee ni se escribe.
        existente = self._repo.obtener()
        self._repo.guardar(
            proveedor=elegido.clave,
            base_url=elegido.base_url,
            modelo=modelo,
            api_key_cifrada=existente.api_key_cifrada if existente else None,
            actualizado_por=actor_id,
        )
        return self.obtener()

    def probar(self) -> tuple[bool, str]:
        actual, _ = self._activo()
        clave = self._claves().get(actual.clave, (None, None))[0]
        if clave is None:
            return False, (
                f"Cargá la API key de {actual.nombre} con Validar y guardar, "
                f"o en {actual.variable_entorno} del archivo .env"
            )
        return self._probar_clave(actual, clave)

    def guardar_clave(
        self, *, actor_id: UUID, proveedor_clave: str, api_key: str
    ) -> ConfiguracionIA:
        """Valida la key contra el proveedor y solo entonces la guarda cifrada."""
        elegido = self._proveedor_o_error(proveedor_clave)
        if elegido.clave in self._claves_env:
            raise ReglaNegocio(
                f"La key de {elegido.nombre} está gestionada por el servidor "
                f"({elegido.variable_entorno}); no se puede cambiar desde la interfaz"
            )
        clave = (api_key or "").strip()
        if len(clave) < 8:
            raise ReglaNegocio("La API key es obligatoria")
        ok, mensaje = self._probar_clave(elegido, clave)
        if not ok:
            raise ReglaNegocio(f"La API key no es válida: {mensaje}")
        self._repo.guardar_clave(
            proveedor=elegido.clave,
            api_key_cifrada=cifrar(clave),
            actualizado_por=actor_id,
        )
        return self.obtener()

    def borrar_clave(self, *, proveedor_clave: str) -> ConfiguracionIA:
        elegido = self._proveedor_o_error(proveedor_clave)
        if elegido.clave in self._claves_env:
            raise ReglaNegocio(
                f"La key de {elegido.nombre} está gestionada por el servidor "
                f"({elegido.variable_entorno}); se quita desde el archivo .env"
            )
        self._repo.borrar_clave(elegido.clave)
        return self.obtener()

    @staticmethod
    def _proveedor_o_error(proveedor_clave: str) -> Proveedor:
        if proveedor_clave not in PROVEEDORES:
            raise ReglaNegocio(
                "Proveedor no permitido. Opciones: " + ", ".join(PROVEEDORES)
            )
        return PROVEEDORES[proveedor_clave]

    @staticmethod
    def _probar_clave(actual: Proveedor, clave: str) -> tuple[bool, str]:
        try:
            respuesta = httpx.get(
                actual.url_prueba,
                headers={"Authorization": f"Bearer {clave}"},
                timeout=15,
            )
        except Exception as exc:
            logger.warning("Prueba de IA falló", exc_info=True)
            return False, f"No fue posible conectar: {str(exc)[:200]}"

        if respuesta.status_code == 200:
            return True, f"Conexión correcta con {actual.nombre}"
        return False, f"{actual.nombre} respondió {respuesta.status_code}"

    @staticmethod
    def _mascara(clave: str | None) -> str | None:
        if not clave:
            return None
        if len(clave) <= 4:
            return "••••"
        return f"••••{clave[-4:]}"
