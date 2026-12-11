"""Dobles de prueba para la vertical de identidad."""
from datetime import UTC, datetime
from uuid import UUID, uuid4

from licitdata.modules.identidad.domain.errors import Conflicto
from licitdata.modules.identidad.domain.models import (
    EventoAuth,
    RefreshToken,
    ResetToken,
    Rol,
    SesionActiva,
    Usuario,
)


class FakeHasher:
    def hash(self, password: str) -> str:
        return f"hash::{password}"

    def verificar(self, password_hash: str, password: str) -> bool:
        return password_hash == f"hash::{password}"

    def verificar_dummy(self, password: str) -> None:
        return None


class FakeNotificador:
    def __init__(self) -> None:
        self.enviados: list[dict] = []

    def enviar_reset(self, *, email: str, token: str, expira_minutos: int) -> None:
        self.enviados.append(
            {"email": email, "token": token, "expira_minutos": expira_minutos}
        )


class FakeIdentidadRepository:
    def __init__(self) -> None:
        self.usuarios: dict[UUID, Usuario] = {}
        self.hashes: dict[UUID, str] = {}
        self.refresh: dict[UUID, RefreshToken] = {}
        self.refresh_por_hash: dict[str, UUID] = {}
        self.resets: dict[UUID, ResetToken] = {}
        self.resets_por_hash: dict[str, UUID] = {}
        self.eventos: list[EventoAuth] = []
        self.actividades: list[tuple[UUID, UUID | None]] = []
        self.mfa_secretos: dict[UUID, str] = {}
        self.mfa_activos: set[UUID] = set()

    # ── Usuarios ─────────────────────────────────────────────────────────────

    def _por_email(self, email: str) -> Usuario | None:
        objetivo = email.strip().lower()
        for usuario in self.usuarios.values():
            if usuario.email == objetivo:
                return usuario
        return None

    def buscar_por_email(self, email: str) -> Usuario | None:
        return self._por_email(email)

    def buscar_por_email_para_login(self, email: str) -> tuple[Usuario, str] | None:
        usuario = self._por_email(email)
        if usuario is None:
            return None
        return usuario, self.hashes[usuario.id]

    # ── MFA ──────────────────────────────────────────────────────────────────

    def mfa_habilitado(self, usuario_id: UUID) -> bool:
        return usuario_id in self.mfa_activos

    def mfa_secreto_cifrado(self, usuario_id: UUID) -> str | None:
        return self.mfa_secretos.get(usuario_id)

    def guardar_mfa_pendiente(self, usuario_id: UUID, secreto_cifrado: str) -> None:
        self.mfa_secretos[usuario_id] = secreto_cifrado
        self.mfa_activos.discard(usuario_id)

    def habilitar_mfa(self, usuario_id: UUID) -> None:
        self.mfa_activos.add(usuario_id)

    def deshabilitar_mfa(self, usuario_id: UUID) -> None:
        self.mfa_activos.discard(usuario_id)
        self.mfa_secretos.pop(usuario_id, None)

    def hash_de(self, usuario_id: UUID) -> str | None:
        return self.hashes.get(usuario_id)

    def buscar_por_id(self, usuario_id: UUID) -> Usuario | None:
        return self.usuarios.get(usuario_id)

    def crear_usuario(
        self, *, email: str, nombre: str, password_hash: str, rol: Rol
    ) -> Usuario:
        if self._por_email(email) is not None:
            raise Conflicto("Ya existe un usuario con ese email")
        usuario = Usuario(
            id=uuid4(), email=email, nombre=nombre, rol=rol, activo=True, ultimo_login=None
        )
        self.usuarios[usuario.id] = usuario
        self.hashes[usuario.id] = password_hash
        return usuario

    def agregar(self, *, email: str, password: str, rol: Rol, activo: bool = True) -> Usuario:
        usuario = self.crear_usuario(
            email=email, nombre=email.split("@")[0], password_hash=f"hash::{password}", rol=rol
        )
        if not activo:
            self.usuarios[usuario.id] = Usuario(
                id=usuario.id,
                email=usuario.email,
                nombre=usuario.nombre,
                rol=usuario.rol,
                activo=False,
                ultimo_login=None,
            )
            usuario = self.usuarios[usuario.id]
        return usuario

    def actualizar_perfil(
        self,
        usuario_id: UUID,
        nombre: str,
        cargo: str | None = None,
        telefono: str | None = None,
        bio: str | None = None,
    ) -> None:
        self._reemplazar(
            self.usuarios[usuario_id],
            nombre=nombre,
            cargo=cargo,
            telefono=telefono,
            bio=bio,
        )

    def actualizar_password(self, usuario_id: UUID, password_hash: str) -> None:
        self.hashes[usuario_id] = password_hash

    def actualizar_avatar(
        self, usuario_id: UUID, avatar_key: str, content_type: str | None
    ) -> None:
        self._reemplazar(
            self.usuarios[usuario_id],
            avatar_key=avatar_key,
            avatar_content_type=content_type,
        )

    def avatar_de(self, usuario_id: UUID) -> tuple[str, str | None] | None:
        usuario = self.usuarios.get(usuario_id)
        if usuario is None or not usuario.avatar_key:
            return None
        return usuario.avatar_key, usuario.avatar_content_type

    def limpiar_avatar(self, usuario_id: UUID) -> None:
        self._reemplazar(
            self.usuarios[usuario_id], avatar_key=None, avatar_content_type=None
        )

    def actualizar_ultimo_login(self, usuario_id: UUID) -> None:
        actual = self.usuarios[usuario_id]
        self.usuarios[usuario_id] = Usuario(
            id=actual.id,
            email=actual.email,
            nombre=actual.nombre,
            rol=actual.rol,
            activo=actual.activo,
            ultimo_login=datetime.now(UTC),
        )

    def _reemplazar(self, usuario: Usuario, **cambios) -> None:
        datos = {
            "id": usuario.id,
            "email": usuario.email,
            "nombre": usuario.nombre,
            "rol": usuario.rol,
            "activo": usuario.activo,
            "ultimo_login": usuario.ultimo_login,
            "cargo": usuario.cargo,
            "telefono": usuario.telefono,
            "bio": usuario.bio,
            "avatar_key": usuario.avatar_key,
            "avatar_content_type": usuario.avatar_content_type,
            "created_at": usuario.created_at,
        }
        datos.update(cambios)
        self.usuarios[usuario.id] = Usuario(**datos)

    def actualizar_estado(self, usuario_id: UUID, activo: bool) -> None:
        self._reemplazar(self.usuarios[usuario_id], activo=activo)

    def actualizar_rol(self, usuario_id: UUID, rol: Rol) -> None:
        self._reemplazar(self.usuarios[usuario_id], rol=rol)

    def listar_usuarios(
        self, search: str | None, offset: int, limit: int
    ) -> tuple[list[Usuario], int]:
        usuarios = sorted(self.usuarios.values(), key=lambda u: u.email)
        if search:
            patron = search.lower()
            usuarios = [
                u
                for u in usuarios
                if patron in u.email.lower() or patron in u.nombre.lower()
            ]
        return usuarios[offset : offset + limit], len(usuarios)

    def contar_superadmins_activos(self) -> int:
        return sum(
            1
            for usuario in self.usuarios.values()
            if usuario.rol is Rol.SUPERADMIN and usuario.activo
        )

    # ── Sesiones ─────────────────────────────────────────────────────────────

    def crear_refresh(
        self,
        *,
        usuario_id: UUID,
        token_hash: str,
        expires_at: datetime,
        user_agent: str | None,
        ip: str | None,
        sesion_id: UUID | None = None,
    ) -> UUID:
        token = RefreshToken(
            id=uuid4(),
            usuario_id=usuario_id,
            expires_at=expires_at,
            revoked_at=None,
            replaced_by=None,
            sesion_id=sesion_id or uuid4(),
        )
        self.refresh[token.id] = token
        self.refresh_por_hash[token_hash] = token.id
        return token.id

    def registrar_actividad(self, usuario_id: UUID, sesion_id: UUID | None) -> None:
        self.actividades.append((usuario_id, sesion_id))

    def buscar_refresh(self, token_hash: str) -> RefreshToken | None:
        token_id = self.refresh_por_hash.get(token_hash)
        return self.refresh.get(token_id) if token_id else None

    def revocar_refresh(self, token_id: UUID, reemplazado_por: UUID | None = None) -> None:
        actual = self.refresh[token_id]
        self.refresh[token_id] = RefreshToken(
            id=actual.id,
            usuario_id=actual.usuario_id,
            expires_at=actual.expires_at,
            revoked_at=datetime.now(UTC),
            replaced_by=reemplazado_por,
        )

    def revocar_refresh_si_activo(self, token_id: UUID) -> bool:
        actual = self.refresh.get(token_id)
        if actual is None or actual.revoked_at is not None:
            return False
        self.revocar_refresh(token_id)
        return True

    def marcar_reemplazo(self, token_id: UUID, reemplazo_id: UUID) -> None:
        actual = self.refresh[token_id]
        self.refresh[token_id] = RefreshToken(
            id=actual.id,
            usuario_id=actual.usuario_id,
            expires_at=actual.expires_at,
            revoked_at=actual.revoked_at,
            replaced_by=reemplazo_id,
        )

    def revocar_sesiones_de(self, usuario_id: UUID) -> None:
        for token in list(self.refresh.values()):
            if token.usuario_id == usuario_id and token.revoked_at is None:
                self.revocar_refresh(token.id)

    def listar_sesiones(self, usuario_id: UUID) -> list[SesionActiva]:
        ahora = datetime.now(UTC)
        return [
            SesionActiva(
                id=t.sesion_id or t.id,
                user_agent="pytest",
                ip="127.0.0.1",
                created_at=ahora,
                expires_at=t.expires_at,
            )
            for t in self.refresh.values()
            if t.usuario_id == usuario_id and t.revoked_at is None and t.expires_at > ahora
        ]

    def revocar_sesion(self, usuario_id: UUID, sesion_id: UUID) -> bool:
        # La sesión se identifica por `sesion_id`, que sobrevive a la rotación.
        tokens = [
            t
            for t in self.refresh.values()
            if (t.sesion_id or t.id) == sesion_id
            and t.usuario_id == usuario_id
            and t.revoked_at is None
        ]
        if not tokens:
            return False
        for token in tokens:
            self.revocar_refresh(token.id)
        return True

    def revocar_sesiones_excepto(self, usuario_id: UUID, conservar_id: UUID) -> int:
        cerradas = 0
        for token in list(self.refresh.values()):
            if (
                token.usuario_id == usuario_id
                and (token.sesion_id or token.id) != conservar_id
                and token.revoked_at is None
            ):
                self.revocar_refresh(token.id)
                cerradas += 1
        return cerradas

    def sesiones_activas(self, usuario_id: UUID) -> int:
        return sum(
            1
            for token in self.refresh.values()
            if token.usuario_id == usuario_id and token.revoked_at is None
        )

    # ── Recuperación ─────────────────────────────────────────────────────────

    def crear_reset(self, *, usuario_id: UUID, token_hash: str, expires_at: datetime) -> None:
        reset = ResetToken(
            id=uuid4(), usuario_id=usuario_id, expires_at=expires_at, used_at=None
        )
        self.resets[reset.id] = reset
        self.resets_por_hash[token_hash] = reset.id

    def buscar_reset(self, token_hash: str) -> ResetToken | None:
        reset_id = self.resets_por_hash.get(token_hash)
        return self.resets.get(reset_id) if reset_id else None

    def marcar_reset_usado(self, token_id: UUID) -> None:
        actual = self.resets[token_id]
        self.resets[token_id] = ResetToken(
            id=actual.id,
            usuario_id=actual.usuario_id,
            expires_at=actual.expires_at,
            used_at=datetime.now(UTC),
        )

    def marcar_reset_usado_si_pendiente(self, token_id: UUID) -> bool:
        actual = self.resets.get(token_id)
        if actual is None or actual.used_at is not None or actual.expires_at <= datetime.now(UTC):
            return False
        self.marcar_reset_usado(token_id)
        return True

    def invalidar_resets_de(self, usuario_id: UUID) -> None:
        for reset in list(self.resets.values()):
            if reset.usuario_id == usuario_id and reset.used_at is None:
                self.marcar_reset_usado(reset.id)

    # ── Auditoría ────────────────────────────────────────────────────────────

    def registrar_evento(
        self,
        *,
        accion: str,
        exito: bool,
        usuario_id: UUID | None = None,
        email: str | None = None,
        ip: str | None = None,
        user_agent: str | None = None,
        detalle: dict | None = None,
    ) -> None:
        self.eventos.append(
            EventoAuth(
                id=len(self.eventos) + 1,
                email=email,
                accion=accion,
                exito=exito,
                ip=ip,
                created_at=datetime.now(UTC),
            )
        )

    def listar_eventos(self, offset: int, limit: int) -> tuple[list[EventoAuth], int]:
        ordenados = sorted(self.eventos, key=lambda e: e.id, reverse=True)
        return ordenados[offset : offset + limit], len(ordenados)
