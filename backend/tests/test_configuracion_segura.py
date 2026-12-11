"""Tests de la configuración segura y de la derivación de claves."""
import base64
import hashlib

import pytest
from cryptography.fernet import Fernet

from licitdata.shared.config import (
    Settings,
    errores_configuracion,
    get_settings,
    validar_configuracion,
)
from licitdata.shared.secrets import _material, cifrar, descifrar

_SECRETO_VALIDO = "a" * 40
_SECRETO_OTRO = "b" * 40
_DEFECTO_JWT = "dev-only-secret-change-me-0123456789abcdef0123456789"
_DEFECTO_SECRETS = "dev-secrets-key-change-me-0123456789abcdef"


@pytest.fixture
def entorno(monkeypatch):
    """Aplica variables de entorno y refresca la configuración cacheada."""

    def _aplicar(**variables: str) -> Settings:
        for nombre, valor in variables.items():
            monkeypatch.setenv(nombre.upper(), valor)
        get_settings.cache_clear()
        return get_settings()

    yield _aplicar
    get_settings.cache_clear()


def _produccion_valida(entorno) -> Settings:
    return entorno(
        ENVIRONMENT="production",
        JWT_SECRET=_SECRETO_VALIDO,
        SECRETS_KEY=_SECRETO_OTRO,
        EXPOSE_RESET_LINKS="false",
        COOKIE_SECURE="true",
        APP_PUBLIC_URL="https://licitdata.example.com",
        S3_ACCESS_KEY="acceso-real",
        S3_SECRET_KEY="secreto-real",
        REDIS_URL="redis://redis:6379/0",
        ALLOWED_HOSTS="licitdata.example.com",
    )


def test_produccion_exige_redis(entorno):
    """Sin Redis el cupo de regeneraciones sería por proceso."""
    settings = entorno(
        ENVIRONMENT="production",
        JWT_SECRET=_SECRETO_VALIDO,
        SECRETS_KEY=_SECRETO_OTRO,
        EXPOSE_RESET_LINKS="false",
        COOKIE_SECURE="true",
        APP_PUBLIC_URL="https://licitdata.example.com",
        S3_ACCESS_KEY="acceso-real",
        S3_SECRET_KEY="secreto-real",
        REDIS_URL="",
    )

    errores = errores_configuracion(settings)

    assert any("REDIS_URL" in error for error in errores)


def test_entorno_local_no_exige_secretos(entorno):
    settings = entorno(ENVIRONMENT="local", JWT_SECRET=_SECRETO_VALIDO)

    assert settings.exige_secretos is False
    assert errores_configuracion(settings) == []


def test_entorno_desconocido_exige_secretos(entorno):
    """Un entorno mal escrito no debe relajar la validación."""
    settings = entorno(ENVIRONMENT="produccionn")

    assert settings.exige_secretos is True
    assert errores_configuracion(settings)


def test_bandera_exigir_secretos(entorno):
    settings = entorno(ENVIRONMENT="local", EXIGIR_SECRETOS="true")

    assert settings.exige_secretos is True


def test_produccion_detecta_secretos_por_defecto(entorno):
    settings = entorno(
        ENVIRONMENT="production",
        JWT_SECRET=_DEFECTO_JWT,
        SECRETS_KEY=_DEFECTO_SECRETS,
        EXPOSE_RESET_LINKS="false",
        COOKIE_SECURE="true",
        APP_PUBLIC_URL="https://licitdata.example.com",
        S3_ACCESS_KEY="acceso-real",
        S3_SECRET_KEY="secreto-real",
    )
    errores = errores_configuracion(settings)

    assert any("JWT_SECRET" in error for error in errores)
    assert any("SECRETS_KEY" in error for error in errores)


def test_produccion_detecta_opciones_inseguras(entorno):
    settings = entorno(
        ENVIRONMENT="production",
        JWT_SECRET=_SECRETO_VALIDO,
        SECRETS_KEY=_SECRETO_OTRO,
        EXPOSE_RESET_LINKS="true",
        COOKIE_SECURE="false",
        APP_PUBLIC_URL="http://licitdata.example.com",
        S3_ACCESS_KEY="minioadmin",
        S3_SECRET_KEY="minioadmin123",
    )
    errores = errores_configuracion(settings)

    assert any("EXPOSE_RESET_LINKS" in error for error in errores)
    assert any("COOKIE_SECURE" in error for error in errores)
    assert any("APP_PUBLIC_URL" in error for error in errores)
    assert any("S3_ACCESS_KEY" in error for error in errores)
    assert any("S3_SECRET_KEY" in error for error in errores)


def test_produccion_detecta_secretos_vacios_o_cortos(entorno):
    vacio = entorno(ENVIRONMENT="production", JWT_SECRET="", SECRETS_KEY="")
    errores = errores_configuracion(vacio)

    assert sum("no está definido" in error for error in errores) == 2

    corto = entorno(ENVIRONMENT="production", JWT_SECRET="corto", SECRETS_KEY="corto")
    errores = errores_configuracion(corto)

    assert sum("32 caracteres" in error for error in errores) == 2


def test_produccion_valida_no_reporta_errores(entorno):
    settings = _produccion_valida(entorno)

    assert errores_configuracion(settings) == []
    validar_configuracion(settings)


def test_validar_configuracion_levanta_con_detalle(entorno):
    settings = entorno(ENVIRONMENT="production", JWT_SECRET=_DEFECTO_JWT)

    with pytest.raises(RuntimeError) as exc:
        validar_configuracion(settings)

    assert "JWT_SECRET" in str(exc.value)


def test_tope_por_defecto_de_documento():
    assert Settings(_env_file=None).documento_max_mb == 50


def test_cifrar_y_descifrar_ida_y_vuelta(entorno):
    entorno(ENVIRONMENT="test", SECRETS_KEY=_SECRETO_VALIDO, JWT_SECRET=_SECRETO_OTRO)

    token = cifrar("sk-secreto-1234")

    assert descifrar(token) == "sk-secreto-1234"


def test_descifrar_devuelve_none_si_no_corresponde(entorno):
    entorno(ENVIRONMENT="test", SECRETS_KEY=_SECRETO_VALIDO, JWT_SECRET=_SECRETO_OTRO)

    assert descifrar("no-es-un-token") is None


def test_la_clave_derivada_difiere_de_la_legacy():
    """La derivación HKDF no puede coincidir con el sha256 plano anterior."""
    base = "secreto-" + "z" * 40

    assert _material(base) != hashlib.sha256(base.encode("utf-8")).digest()


def test_descifra_tokens_cifrados_con_la_clave_legacy(entorno):
    """Los valores cifrados antes del cambio siguen siendo legibles."""
    base = "secreto-" + "z" * 40
    entorno(ENVIRONMENT="test", SECRETS_KEY=base, JWT_SECRET=_SECRETO_OTRO)
    legacy = Fernet(base64.urlsafe_b64encode(hashlib.sha256(base.encode("utf-8")).digest()))
    token = legacy.encrypt(b"sk-legado").decode("utf-8")

    assert descifrar(token) == "sk-legado"


def test_la_clave_de_secretos_no_es_la_de_jwt(entorno):
    """Con el mismo secreto base, secretos y JWT derivan material distinto."""
    base = "secreto-" + "z" * 40
    entorno(ENVIRONMENT="test", SECRETS_KEY=base, JWT_SECRET=base)

    assert _material(base) != base.encode("utf-8")
