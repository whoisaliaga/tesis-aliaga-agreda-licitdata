"""Configuración de IA: cifrado, política de modelos y contrato."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.configuracion_ia.api.router import get_auditor, get_service
from licitdata.modules.configuracion_ia.application.service import (
    MENSAJE_KEY_EN_ENV,
    ConfiguracionIAService,
)
from licitdata.modules.configuracion_ia.domain.models import ConfiguracionIACifrada
from licitdata.modules.configuracion_ia.domain.politica import (
    BASE_URL,
    MODELO_DEFAULT,
    MODELOS_PERMITIDOS,
    PROVEEDOR,
    PROVEEDORES,
)
from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.errors import ReglaNegocio
from licitdata.modules.identidad.domain.models import Rol, Usuario
from licitdata.shared.config import get_settings
from licitdata.shared.secrets import cifrar, descifrar


class FakeConfiguracionIARepository:
    def __init__(self) -> None:
        self.fila: ConfiguracionIACifrada | None = None
        self.guardados: list[dict] = []
        self.claves: dict[str, str] = {}

    def claves_cifradas(self):
        return dict(self.claves)

    def guardar_clave(self, *, proveedor, api_key_cifrada, actualizado_por):
        self.claves[proveedor] = api_key_cifrada

    def borrar_clave(self, proveedor):
        return self.claves.pop(proveedor, None) is not None

    def obtener(self):
        return self.fila

    def guardar(self, *, proveedor, base_url, modelo, api_key_cifrada, actualizado_por):
        self.guardados.append(
            {
                "proveedor": proveedor,
                "base_url": base_url,
                "modelo": modelo,
                "api_key_cifrada": api_key_cifrada,
            }
        )
        self.fila = ConfiguracionIACifrada(
            proveedor=proveedor,
            base_url=base_url,
            modelo=modelo,
            api_key_cifrada=api_key_cifrada,
            actualizado_en=None,
        )
        return self.fila


class RespuestaFalsa:
    def __init__(self, status_code: int = 200) -> None:
        self.status_code = status_code


def test_cifrado_roundtrip():
    token = cifrar("sk-secreto-1234")

    assert token != "sk-secreto-1234"
    assert descifrar(token) == "sk-secreto-1234"
    assert descifrar("no-es-un-token") is None


def test_defaults_sin_configuracion():
    servicio = ConfiguracionIAService(FakeConfiguracionIARepository(), api_key="")
    configuracion = servicio.obtener()

    assert configuracion.proveedor == PROVEEDOR
    assert configuracion.base_url == BASE_URL
    assert configuracion.modelo == MODELO_DEFAULT
    assert configuracion.modelos_disponibles == MODELOS_PERMITIDOS
    assert configuracion.api_key_configurada is False
    assert servicio.credenciales() is None


def test_la_key_sale_del_env_y_se_enmascara():
    servicio = ConfiguracionIAService(
        FakeConfiguracionIARepository(), api_key="sk-secreto-1234"
    )

    configuracion = servicio.obtener()
    credenciales = servicio.credenciales()

    assert configuracion.api_key_configurada is True
    assert configuracion.api_key_mask == "••••1234"
    assert credenciales.api_key == "sk-secreto-1234"
    assert credenciales.base_url == BASE_URL
    assert credenciales.modelo == "MiniMax-M3.1-Flash"


def test_la_key_por_defecto_se_lee_de_minimax_api_key(monkeypatch):
    monkeypatch.setenv("MINIMAX_API_KEY", "sk-env-9876")
    get_settings.cache_clear()

    try:
        servicio = ConfiguracionIAService(FakeConfiguracionIARepository())
    finally:
        get_settings.cache_clear()

    assert servicio.credenciales().api_key == "sk-env-9876"


def test_actualizar_rechaza_una_key_desde_la_interfaz():
    repo = FakeConfiguracionIARepository()
    servicio = ConfiguracionIAService(repo, api_key="sk-env")

    with pytest.raises(ReglaNegocio) as error:
        servicio.actualizar(actor_id=uuid4(), modelo=MODELO_DEFAULT, api_key="sk-otra")

    assert str(error.value) == MENSAJE_KEY_EN_ENV
    assert repo.fila is None


def test_actualizar_guarda_solo_el_modelo():
    repo = FakeConfiguracionIARepository()
    servicio = ConfiguracionIAService(repo, api_key="sk-env")

    configuracion = servicio.actualizar(
        actor_id=uuid4(), modelo=MODELOS_PERMITIDOS[0], api_key=None
    )

    assert configuracion.modelo == MODELOS_PERMITIDOS[0]
    assert repo.fila.proveedor == PROVEEDOR
    assert repo.fila.api_key_cifrada is None


def test_solo_se_permite_minimax_m31_flash():
    assert MODELOS_PERMITIDOS == ("MiniMax-M3.1-Flash",)
    assert MODELO_DEFAULT == "MiniMax-M3.1-Flash"


def test_rechaza_modelos_fuera_de_la_lista():
    servicio = ConfiguracionIAService(FakeConfiguracionIARepository(), api_key="")

    with pytest.raises(ReglaNegocio) as error:
        servicio.actualizar(
            actor_id=uuid4(), modelo="gpt-4o-mini", api_key=None
        )

    assert "Modelo no permitido" in str(error.value)


def test_validaciones():
    servicio = ConfiguracionIAService(FakeConfiguracionIARepository())

    with pytest.raises(ReglaNegocio):
        servicio.actualizar(actor_id=uuid4(), modelo="", api_key=None)


def test_normaliza_un_modelo_antiguo_al_default():
    repo = FakeConfiguracionIARepository()
    repo.fila = ConfiguracionIACifrada(
        proveedor="deepseek",
        base_url="https://api.openai.com/v1",
        modelo="gpt-4o-mini",
        api_key_cifrada=cifrar("sk-viejo"),
        actualizado_en=None,
    )
    servicio = ConfiguracionIAService(repo)

    configuracion = servicio.obtener()

    assert configuracion.proveedor == PROVEEDOR
    assert configuracion.base_url == BASE_URL
    assert configuracion.modelo == MODELO_DEFAULT


def test_probar_sin_key():
    servicio = ConfiguracionIAService(FakeConfiguracionIARepository(), api_key="")

    ok, mensaje = servicio.probar()

    assert ok is False
    assert "MINIMAX_API_KEY" in mensaje


def test_probar_ok(monkeypatch):
    servicio = ConfiguracionIAService(FakeConfiguracionIARepository(), api_key="sk-uno")
    llamadas: list[str] = []

    def falso_get(url, **kwargs):
        llamadas.append(url)
        return RespuestaFalsa(200)

    monkeypatch.setattr(
        "licitdata.modules.configuracion_ia.application.service.httpx.get",
        falso_get,
    )

    assert servicio.probar() == (True, "Conexión correcta con MiniMax")
    assert llamadas == [f"{BASE_URL}/models"]


class FakeAuditor:
    def __init__(self) -> None:
        self.eventos: list[tuple] = []

    def registrar(self, *, accion, exito, actor, proveedor):
        self.eventos.append((accion, exito, proveedor))


_AUDITOR = FakeAuditor()


def _api(rol: Rol = Rol.SUPERADMIN, api_key: str = "sk-secreto-1234"):
    repo = FakeConfiguracionIARepository()
    servicio = ConfiguracionIAService(repo, api_key=api_key)
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: Usuario(
        id=uuid4(), email="ana@example.com", nombre="Ana", rol=rol, activo=True
    )
    app.dependency_overrides[get_service] = lambda: servicio
    app.dependency_overrides[get_auditor] = lambda: _AUDITOR
    return TestClient(app), repo


def test_api_get_put_y_mask(monkeypatch):
    api, repo = _api()

    with api:
        inicial = api.get("/api/v1/admin/configuracion-ia")
        assert inicial.status_code == 200
        assert inicial.json()["baseUrl"] == BASE_URL
        assert inicial.json()["modelosDisponibles"] == list(MODELOS_PERMITIDOS)
        assert inicial.json()["apiKeyConfigurada"] is True
        assert inicial.json()["apiKeyMask"] == "••••1234"
        assert "sk-secreto" not in inicial.text

        guardada = api.put(
            "/api/v1/admin/configuracion-ia",
            json={"modelo": MODELOS_PERMITIDOS[0]},
        )
        assert guardada.status_code == 200
        assert guardada.json()["modelo"] == MODELOS_PERMITIDOS[0]

        con_key = api.put(
            "/api/v1/admin/configuracion-ia",
            json={"modelo": MODELOS_PERMITIDOS[0], "apiKey": "sk-otra"},
        )
        assert con_key.status_code == 400

        rechazada = api.put(
            "/api/v1/admin/configuracion-ia",
            json={"modelo": "gpt-4o-mini"},
        )
        assert rechazada.status_code == 400

        monkeypatch.setattr(
            "licitdata.modules.configuracion_ia.application.service.httpx.get",
            lambda *a, **k: RespuestaFalsa(200),
        )
        assert api.post("/api/v1/admin/configuracion-ia/probar").json()["ok"] is True

        assert repo.fila.api_key_cifrada is None


def test_api_no_admin():
    api, _ = _api(Rol.ANALISTA)

    with api:
        assert api.get("/api/v1/admin/configuracion-ia").status_code == 403
        assert api.put(
            "/api/v1/admin/configuracion-ia",
            json={"modelo": MODELOS_PERMITIDOS[0]},
        ).status_code == 403


# ── Varios proveedores: MiniMax, LLMAPI, OpenRouter y SubQ ─────────────────────

_CLAVES = {"minimax": "sk-mm-1111", "llmapi": "sk-ll-2222", "openrouter": "sk-or-3333"}


def test_lista_los_proveedores_sin_exponer_claves():
    servicio = ConfiguracionIAService(
        FakeConfiguracionIARepository(), claves={"minimax": "sk-mm-1111"}
    )

    proveedores = {p.clave: p for p in servicio.obtener().proveedores}

    assert list(proveedores) == ["minimax", "llmapi", "openrouter", "subq"]
    assert proveedores["minimax"].api_key_configurada is True
    assert proveedores["minimax"].api_key_mask == "••••1111"
    assert proveedores["llmapi"].api_key_configurada is False
    assert proveedores["openrouter"].variable_entorno == "OPENROUTER_API_KEY"
    assert proveedores["subq"].variable_entorno == "SUBQ_API_KEY"


def test_cambiar_a_openrouter_usa_su_key_url_y_parametros():
    repo = FakeConfiguracionIARepository()
    servicio = ConfiguracionIAService(repo, claves=_CLAVES)

    configuracion = servicio.actualizar(
        actor_id=uuid4(),
        modelo="google/gemini-2.5-flash-lite",
        api_key=None,
        proveedor_clave="openrouter",
    )
    credenciales = servicio.credenciales()

    assert configuracion.proveedor == "openrouter"
    assert configuracion.modelo == "google/gemini-2.5-flash-lite"
    assert repo.fila.proveedor == "openrouter"
    assert credenciales.base_url == "https://openrouter.ai/api/v1"
    assert credenciales.api_key == "sk-or-3333"
    assert credenciales.parametros == {"temperature": 0.2}


def test_proveedor_activo_sin_key_no_da_credenciales():
    repo = FakeConfiguracionIARepository()
    servicio = ConfiguracionIAService(repo, claves={"minimax": "sk-mm"})
    servicio.actualizar(
        actor_id=uuid4(),
        modelo="deepseek-v4.1-flash-1017",
        api_key=None,
        proveedor_clave="llmapi",
    )

    assert servicio.credenciales() is None
    ok, mensaje = servicio.probar()
    assert ok is False
    assert "LLMAPI_API_KEY" in mensaje


def test_rechaza_proveedor_desconocido_y_modelo_de_otro_proveedor():
    servicio = ConfiguracionIAService(FakeConfiguracionIARepository(), claves=_CLAVES)

    with pytest.raises(ReglaNegocio) as desconocido:
        servicio.actualizar(
            actor_id=uuid4(), modelo="x", api_key=None, proveedor_clave="otro"
        )
    with pytest.raises(ReglaNegocio) as cruzado:
        servicio.actualizar(
            actor_id=uuid4(),
            modelo="MiniMax-M3.1-Flash",
            api_key=None,
            proveedor_clave="openrouter",
        )

    assert "Proveedor no permitido" in str(desconocido.value)
    assert "Modelo no permitido" in str(cruzado.value)


def test_probar_openrouter_valida_contra_key(monkeypatch):
    repo = FakeConfiguracionIARepository()
    servicio = ConfiguracionIAService(repo, claves=_CLAVES)
    servicio.actualizar(
        actor_id=uuid4(),
        modelo="openai/gpt-6-luna",
        api_key=None,
        proveedor_clave="openrouter",
    )
    llamadas: list[str] = []

    def falso_get(url, **kwargs):
        llamadas.append(url)
        return RespuestaFalsa(200)

    monkeypatch.setattr(
        "licitdata.modules.configuracion_ia.application.service.httpx.get", falso_get
    )

    assert servicio.probar() == (True, "Conexión correcta con OpenRouter")
    assert llamadas == ["https://openrouter.ai/api/v1/key"]


def test_api_put_cambia_de_proveedor():
    api, repo = _api()

    with api:
        respuesta = api.put(
            "/api/v1/admin/configuracion-ia",
            json={"proveedor": "llmapi", "modelo": "gemma-4-31b-it"},
        )
        invalida = api.put(
            "/api/v1/admin/configuracion-ia",
            json={"proveedor": "llmapi", "modelo": "MiniMax-M3.1-Flash"},
        )

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["proveedor"] == "llmapi"
    assert cuerpo["modelosDisponibles"] == ["deepseek-v4.1-flash-1017", "gemma-4-31b-it"]
    assert len(cuerpo["proveedores"]) == len(PROVEEDORES)
    assert repo.fila.proveedor == "llmapi"
    assert invalida.status_code == 400


# ── Modelo híbrido: key desde la interfaz, el .env manda ────────────────


def _get_ok(monkeypatch, status: int = 200) -> list[str]:
    llamadas: list[str] = []

    def falso_get(url, **kwargs):
        llamadas.append(kwargs["headers"]["Authorization"])
        return RespuestaFalsa(status)

    monkeypatch.setattr(
        "licitdata.modules.configuracion_ia.application.service.httpx.get", falso_get
    )
    return llamadas


def test_guardar_clave_la_valida_y_la_guarda_cifrada(monkeypatch):
    llamadas = _get_ok(monkeypatch)
    repo = FakeConfiguracionIARepository()
    servicio = ConfiguracionIAService(repo, claves={})

    configuracion = servicio.guardar_clave(
        actor_id=uuid4(), proveedor_clave="openrouter", api_key=" sk-or-nueva-9999 "
    )

    assert llamadas == ["Bearer sk-or-nueva-9999"]
    assert repo.claves["openrouter"] != "sk-or-nueva-9999"
    assert descifrar(repo.claves["openrouter"]) == "sk-or-nueva-9999"
    estado = {p.clave: p for p in configuracion.proveedores}["openrouter"]
    assert estado.api_key_configurada is True
    assert estado.origen == "interfaz"
    assert estado.api_key_mask == "••••9999"


def test_guardar_clave_invalida_no_guarda_nada(monkeypatch):
    _get_ok(monkeypatch, status=401)
    repo = FakeConfiguracionIARepository()
    servicio = ConfiguracionIAService(repo, claves={})

    with pytest.raises(ReglaNegocio) as error:
        servicio.guardar_clave(
            actor_id=uuid4(), proveedor_clave="llmapi", api_key="sk-mala-12345"
        )

    assert str(error.value) == "La API key no es válida: LLMAPI respondió 401"
    assert repo.claves == {}


def test_la_key_del_env_manda_y_no_se_puede_cambiar_desde_la_interfaz(monkeypatch):
    llamadas = _get_ok(monkeypatch)
    repo = FakeConfiguracionIARepository()
    repo.claves["minimax"] = cifrar("sk-interfaz-0000")
    servicio = ConfiguracionIAService(repo, claves={"minimax": "sk-env-1111"})

    with pytest.raises(ReglaNegocio) as error:
        servicio.guardar_clave(
            actor_id=uuid4(), proveedor_clave="minimax", api_key="sk-otra-2222"
        )

    assert "gestionada por el servidor (MINIMAX_API_KEY)" in str(error.value)
    assert llamadas == []
    assert servicio.credenciales().api_key == "sk-env-1111"
    estado = {p.clave: p for p in servicio.obtener().proveedores}["minimax"]
    assert estado.origen == "env"


def test_sin_env_se_usa_la_key_de_la_interfaz():
    repo = FakeConfiguracionIARepository()
    repo.claves["minimax"] = cifrar("sk-interfaz-0000")
    servicio = ConfiguracionIAService(repo, claves={})

    assert servicio.credenciales().api_key == "sk-interfaz-0000"


def test_borrar_clave_de_la_interfaz():
    repo = FakeConfiguracionIARepository()
    repo.claves["llmapi"] = cifrar("sk-ll-0000")
    servicio = ConfiguracionIAService(repo, claves={})

    configuracion = servicio.borrar_clave(proveedor_clave="llmapi")

    assert repo.claves == {}
    assert {p.clave: p for p in configuracion.proveedores}["llmapi"].api_key_configurada is False


def test_api_claves_solo_superadmin_y_auditadas(monkeypatch):
    _get_ok(monkeypatch)
    _AUDITOR.eventos.clear()
    api_admin, _ = _api(Rol.ADMIN)
    with api_admin:
        assert api_admin.put(
            "/api/v1/admin/configuracion-ia/claves/openrouter", json={"apiKey": "sk-or-12345678"}
        ).status_code == 403
        assert api_admin.delete(
            "/api/v1/admin/configuracion-ia/claves/openrouter"
        ).status_code == 403

    api, repo = _api(Rol.SUPERADMIN)
    with api:
        guardada = api.put(
            "/api/v1/admin/configuracion-ia/claves/openrouter", json={"apiKey": "sk-or-12345678"}
        )
        borrada = api.delete("/api/v1/admin/configuracion-ia/claves/openrouter")

    assert guardada.status_code == 200
    assert "sk-or-12345678" not in guardada.text
    origenes = {p["clave"]: p["origen"] for p in guardada.json()["proveedores"]}
    assert origenes["openrouter"] == "interfaz"
    assert borrada.status_code == 200
    assert repo.claves == {}
    assert _AUDITOR.eventos == [
        ("ia_clave_guardar", True, "openrouter"),
        ("ia_clave_borrar", True, "openrouter"),
    ]
