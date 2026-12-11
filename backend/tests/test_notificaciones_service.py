"""Reglas del servicio de notificaciones y alertas de cierre."""
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from licitdata.modules.identidad.domain.errors import ReglaNegocio
from licitdata.modules.notificaciones.application.service import NotificacionesService
from licitdata.modules.notificaciones.domain.models import (
    LicitacionAlerta,
    PreferenciaAlerta,
    PreferenciaUsuario,
)
from licitdata.shared.errors import NotFoundError


class FakeNotificacionesRepository:
    def __init__(self) -> None:
        self.preferencias: dict = {}
        self.alertas: dict[tuple, LicitacionAlerta] = {}
        self.registradas: set[tuple] = set()
        self.notificaciones: list[dict] = []
        self.existentes: set[int] = set()
        self.leidas: list[int] = []
        self.todas = 0
        self.pagina = ([], 0, 0)

    def preferencia(self, usuario_id):
        return self.preferencias.get(
            usuario_id, PreferenciaAlerta(dias_antes=[5, 3, 1], alcance="ambas", canal="in-app")
        )

    def guardar_preferencia(self, usuario_id, *, dias_antes, alcance, canal):
        preferencia = PreferenciaAlerta(
            dias_antes=list(dias_antes), alcance=alcance, canal=canal
        )
        self.preferencias[usuario_id] = preferencia
        return preferencia

    def preferencias_de_usuarios(self):
        return [
            PreferenciaUsuario(
                usuario_id=usuario_id,
                dias_antes=preferencia.dias_antes,
                alcance=preferencia.alcance,
                canal=preferencia.canal,
            )
            for usuario_id, preferencia in self.preferencias.items()
        ]

    def licitaciones_para_alerta(self, usuario_id, dias, alcance):
        return [
            licitacion
            for (uid, dia, _), licitacion in self.alertas.items()
            if uid == usuario_id and dia == dias
        ]

    def registrar_alerta(self, usuario_id, licitacion_id, dias, fecha_cierre):
        clave = (usuario_id, licitacion_id, dias)
        if clave in self.registradas:
            return False
        self.registradas.add(clave)
        return True

    def crear_notificacion(self, **datos):
        self.notificaciones.append(datos)
        return len(self.notificaciones)

    def listar(self, usuario_id, offset, limit):
        return self.pagina

    def contar_no_leidas(self, usuario_id):
        return len(self.notificaciones)

    def marcar_leida(self, usuario_id, notificacion_id):
        if notificacion_id not in self.existentes or notificacion_id in self.leidas:
            return False
        return True

    def marcar_todas(self, usuario_id):
        return self.todas


def licitacion(id: int = 1, dias: int = 5) -> LicitacionAlerta:
    return LicitacionAlerta(
        id=id,
        codigo=f"QA-{id}",
        nombre=f"Proceso {id}",
        fecha_cierre=datetime(2030, 1, dias, 17, tzinfo=UTC),
    )


def test_actualizar_preferencia_ordena_y_deduplica():
    repo = FakeNotificacionesRepository()
    servicio = NotificacionesService(repo)
    usuario = uuid4()

    preferencia = servicio.actualizar_preferencia(
        usuario, dias_antes=[1, 5, 1, 3], alcance="seguidas"
    )

    assert preferencia.dias_antes == [5, 3, 1]
    assert preferencia.alcance == "seguidas"
    assert preferencia.canal == "in-app"


@pytest.mark.parametrize("dias", [[], [0], [2], [15], [1, 99]])
def test_rechaza_dias_invalidos(dias):
    servicio = NotificacionesService(FakeNotificacionesRepository())

    with pytest.raises(ReglaNegocio):
        servicio.actualizar_preferencia(uuid4(), dias_antes=dias, alcance="ambas")


def test_rechaza_alcance_y_canal_invalidos():
    servicio = NotificacionesService(FakeNotificacionesRepository())
    usuario = uuid4()

    with pytest.raises(ReglaNegocio):
        servicio.actualizar_preferencia(usuario, dias_antes=[5], alcance="otra")

    with pytest.raises(ReglaNegocio):
        servicio.actualizar_preferencia(
            usuario, dias_antes=[5], alcance="ambas", canal="email"
        )


def test_generar_alertas_crea_notificaciones_y_evita_duplicados():
    repo = FakeNotificacionesRepository()
    usuario = uuid4()
    repo.preferencias[usuario] = PreferenciaAlerta(
        dias_antes=[5, 1], alcance="ambas", canal="in-app"
    )
    repo.alertas[(usuario, 5, "ambas")] = licitacion(1, 5)
    repo.alertas[(usuario, 1, "ambas")] = licitacion(2, 1)
    servicio = NotificacionesService(repo)

    assert servicio.generar_alertas() == 2
    assert servicio.generar_alertas() == 0

    titulos = [notificacion["titulo"] for notificacion in repo.notificaciones]
    assert any(titulo.startswith("Cierra en 5 días:") for titulo in titulos)
    assert any(titulo.startswith("Cierra en 1 día:") for titulo in titulos)
    assert "en 1 días" not in " ".join(
        notificacion["mensaje"] for notificacion in repo.notificaciones
    )


def test_listar_valida_paginacion():
    servicio = NotificacionesService(FakeNotificacionesRepository())

    with pytest.raises(ReglaNegocio):
        servicio.listar(uuid4(), page=0, page_size=20)
    with pytest.raises(ReglaNegocio):
        servicio.listar(uuid4(), page=1, page_size=0)
    with pytest.raises(ReglaNegocio):
        servicio.listar(uuid4(), page=1, page_size=101)


def test_listar_calcula_offset():
    repo = FakeNotificacionesRepository()
    recibido: dict = {}

    def listar(usuario_id, offset, limit):
        recibido["offset"] = offset
        recibido["limit"] = limit
        return [], 0, 0

    repo.listar = listar
    servicio = NotificacionesService(repo)

    servicio.listar(uuid4(), page=3, page_size=10)

    assert recibido == {"offset": 20, "limit": 10}


def test_marcar_leida_inexistente():
    repo = FakeNotificacionesRepository()
    servicio = NotificacionesService(repo)

    with pytest.raises(NotFoundError):
        servicio.marcar_leida(uuid4(), 99)


def test_marcar_todas_delega():
    repo = FakeNotificacionesRepository()
    repo.todas = 7

    assert NotificacionesService(repo).marcar_todas(uuid4()) == 7
