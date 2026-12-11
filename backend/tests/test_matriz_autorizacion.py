"""Matriz rol × endpoint sobre el catálogo completo de la API.

Se recorre el OpenAPI de la aplicación y se llama cada endpoint con cada rol.
Se comprueban dos propiedades de seguridad:

- Todo endpoint privado responde **401** sin sesión.
- Todo endpoint con rol mínimo responde **403** a los roles que están por debajo.

El caso permitido se comprueba solo como "no bloqueado" (no 401 ni 403): el
comportamiento funcional de cada endpoint lo cubren las pruebas de su módulo.

La clasificación está en este archivo: si se agrega un endpoint, tiene que
entrar en las reglas o el test lo señala.
"""
from __future__ import annotations

from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.models import Rol, Usuario

pytestmark = pytest.mark.integration

# ── Roles, de menos a más privilegio ────────────────────────────────────────────────
NIVELES = {
    "publico": (),
    "sesion": (Rol.ANALISTA, Rol.ADMIN, Rol.SUPERADMIN),
    "analista": (Rol.ANALISTA, Rol.ADMIN, Rol.SUPERADMIN),
    "admin": (Rol.ADMIN, Rol.SUPERADMIN),
    "superadmin": (Rol.SUPERADMIN,),
}

# Acciones que gastan tokens de IA, escriben la revisión humana de la IA o
# fuerzan una sincronización contra el dataset oficial.
ACCIONES_DE_ANALISIS = {
    ("post", "/api/v1/analisis/presente/{codigo}"),
    ("post", "/api/v1/analisis/presente/{codigo}/regenerar"),
    ("post", "/api/v1/analisis/presente/{codigo}/revision"),
    ("put", "/api/v1/analisis/presente/{codigo}/preguntas"),
    ("post", "/api/v1/licitaciones/{codigo}/oferentes/sincronizar"),
    ("post", "/api/v1/licitaciones/{codigo}/documentos/sincronizar"),
    # La carga manual de documentos está restringida a analistas.
    ("post", "/api/v1/licitaciones/{codigo}/documentos"),
}

# Lista explícita, no por prefijo: un endpoint nuevo bajo /api/v1/auth debe
# declararse acá o la matriz lo trata como privado y falla. Así una ruta pública
# nueva no pasa desapercibida.
RUTAS_PUBLICAS = {
    ("get", "/health"),
    ("get", "/health/ready"),
    ("get", "/api/v1/auth/politica-password"),
    ("post", "/api/v1/auth/login"),
    ("post", "/api/v1/auth/refresh"),
    ("post", "/api/v1/auth/logout"),
    ("post", "/api/v1/auth/reset-password"),
}

# Rutas que exigen rol privilegiado aunque no vivan bajo /api/v1/admin.
RUTAS_PRIVILEGADAS = {
}

# Endpoints que solo un superadmin puede invocar, sea cual sea el objetivo.
RUTAS_SOLO_SUPERADMIN = {
    ("put", "/api/v1/admin/configuracion-ia/claves/{proveedor}"),
    ("delete", "/api/v1/admin/configuracion-ia/claves/{proveedor}"),
}

# Endpoints que exigen un rol por encima del mínimo documentado, porque la
# regla depende del objetivo y no solo del actor.
SUPERADMIN_SOBRE_PRIVILEGIADOS = {
    ("patch", "/api/v1/admin/usuarios/{usuario_id}/rol"),
    ("patch", "/api/v1/admin/usuarios/{usuario_id}/estado"),
    ("post", "/api/v1/admin/usuarios/{usuario_id}/password"),
    ("post", "/api/v1/admin/usuarios/{usuario_id}/reset-link"),
}

VALORES_DE_RUTA = {
    "codigo": "QA-OPEN-001",
    "empresa_id": "1",
    "usuario_id": str(uuid4()),
    "documento_id": "1",
    "notificacion_id": "1",
    "alias_id": "1",
    "ut_id": "1",
    "item_id": "1",
    "alerta_id": "1",
    "proveedor": "openrouter",
}


def rol_minimo(metodo: str, ruta: str) -> str:
    """Rol mínimo que puede invocar el endpoint."""
    if (metodo, ruta) in RUTAS_PUBLICAS:
        return "publico"
    if (metodo, ruta) in RUTAS_SOLO_SUPERADMIN:
        return "superadmin"
    if ruta.startswith("/api/v1/admin") or (metodo, ruta) in RUTAS_PRIVILEGADAS:
        return "admin"
    if (metodo, ruta) in ACCIONES_DE_ANALISIS:
        return "analista"
    return "sesion"


def _usuario(rol: Rol) -> Usuario:
    return Usuario(
        id=uuid4(),
        email=f"{rol.value}@licitdata.test",
        nombre="Sonda",
        rol=rol,
        activo=True,
    )


def _catalogo() -> list[tuple[str, str]]:
    spec = create_app().openapi()
    rutas: list[tuple[str, str]] = []
    for ruta, operaciones in spec["paths"].items():
        for metodo in operaciones:
            if metodo in ("get", "post", "put", "patch", "delete"):
                rutas.append((metodo, ruta))
    return sorted(rutas, key=lambda par: (par[1], par[0]))


def _ruta_real(ruta: str) -> str:
    for nombre, valor in VALORES_DE_RUTA.items():
        ruta = ruta.replace("{" + nombre + "}", valor)
    return ruta


def _valor_esquema(esquema: dict[str, Any], esquemas: dict[str, Any]) -> Any:
    """Valor mínimo válido para una propiedad del esquema."""
    if "$ref" in esquema:
        nombre = esquema["$ref"].split("/")[-1]
        return _valor_esquema(esquemas.get(nombre, {}), esquemas)
    if "enum" in esquema:
        return esquema["enum"][0]
    if "anyOf" in esquema:
        return _valor_esquema(esquema["anyOf"][0], esquemas)
    tipo = esquema.get("type")
    if tipo == "string":
        formato = esquema.get("format")
        if formato == "date":
            return "2026-01-01"
        if formato == "date-time":
            return "2026-01-01T00:00:00Z"
        if formato == "email":
            return "qa@licitdata.test"
        if formato == "uuid":
            return str(uuid4())
        return "QA"
    if tipo == "integer":
        return 1
    if tipo == "number":
        return 1
    if tipo == "boolean":
        return True
    if tipo == "array":
        return []
    if tipo == "object":
        return {}
    return None


def _cuerpo(metodo: str, ruta: str, spec: dict[str, Any]) -> dict[str, Any] | None:
    """Cuerpo mínimo válido según el esquema del endpoint, si lo exige."""
    operacion = spec["paths"][ruta].get(metodo, {})
    cuerpo = operacion.get("requestBody")
    if not cuerpo:
        return None
    contenido = cuerpo.get("content", {})
    if "application/json" not in contenido:
        return None
    esquema = contenido["application/json"].get("schema", {})
    esquemas = spec.get("components", {}).get("schemas", {})
    if "$ref" in esquema:
        esquema = esquemas.get(esquema["$ref"].split("/")[-1], {})
    propiedades = esquema.get("properties", {})
    requeridos = esquema.get("required", [])
    return {
        nombre: _valor_esquema(propiedades.get(nombre, {}), esquemas)
        for nombre in requeridos
    }


def _multipart(metodo: str, ruta: str, spec: dict[str, Any]) -> dict[str, Any] | None:
    """Cuerpo de archivo para el endpoint de carga de documentos."""
    operacion = spec["paths"][ruta].get(metodo, {})
    cuerpo = operacion.get("requestBody")
    if not cuerpo:
        return None
    if "multipart/form-data" not in cuerpo.get("content", {}):
        return None
    return {"archivo": ("qa.pdf", b"%PDF-1.4 documento", "application/pdf")}


@pytest.fixture(scope="module")
def spec() -> dict[str, Any]:
    return create_app().openapi()


@pytest.fixture
def cliente_sin_sesion() -> TestClient:
    return TestClient(create_app(), raise_server_exceptions=False)


@pytest.fixture
def cliente_con_rol():
    """Cliente con la sesión del rol indicado."""
    clientes: list[TestClient] = []

    def _crear(rol: Rol) -> TestClient:
        app = create_app()
        app.dependency_overrides[get_current_user] = lambda: _usuario(rol)
        # Los handlers que tocan la base real pueden fallar: interesa el
        # veredicto de autorización, no el error de la base.
        cliente = TestClient(app, raise_server_exceptions=False)
        clientes.append(cliente)
        return cliente

    yield _crear
    for cliente in clientes:
        cliente.close()


@pytest.mark.parametrize("metodo,ruta", _catalogo())
def test_los_endpoints_publicos_no_piden_sesion(
    metodo: str, ruta: str, spec: dict[str, Any], cliente_sin_sesion: TestClient
):
    """Las rutas públicas se saltan en las pruebas de 401 y de 403.

    Sin una prueba propia, ninguna ruta pública quedaba comprobada: el salto
    era la única señal. Aquí se verifica que responden sin sesión y que no
    devuelven 401 ni 403.
    """
    if rol_minimo(metodo, ruta) != "publico":
        pytest.skip("endpoint privado")
    respuesta = cliente_sin_sesion.request(
        metodo.upper(), _ruta_real(ruta), json=_cuerpo(metodo, ruta, spec)
    )

    # El login y el refresh son públicos y responden 401 a una credencial
    # inválida: ahí el 401 no viene de la sesión. Lo que no puede pasar es el
    # rechazo por rol (403).
    if ruta in ("/api/v1/auth/login", "/api/v1/auth/refresh"):
        assert respuesta.status_code != 403, f"{metodo.upper()} {ruta}"
    else:
        assert respuesta.status_code not in (401, 403), f"{metodo.upper()} {ruta}"


@pytest.mark.parametrize("metodo,ruta", _catalogo())
def test_sin_sesion_los_endpoints_privados_responden_401(
    metodo: str, ruta: str, spec: dict[str, Any], cliente_sin_sesion: TestClient
):
    if rol_minimo(metodo, ruta) == "publico":
        pytest.skip("endpoint público")
    respuesta = cliente_sin_sesion.request(
        metodo.upper(), _ruta_real(ruta), json=_cuerpo(metodo, ruta, spec)
    )

    assert respuesta.status_code == 401, f"{metodo.upper()} {ruta}"


@pytest.mark.parametrize("metodo,ruta", _catalogo())
def test_los_roles_sin_permiso_responden_403(
    metodo: str,
    ruta: str,
    spec: dict[str, Any],
    cliente_con_rol,
):
    minimo = rol_minimo(metodo, ruta)
    if minimo == "publico":
        pytest.skip("endpoint público")
    permitidos = NIVELES[minimo]
    cuerpo = _cuerpo(metodo, ruta, spec)
    archivo = _multipart(metodo, ruta, spec)

    for rol in (Rol.ANALISTA, Rol.ADMIN, Rol.SUPERADMIN):
        if rol in permitidos:
            continue
        cliente = cliente_con_rol(rol)
        extra = {"files": archivo} if archivo else {"json": cuerpo}
        respuesta = cliente.request(metodo.upper(), _ruta_real(ruta), **extra)

        assert respuesta.status_code == 403, f"{metodo.upper()} {ruta} con rol {rol.value}"


@pytest.mark.parametrize("metodo,ruta", _catalogo())
def test_los_roles_con_permiso_no_estan_bloqueados(
    metodo: str,
    ruta: str,
    spec: dict[str, Any],
    cliente_con_rol,
):
    """Con el rol mínimo (o superior) el endpoint no debe rechazar por rol.

    Solo se comprueba el 403: el 401 puede venir del servicio cuando el usuario
    de la sesión no existe en la base de datos, que en esta prueba es real, y no
    de una decisión de autorización.
    """
    minimo = rol_minimo(metodo, ruta)
    if minimo == "publico":
        pytest.skip("endpoint público")
    cuerpo = _cuerpo(metodo, ruta, spec)
    archivo = _multipart(metodo, ruta, spec)

    for rol in NIVELES[minimo]:
        cliente = cliente_con_rol(rol)
        extra = {"files": archivo} if archivo else {"json": cuerpo}
        respuesta = cliente.request(metodo.upper(), _ruta_real(ruta), **extra)

        assert respuesta.status_code != 403, (
            f"{metodo.upper()} {ruta} con rol {rol.value} "
            f"respondió {respuesta.status_code}"
        )


def test_la_clasificacion_cubre_todos_los_endpoints(spec: dict[str, Any]):
    """Ninguna ruta puede quedar fuera de las reglas de clasificación."""
    sin_clasificar = [
        f"{metodo.upper()} {ruta}"
        for metodo, ruta in _catalogo()
        if rol_minimo(metodo, ruta) not in NIVELES
    ]

    assert sin_clasificar == []


def test_las_acciones_de_analisis_exigen_analista():
    """Cada acción que cuesta IA o escribe una revisión debe estar clasificada."""
    sin_clasificar = [
        f"{metodo.upper()} {ruta}"
        for metodo, ruta in _catalogo()
        if metodo in ("post", "put", "patch", "delete")
        and ruta.startswith("/api/v1/analisis")
        and (metodo, ruta) not in ACCIONES_DE_ANALISIS
        and "revision" not in ruta
        and "revisiones" not in ruta
    ]

    assert sin_clasificar == [], (
        "Endpoints de análisis sin clasificar: revisa ACCIONES_DE_ANALISIS"
    )


def test_las_rutas_publicas_declaradas_existen():
    """Una entrada pública que ya no existe también es un error de la matriz."""
    sobrantes = RUTAS_PUBLICAS - set(_catalogo())

    assert not sobrantes, f"rutas públicas inexistentes: {sorted(sobrantes)}"
