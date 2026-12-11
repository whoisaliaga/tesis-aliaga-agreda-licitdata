"""Contrato HTTP de identidad con servicio en memoria."""
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.identidad.api.dependencies import get_service
from licitdata.modules.identidad.application.service import IdentidadService
from licitdata.modules.identidad.domain.models import Rol
from licitdata.shared.config import get_settings
from licitdata.shared.security import hash_token

from .fakes.documentos import FakeAlmacenamiento
from .fakes.identidad import FakeHasher, FakeIdentidadRepository, FakeNotificador

PASSWORD = "ClaveSegura2026"


@pytest.fixture
def repo() -> FakeIdentidadRepository:
    return FakeIdentidadRepository()


@pytest.fixture
def notificador() -> FakeNotificador:
    return FakeNotificador()


@pytest.fixture
def service(repo, notificador) -> IdentidadService:
    return IdentidadService(
        repo, FakeHasher(), notificador, get_settings(), FakeAlmacenamiento()
    )


@pytest.fixture
def api(service: IdentidadService):
    app = create_app()
    app.dependency_overrides[get_service] = lambda: service
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def _crear(repo: FakeIdentidadRepository, email: str, rol: Rol = Rol.ANALISTA):
    return repo.agregar(email=email, password=PASSWORD, rol=rol)


def _login(api: TestClient, email: str, password: str = PASSWORD):
    return api.post("/api/v1/auth/login", json={"email": email, "password": password})


class TestLoginApi:
    def test_login_exitoso_deja_cookie_http_only(self, api, repo):
        _crear(repo, "ana@example.com")

        response = _login(api, "ana@example.com")

        assert response.status_code == 200
        body = response.json()
        assert body["accessToken"]
        assert body["usuario"]["email"] == "ana@example.com"
        assert body["usuario"]["rol"] == "analista"
        assert "refreshToken" not in body
        cookie = response.headers["set-cookie"].lower()
        assert "licitdata_refresh=" in cookie
        assert "httponly" in cookie
        assert "samesite=lax" in cookie

    def test_credenciales_invalidas_usan_envelope(self, api, repo):
        _crear(repo, "ana@example.com")

        response = _login(api, "ana@example.com", "incorrecta")

        assert response.status_code == 401
        assert response.json()["error"]["code"] == "invalid_credentials"

    def test_campos_vacios(self, api):
        response = api.post("/api/v1/auth/login", json={"email": "", "password": ""})

        assert response.status_code == 400
        assert response.json()["error"]["code"] == "business_rule"

    def test_rate_limit_tras_cinco_fallos(self, api, repo):
        email = "bruteforce@example.com"
        _crear(repo, email)

        for _ in range(5):
            assert _login(api, email, "incorrecta").status_code == 401

        bloqueado = _login(api, email, "incorrecta")
        assert bloqueado.status_code == 429
        assert bloqueado.json()["error"]["code"] == "rate_limited"

    def test_rate_limit_por_ip_entre_cuentas(self, api):
        """El password spraying cambia de email: la IP también se limita."""
        for indice in range(20):
            assert (
                _login(api, f"spray{indice}@example.com", "incorrecta").status_code
                == 401
            )

        bloqueado = _login(api, "spray-final@example.com", "incorrecta")
        assert bloqueado.status_code == 429
        assert bloqueado.json()["error"]["code"] == "rate_limited"


class TestSesionApi:
    def test_me_requiere_token(self, api):
        response = api.get("/api/v1/usuarios/me")

        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"

    def test_me_devuelve_usuario(self, api, repo):
        _crear(repo, "ana@example.com")
        token = _login(api, "ana@example.com").json()["accessToken"]

        response = api.get(
            "/api/v1/usuarios/me", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 200
        assert response.json()["email"] == "ana@example.com"

    def test_refresh_rota_y_logout_revoca(self, api, repo):
        _crear(repo, "ana@example.com")
        _login(api, "ana@example.com")

        refresco = api.post("/api/v1/auth/refresh")
        assert refresco.status_code == 200
        assert refresco.json()["accessToken"]

        assert api.post("/api/v1/auth/logout").status_code == 204
        assert api.post("/api/v1/auth/refresh").status_code == 401

    def test_refresh_sin_cookie(self, api):
        response = api.post("/api/v1/auth/refresh")

        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"


class TestRecuperacionApi:
    def test_reset_completo_por_api(self, api, repo):
        usuario = _crear(repo, "ana@example.com")
        token = "token-reset"
        repo.crear_reset(
            usuario_id=usuario.id,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + timedelta(minutes=30),
        )

        response = api.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "nuevaPassword": "NuevaClave2026"},
        )

        assert response.status_code == 200
        assert _login(api, "ana@example.com", "NuevaClave2026").status_code == 200
        repetido = api.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "nuevaPassword": "OtraClave2026"},
        )
        assert repetido.status_code == 400
        assert repetido.json()["error"]["code"] == "invalid_token"


class TestAdminApi:
    def test_admin_genera_enlace_de_recuperacion(self, api, repo):
        _crear(repo, "admin@example.com", Rol.ADMIN)
        objetivo = _crear(repo, "ana@example.com", Rol.ANALISTA)
        token = _login(api, "admin@example.com").json()["accessToken"]
        headers = {"Authorization": f"Bearer {token}"}

        respuesta = api.post(
            f"/api/v1/admin/usuarios/{objetivo.id}/reset-link", headers=headers
        )

        assert respuesta.status_code == 200
        url = respuesta.json()["url"]
        assert "/reset-password?token=" in url
        token_reset = url.split("token=", 1)[1]
        reset = api.post(
            "/api/v1/auth/reset-password",
            json={"token": token_reset, "nuevaPassword": "NuevaClave2026"},
        )
        assert reset.status_code == 200
        assert _login(api, "ana@example.com", "NuevaClave2026").status_code == 200

    def test_admin_restablece_password_de_otro(self, api, repo):
        _crear(repo, "admin@example.com", Rol.ADMIN)
        objetivo = _crear(repo, "ana@example.com", Rol.ANALISTA)
        token = _login(api, "admin@example.com").json()["accessToken"]

        respuesta = api.post(
            f"/api/v1/admin/usuarios/{objetivo.id}/password",
            headers={"Authorization": f"Bearer {token}"},
            json={"nuevaPassword": "NuevaClave2026"},
        )

        assert respuesta.status_code == 200
        assert _login(api, "ana@example.com", PASSWORD).status_code == 401
        assert _login(api, "ana@example.com", "NuevaClave2026").status_code == 200

    def test_admin_no_restablece_su_password(self, api, repo):
        admin = _crear(repo, "admin@example.com", Rol.ADMIN)
        token = _login(api, "admin@example.com").json()["accessToken"]

        respuesta = api.post(
            f"/api/v1/admin/usuarios/{admin.id}/password",
            headers={"Authorization": f"Bearer {token}"},
            json={"nuevaPassword": "NuevaClave2026"},
        )

        assert respuesta.status_code == 400

    def test_admin_no_genera_enlace_para_si_mismo(self, api, repo):
        admin = _crear(repo, "admin@example.com", Rol.ADMIN)
        token = _login(api, "admin@example.com").json()["accessToken"]

        respuesta = api.post(
            f"/api/v1/admin/usuarios/{admin.id}/reset-link",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert respuesta.status_code == 400

    def test_analista_no_accede_al_admin(self, api, repo):
        _crear(repo, "ana@example.com", Rol.ANALISTA)
        token = _login(api, "ana@example.com").json()["accessToken"]

        response = api.get(
            "/api/v1/admin/usuarios", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 403
        assert response.json()["error"]["code"] == "forbidden"

    def test_admin_lista_y_crea(self, api, repo):
        _crear(repo, "admin@example.com", Rol.ADMIN)
        token = _login(api, "admin@example.com").json()["accessToken"]
        headers = {"Authorization": f"Bearer {token}"}

        listado = api.get("/api/v1/admin/usuarios", headers=headers)
        assert listado.status_code == 200
        assert listado.json()["totalRecords"] == 1

        creado = api.post(
            "/api/v1/admin/usuarios",
            headers=headers,
            json={
                "email": "nuevo@example.com",
                "nombre": "Nuevo",
                "password": PASSWORD,
                "rol": "analista",
            },
        )
        assert creado.status_code == 201
        assert creado.json()["rol"] == "analista"

    def test_admin_no_crea_privilegiados(self, api, repo):
        _crear(repo, "admin@example.com", Rol.ADMIN)
        token = _login(api, "admin@example.com").json()["accessToken"]

        response = api.post(
            "/api/v1/admin/usuarios",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "email": "root2@example.com",
                "nombre": "Root",
                "password": PASSWORD,
                "rol": "superadmin",
            },
        )

        assert response.status_code == 403

    def test_password_corta_es_regla_de_negocio(self, api, repo):
        _crear(repo, "admin@example.com", Rol.ADMIN)
        token = _login(api, "admin@example.com").json()["accessToken"]

        response = api.post(
            "/api/v1/admin/usuarios",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "email": "nuevo@example.com",
                "nombre": "Nuevo",
                "password": "corta",
                "rol": "analista",
            },
        )

        assert response.status_code == 400
        assert response.json()["error"]["code"] == "business_rule"

    def test_logs_visibles_para_admin(self, api, repo):
        _crear(repo, "admin@example.com", Rol.ADMIN)
        token = _login(api, "admin@example.com").json()["accessToken"]

        response = api.get(
            "/api/v1/admin/logs", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 200
        assert response.json()["totalRecords"] >= 1


class TestErroresYContrato:
    def test_validacion_no_reexpone_password(self, api, repo):
        _crear(repo, "admin@example.com", Rol.ADMIN)
        token = _login(api, "admin@example.com").json()["accessToken"]

        response = api.post(
            "/api/v1/admin/usuarios",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "email": "nuevo@example.com",
                "nombre": "Nuevo",
                "password": "ClaveSecreta123",
            },
        )

        assert response.status_code == 422
        assert "ClaveSecreta123" not in response.text
        assert '"input"' not in response.text

    def test_logs_rechaza_page_size_fuera_de_rango(self, api, repo):
        _crear(repo, "admin@example.com", Rol.ADMIN)
        token = _login(api, "admin@example.com").json()["accessToken"]

        response = api.get(
            "/api/v1/admin/logs?pageSize=150",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 422


class TestPerfilApi:
    def test_actualiza_campos(self, api, repo):
        _crear(repo, "ana@example.com")
        token = _login(api, "ana@example.com").json()["accessToken"]

        respuesta = api.patch(
            "/api/v1/usuarios/me",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "nombre": "Ana María",
                "cargo": "CTO",
                "telefono": "3001234567",
                "bio": "Lidero tecnología",
            },
        )

        assert respuesta.status_code == 200
        assert respuesta.json()["cargo"] == "CTO"
        assert respuesta.json()["bio"] == "Lidero tecnología"

    def test_avatar_subir_ver_y_eliminar(self, api, repo):
        _crear(repo, "ana@example.com")
        token = _login(api, "ana@example.com").json()["accessToken"]
        headers = {"Authorization": f"Bearer {token}"}

        subida = api.post(
            "/api/v1/usuarios/me/avatar",
            headers=headers,
            files={"archivo": ("foto.png", b"png-bytes", "image/png")},
        )
        assert subida.status_code == 200, subida.json()
        assert subida.json()["tieneAvatar"] is True

        descarga = api.get("/api/v1/usuarios/me/avatar", headers=headers)
        assert descarga.status_code == 200
        assert descarga.content == b"png-bytes"

        assert api.delete("/api/v1/usuarios/me/avatar", headers=headers).status_code == 204
        assert api.get("/api/v1/usuarios/me/avatar", headers=headers).status_code == 404

    def test_avatar_formato_invalido(self, api, repo):
        _crear(repo, "ana@example.com")
        token = _login(api, "ana@example.com").json()["accessToken"]

        respuesta = api.post(
            "/api/v1/usuarios/me/avatar",
            headers={"Authorization": f"Bearer {token}"},
            files={"archivo": ("foto.txt", b"texto", "text/plain")},
        )

        assert respuesta.status_code == 400


def test_la_politica_de_password_es_publica_y_refleja_la_configuracion(client):
    respuesta = client.get("/api/v1/auth/politica-password")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"minLength": 12, "requiereMixta": False}


def test_el_rol_usuario_ya_no_existe(api, repo):
    """La API rechaza el rol eliminado en creación y en cambio de rol."""
    _crear(repo, "admin@example.com", Rol.ADMIN)
    token = _login(api, "admin@example.com").json()["accessToken"]
    headers = {"Authorization": f"Bearer {token}"}

    creado = api.post(
        "/api/v1/admin/usuarios",
        headers=headers,
        json={
            "email": "viejo@example.com",
            "nombre": "Viejo",
            "password": PASSWORD,
            "rol": "usuario",
        },
    )

    assert creado.status_code == 400
    assert "Rol inválido" in creado.json()["error"]["message"]
