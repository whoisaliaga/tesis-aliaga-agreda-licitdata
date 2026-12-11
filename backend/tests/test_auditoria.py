"""Unidad de la auditoría de actividad: el registro, su ritmo y su consulta."""
from uuid import uuid4

import pytest

from licitdata.modules.auditoria.application.middleware import RegistroActividad
from licitdata.modules.auditoria.application.service import (
    ACCIONES_AUDITADAS,
    RUTAS_EXCLUIDAS,
    AuditoriaService,
)
from licitdata.modules.identidad.domain.errors import ReglaNegocio


class RepositorioFalso:
    def __init__(self) -> None:
        self.registradas: list[dict] = []
        self.depuraciones: list[int] = []

    def registrar(self, **campos) -> int:
        self.registradas.append(campos)
        return len(self.registradas)

    def listar(self, **kwargs) -> tuple[list, int]:
        return [], 0

    def depurar(self, *, dias: int) -> int:
        self.depuraciones.append(dias)
        return 0


# ── El ritmo de la última actividad ────────────────────────────────────────


def test_la_ultima_actividad_se_escribe_una_vez_por_ventana():
    registro = RegistroActividad(ventana=60)

    assert registro.toca("sesion-1") is True
    assert registro.toca("sesion-1") is False
    assert registro.toca("sesion-2") is True


def test_sin_sesion_no_hay_que_escribir():
    registro = RegistroActividad()

    assert registro.toca(None) is False


def test_el_registro_en_memoria_no_crece_sin_limite():
    registro = RegistroActividad(ventana=60)
    registro._ventana = 60
    for indice in range(6000):
        registro._ultima[f"sesion-{indice}"] = 0.0

    registro.toca("sesion-nueva")

    # El mapa se limpia al pasar el máximo: no queda Sin límite de sesiones.
    assert len(registro._ultima) <= 5001


# ── La lista de acciones ────────────────────────────────────────────────────


def test_la_lista_de_acciones_cubre_lo_que_importa():
    acciones = set(ACCIONES_AUDITADAS.values())

    assert "licitacion_consultada" in acciones
    assert "licitaciones_exportadas" in acciones
    assert "documento_subido" in acciones
    assert "analisis_solicitado" in acciones
    assert "pregunta_respondida" in acciones
    assert "usuario_creado" in acciones


def test_la_busqueda_del_listado_no_se_audita():
    """La búsqueda es el ruido más frecuente y no dice nada del uso."""
    assert ("GET", "/api/v1/licitaciones") not in ACCIONES_AUDITADAS


def test_la_consulta_de_la_auditoria_no_se_audita():
    """Registrar la consulta de la auditoría llenaría la bitácora de ruido."""
    assert "/api/v1/admin/actividad" in RUTAS_EXCLUIDAS
    assert "/api/v1/admin/logs" in RUTAS_EXCLUIDAS


# ── El servicio ─────────────────────────────────────────────────────────────


def test_registrar_una_actividad_devuelve_el_identificador():
    repositorio = RepositorioFalso()
    servicio = AuditoriaService(repositorio)

    identificador = servicio.registrar(
        usuario_id=uuid4(),
        email="ana@example.com",
        accion="licitacion_consultada",
        ip="10.0.0.1",
        user_agent="pytest",
        detalle={"codigo": "QA-OPEN-001"},
    )

    assert identificador == 1
    assert repositorio.registradas[0]["accion"] == "licitacion_consultada"
    assert repositorio.registradas[0]["detalle"] == {"codigo": "QA-OPEN-001"}


def test_registrar_nunca_rompe_la_operacion_que_lo_origino():
    class RepositorioQueFalla(RepositorioFalso):
        def registrar(self, **campos) -> int:
            raise RuntimeError("la base no responde")

    servicio = AuditoriaService(RepositorioQueFalla())

    assert servicio.registrar(usuario_id=None, email=None, accion="prueba") == 0


def test_la_pagina_se_valida():
    servicio = AuditoriaService(RepositorioFalso())

    with pytest.raises(ReglaNegocio):
        servicio.listar(page=0)
    with pytest.raises(ReglaNegocio):
        servicio.listar(page_size=101)


def test_las_acciones_registradas_son_las_de_la_lista():
    servicio = AuditoriaService(RepositorioFalso())

    acciones = servicio.acciones_registradas()

    assert acciones == sorted(set(ACCIONES_AUDITADAS.values()))
    assert acciones == sorted(acciones)


def test_las_rutas_nuevas_de_administracion_se_auditan():
    acciones = set(ACCIONES_AUDITADAS.values())

    assert "ia_clave_guardada" in acciones
    assert "ia_clave_eliminada" in acciones
    assert "criterios_vigilancia_guardados" in acciones


# Rutas admin que cambian estado pero no se registran aquí a propósito.
_ADMIN_SIN_AUDITAR_A_PROPOSITO: set[tuple[str, str]] = {
    # Prueba de conectividad: no cambia nada, solo consulta al proveedor.
    ("POST", "/api/v1/admin/configuracion-ia/probar"),
}


def test_toda_ruta_admin_que_modifica_queda_auditada():
    """Una ruta admin nueva que escribe y no se audita es un hueco silencioso.

    Se recorre el OpenAPI y no `app.routes`: los routers incluidos se montan
    de forma diferida y no aparecen como `APIRoute` en la lista de rutas.
    """
    from licitdata.main import create_app

    rutas = create_app().openapi()["paths"]
    admin = [
        (metodo.upper(), ruta)
        for ruta, operaciones in rutas.items()
        if ruta.startswith("/api/v1/admin/")
        for metodo in operaciones
        if metodo.upper() in {"POST", "PUT", "PATCH", "DELETE"}
    ]
    faltantes = sorted(
        r for r in admin if r not in ACCIONES_AUDITADAS and r not in _ADMIN_SIN_AUDITAR_A_PROPOSITO
    )

    assert admin, "el recorrido no encontró rutas admin: el test no estaría probando nada"
    assert faltantes == []
