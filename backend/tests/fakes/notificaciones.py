"""Dobles de prueba de notificaciones."""
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

from licitdata.modules.notificaciones.domain.models import (
    LicitacionAlerta,
    Notificacion,
    PreferenciaAlerta,
    PreferenciaUsuario,
)


class FakeNotificacionesRepository:
    def __init__(self) -> None:
        self.usuario_id = uuid4()
        self.preferencia_guardada: PreferenciaAlerta | None = None
        self.licitaciones = [
            LicitacionAlerta(
                id=1,
                codigo="TEST-001",
                nombre="Proceso de prueba",
                fecha_cierre=datetime(2026, 10, 30, 5, 0, tzinfo=UTC),
            )
        ]
        self.enviadas: set[tuple] = set()
        self.notificaciones: list[Notificacion] = []
        self.siguiente_id = 1

    def preferencia(self, usuario_id):
        return self.preferencia_guardada or PreferenciaAlerta(
            dias_antes=[5, 3, 1], alcance="ambas", canal="in-app"
        )

    def guardar_preferencia(self, usuario_id, *, dias_antes, alcance, canal):
        self.preferencia_guardada = PreferenciaAlerta(
            dias_antes=list(dias_antes), alcance=alcance, canal=canal
        )
        return self.preferencia_guardada

    def preferencias_de_usuarios(self):
        preferencia = self.preferencia(self.usuario_id)
        return [
            PreferenciaUsuario(
                usuario_id=self.usuario_id,
                dias_antes=preferencia.dias_antes,
                alcance=preferencia.alcance,
                canal=preferencia.canal,
            )
        ]

    def licitaciones_para_alerta(self, usuario_id, dias, alcance):
        preferencia = self.preferencia(usuario_id)
        return self.licitaciones if dias in preferencia.dias_antes else []

    def registrar_alerta(self, usuario_id, licitacion_id, dias, fecha_cierre):
        clave = (usuario_id, licitacion_id, dias, fecha_cierre)
        if clave in self.enviadas:
            return False
        self.enviadas.add(clave)
        return True

    def crear_notificacion(
        self, *, usuario_id, licitacion_id, licitacion_codigo, titulo, mensaje
    ):
        notificacion = Notificacion(
            id=self.siguiente_id,
            licitacion_id=licitacion_id,
            licitacion_codigo=licitacion_codigo,
            tipo="cierre",
            titulo=titulo,
            mensaje=mensaje,
            leida=False,
            created_at=datetime.now(UTC),
        )
        self.notificaciones.append(notificacion)
        self.siguiente_id += 1
        return notificacion.id

    def listar(self, usuario_id, offset, limit):
        total = len(self.notificaciones)
        no_leidas = sum(1 for n in self.notificaciones if not n.leida)
        return self.notificaciones[offset : offset + limit], total, no_leidas

    def contar_no_leidas(self, usuario_id):
        return sum(1 for n in self.notificaciones if not n.leida)

    def marcar_leida(self, usuario_id, notificacion_id):
        for indice, notificacion in enumerate(self.notificaciones):
            if notificacion.id == notificacion_id:
                self.notificaciones[indice] = replace(notificacion, leida=True)
                return True
        return False

    def marcar_todas(self, usuario_id):
        marcadas = 0
        for indice, notificacion in enumerate(self.notificaciones):
            if not notificacion.leida:
                self.notificaciones[indice] = replace(notificacion, leida=True)
                marcadas += 1
        return marcadas
