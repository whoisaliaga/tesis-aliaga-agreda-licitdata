"""Reglas puras de identidad."""
import pytest

from licitdata.modules.identidad.domain.errors import ReglaNegocio
from licitdata.modules.identidad.domain.models import Rol
from licitdata.modules.identidad.domain.politicas import normalizar_email, validar_password
from licitdata.modules.identidad.infrastructure.hasher import Argon2Hasher


class TestJerarquiaDeRoles:
    def test_superadmin_gestiona_todos(self):
        for rol in Rol:
            assert Rol.SUPERADMIN.puede_gestionar(rol)

    def test_admin_gestiona_no_privilegiados(self):
        assert Rol.ADMIN.puede_gestionar(Rol.ANALISTA)
        assert not Rol.ADMIN.puede_gestionar(Rol.ADMIN)
        assert not Rol.ADMIN.puede_gestionar(Rol.SUPERADMIN)

    def test_roles_no_privilegiados_no_gestionan(self):
        assert not Rol.ANALISTA.puede_gestionar(Rol.ANALISTA)

    def test_normaliza_mayusculas(self):
        assert Rol.desde("SuperAdmin") is Rol.SUPERADMIN

    def test_rechaza_rol_desconocido(self):
        with pytest.raises(ValueError):
            Rol.desde("root")


class TestPoliticas:
    def test_email_se_normaliza(self):
        assert normalizar_email("  Ana.Perez@EXAMPLE.COM ") == "ana.perez@example.com"

    @pytest.mark.parametrize("email", ["sin-arroba", "a@b", "", "a@b.c d"])
    def test_email_invalido(self, email):
        with pytest.raises(ReglaNegocio):
            normalizar_email(email)

    def test_password_corta(self):
        with pytest.raises(ReglaNegocio, match="al menos 12"):
            validar_password("corta")

    def test_password_larga(self):
        with pytest.raises(ReglaNegocio, match="no puede superar"):
            validar_password("x" * 129)

    def test_password_valida(self):
        validar_password("ClaveSegura2026")


class TestArgon2:
    def test_roundtrip(self):
        hasher = Argon2Hasher()
        hash_generado = hasher.hash("ClaveSegura2026")

        assert hash_generado != "ClaveSegura2026"
        assert hasher.verificar(hash_generado, "ClaveSegura2026")
        assert not hasher.verificar(hash_generado, "otra-clave")

    def test_hash_invalido_no_explota(self):
        assert not Argon2Hasher().verificar("no-es-un-hash", "x")


class TestPoliticaConfigurable:
    def test_el_minimo_es_configurable(self):
        validar_password("ClaveCorta1", minimo=10)

        with pytest.raises(ReglaNegocio):
            validar_password("ClaveCorta1", minimo=16)

    def test_exige_letras_y_numeros_cuando_se_pide(self):
        with pytest.raises(ReglaNegocio, match="letras y números"):
            validar_password("soloLetrasLargas", requiere_mixta=True)
        with pytest.raises(ReglaNegocio, match="letras y números"):
            validar_password("1234567890123", requiere_mixta=True)

        validar_password("Letras1234567", requiere_mixta=True)

    def test_sin_el_requisito_acepta_solo_letras(self):
        validar_password("soloLetrasLargas")
