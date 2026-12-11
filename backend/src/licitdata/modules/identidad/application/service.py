"""Casos de uso de identidad."""
import hashlib
import logging
from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from licitdata.shared import totp
from licitdata.shared.config import Settings
from licitdata.shared.errors import NotFoundError
from licitdata.shared.secrets import cifrar, descifrar
from licitdata.shared.security import (
    crear_access_token,
    crear_mfa_token,
    decodificar_mfa_token,
    hash_token,
    nuevo_token_opaco,
)
from licitdata.shared.storage import Almacenamiento

from ..domain.errors import (
    CredencialesInvalidas,
    NoAutenticado,
    PermisoDenegado,
    ReglaNegocio,
    TokenInvalido,
)
from ..domain.models import DesafioMFA, EventoAuth, Rol, SesionActiva, Usuario
from ..domain.politicas import normalizar_email, validar_nombre, validar_password
from .ports import IdentidadRepository, Notificador, PasswordHasher

logger = logging.getLogger("licitdata.identidad")

AVATAR_MAX_BYTES = 2 * 1024 * 1024
AVATAR_TIPOS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def _opcional(valor: str | None, maximo: int, etiqueta: str) -> str | None:
    limpio = (valor or "").strip()
    if not limpio:
        return None
    if len(limpio) > maximo:
        raise ReglaNegocio(f"{etiqueta} no puede superar {maximo} caracteres")
    return limpio


@dataclass(frozen=True, slots=True)
class SesionEmitida:
    access_token: str
    refresh_token: str
    refresh_id: UUID
    refresh_expira: datetime
    usuario: Usuario
    # Identidad de la sesión: sobrevive a la rotación del refresh token y es
    # la que se muestra y se revoca desde el perfil.
    sesion_id: UUID


class IdentidadService:
    def __init__(
        self,
        repository: IdentidadRepository,
        hasher: PasswordHasher,
        notificador: Notificador,
        settings: Settings,
        almacenamiento: Almacenamiento | None = None,
    ) -> None:
        self._repo = repository
        self._hasher = hasher
        self._notificador = notificador
        self._settings = settings
        self._almacenamiento = almacenamiento

    @property
    def reset_token_minutes(self) -> int:
        return self._settings.reset_token_minutes

    # ── Autenticación ────────────────────────────────────────────────────────

    def login(
        self, *, email: str, password: str, ip: str | None, user_agent: str | None
    ) -> SesionEmitida | DesafioMFA:
        email_normalizado = (email or "").strip().lower()
        credenciales = self._repo.buscar_por_email_para_login(email_normalizado)

        if credenciales is None:
            self._hasher.verificar_dummy(password)
            self._auditar(
                "login", False, email=email_normalizado, ip=ip, user_agent=user_agent
            )
            raise CredencialesInvalidas("Credenciales inválidas")

        usuario, password_hash = credenciales
        password_ok = self._hasher.verificar(password_hash, password)

        if not password_ok or not usuario.activo:
            self._auditar(
                "login",
                False,
                usuario_id=usuario.id,
                email=usuario.email,
                ip=ip,
                user_agent=user_agent,
            )
            raise CredencialesInvalidas("Credenciales inválidas")

        if self._repo.mfa_habilitado(usuario.id):
            self._auditar(
                "login_mfa_desafio",
                True,
                usuario_id=usuario.id,
                email=usuario.email,
                ip=ip,
                user_agent=user_agent,
            )
            return DesafioMFA(
                challenge=crear_mfa_token(usuario_id=str(usuario.id))
            )

        self._repo.actualizar_ultimo_login(usuario.id)
        self._auditar(
            "login",
            True,
            usuario_id=usuario.id,
            email=usuario.email,
            ip=ip,
            user_agent=user_agent,
        )
        return self._emitir_sesion(usuario, ip=ip, user_agent=user_agent)

    def login_mfa(
        self,
        *,
        challenge: str,
        codigo: str,
        ip: str | None,
        user_agent: str | None,
    ) -> SesionEmitida:
        identificado = decodificar_mfa_token(challenge)
        if identificado is None:
            raise NoAutenticado("Sesión expirada")
        try:
            usuario_id = UUID(identificado)
        except ValueError as exc:
            raise NoAutenticado("Sesión expirada") from exc

        usuario = self._repo.buscar_por_id(usuario_id)
        if usuario is None or not usuario.activo:
            raise NoAutenticado("Sesión expirada")

        secreto_cifrado = self._repo.mfa_secreto_cifrado(usuario.id)
        secreto = descifrar(secreto_cifrado) if secreto_cifrado else None
        if not secreto or not totp.verificar(secreto, codigo):
            self._auditar(
                "login_mfa",
                False,
                usuario_id=usuario.id,
                email=usuario.email,
                ip=ip,
                user_agent=user_agent,
            )
            raise CredencialesInvalidas("Código inválido")

        self._repo.actualizar_ultimo_login(usuario.id)
        self._auditar(
            "login_mfa",
            True,
            usuario_id=usuario.id,
            email=usuario.email,
            ip=ip,
            user_agent=user_agent,
        )
        return self._emitir_sesion(usuario, ip=ip, user_agent=user_agent)

    # ── Segundo factor ───────────────────────────────────────────────────────

    def mfa_habilitado(self, usuario_id: UUID) -> bool:
        return self._repo.mfa_habilitado(usuario_id)

    def configurar_mfa(self, *, usuario_id: UUID) -> tuple[str, str]:
        usuario = self._repo.buscar_por_id(usuario_id)
        if usuario is None:
            raise NotFoundError("Usuario no encontrado")
        secreto = totp.generar_secreto()
        self._repo.guardar_mfa_pendiente(usuario_id, cifrar(secreto))
        uri = totp.provisioning_uri(secreto, email=usuario.email)
        return secreto, uri

    def confirmar_mfa(self, *, usuario_id: UUID, codigo: str) -> None:
        secreto_cifrado = self._repo.mfa_secreto_cifrado(usuario_id)
        secreto = descifrar(secreto_cifrado) if secreto_cifrado else None
        if not secreto or not totp.verificar(secreto, codigo):
            raise ReglaNegocio("Código inválido")
        self._repo.habilitar_mfa(usuario_id)
        self._auditar("mfa_habilitado", True, usuario_id=usuario_id)

    def deshabilitar_mfa(self, *, usuario_id: UUID, password: str) -> None:
        password_hash = self._repo.hash_de(usuario_id)
        if password_hash is None or not self._hasher.verificar(password_hash, password):
            raise CredencialesInvalidas("Credenciales inválidas")
        self._repo.deshabilitar_mfa(usuario_id)
        self._repo.revocar_sesiones_de(usuario_id)
        self._auditar("mfa_deshabilitado", True, usuario_id=usuario_id)

    def refresh(
        self, *, token: str | None, ip: str | None, user_agent: str | None
    ) -> SesionEmitida:
        if not token:
            raise NoAutenticado("Sesión expirada")

        fila = self._repo.buscar_refresh(hash_token(token))
        if fila is None:
            raise NoAutenticado("Sesión expirada")

        ahora = datetime.now(UTC)

        if fila.revoked_at is not None:
            # Solo es reutilización si el token fue reemplazado por rotación.
            # Un logout o un cambio de contraseña lo revoca sin reemplazo.
            if fila.replaced_by is not None:
                dentro_de_gracia = (
                    ahora - fila.revoked_at
                ).total_seconds() <= self._settings.refresh_reuse_grace_seconds
                if not dentro_de_gracia:
                    self._repo.revocar_sesiones_de(fila.usuario_id)
                    self._auditar(
                        "refresh_reuse",
                        False,
                        usuario_id=fila.usuario_id,
                        ip=ip,
                        user_agent=user_agent,
                    )
            raise NoAutenticado("Sesión expirada")

        if fila.expires_at <= ahora:
            raise NoAutenticado("Sesión expirada")

        usuario = self._repo.buscar_por_id(fila.usuario_id)
        if usuario is None or not usuario.activo:
            raise NoAutenticado("Sesión expirada")

        # Revocación atómica: solo un refresco concurrente gana la carrera.
        if not self._repo.revocar_refresh_si_activo(fila.id):
            raise NoAutenticado("Sesión expirada")

        nueva = self._emitir_sesion(
            usuario, ip=ip, user_agent=user_agent, sesion_id=fila.sesion_id
        )
        self._repo.marcar_reemplazo(fila.id, nueva.refresh_id)
        return nueva

    def logout(self, *, token: str | None, ip: str | None, user_agent: str | None) -> None:
        if token:
            fila = self._repo.buscar_refresh(hash_token(token))
            if fila is not None:
                self._repo.revocar_refresh(fila.id)
                self._auditar(
                    "logout",
                    True,
                    usuario_id=fila.usuario_id,
                    ip=ip,
                    user_agent=user_agent,
                )

    # ── Recuperación ─────────────────────────────────────────────────────────

    def olvide_password(self, *, email: str, ip: str | None) -> None:
        email_normalizado = normalizar_email(email)
        usuario = self._repo.buscar_por_email(email_normalizado)

        # Respuesta idéntica exista o no el email: no se filtra qué cuentas existen.
        if usuario is None or not usuario.activo:
            self._auditar("forgot_password", False, email=email_normalizado, ip=ip)
            return

        token = nuevo_token_opaco()
        expira = datetime.now(UTC) + timedelta(
            minutes=self._settings.reset_token_minutes
        )
        self._repo.invalidar_resets_de(usuario.id)
        self._repo.crear_reset(
            usuario_id=usuario.id, token_hash=hash_token(token), expires_at=expira
        )
        try:
            self._notificador.enviar_reset(
                email=usuario.email,
                token=token,
                expira_minutos=self._settings.reset_token_minutes,
            )
        except Exception:
            # Un fallo de entrega no debe ser observable ni romper la respuesta.
            logger.exception("No se pudo enviar el correo de recuperación")
        self._auditar("forgot_password", True, usuario_id=usuario.id, email=usuario.email, ip=ip)

    def crear_reset_admin(
        self, *, actor: Usuario, usuario_id: UUID
    ) -> tuple[str, datetime]:
        self._requiere_admin(actor)
        objetivo = self._objetivo(usuario_id, actor)

        if objetivo.id == actor.id:
            raise ReglaNegocio(
                "No puedes generar un enlace para tu propia cuenta; usa tu perfil"
            )
        if not actor.rol.puede_gestionar(objetivo.rol):
            raise PermisoDenegado("No puedes gestionar a este usuario")
        if not objetivo.activo:
            raise ReglaNegocio("El usuario está inactivo")

        token = nuevo_token_opaco()
        expira = datetime.now(UTC) + timedelta(
            minutes=self._settings.reset_token_minutes
        )
        self._repo.invalidar_resets_de(objetivo.id)
        self._repo.crear_reset(
            usuario_id=objetivo.id,
            token_hash=hash_token(token),
            expires_at=expira,
        )
        self._auditar(
            "admin_reset_link",
            True,
            usuario_id=actor.id,
            email=actor.email,
            detalle={"objetivo": objetivo.email},
        )
        url = f"{self._settings.app_public_url}/reset-password?token={token}"
        return url, expira

    def restablecer_password_admin(
        self, *, actor: Usuario, usuario_id: UUID, nueva_password: str
    ) -> Usuario:
        self._requiere_admin(actor)
        objetivo = self._objetivo(usuario_id, actor)

        if objetivo.id == actor.id:
            raise ReglaNegocio(
                "No puedes restablecer tu propia contraseña desde administración"
            )
        if not actor.rol.puede_gestionar(objetivo.rol):
            raise PermisoDenegado("No puedes gestionar a este usuario")
        if not objetivo.activo:
            raise ReglaNegocio("El usuario está inactivo")

        self._validar_password(nueva_password)
        self._repo.actualizar_password(objetivo.id, self._hasher.hash(nueva_password))
        self._repo.invalidar_resets_de(objetivo.id)
        self._repo.revocar_sesiones_de(objetivo.id)
        self._auditar(
            "admin_reset_password",
            True,
            usuario_id=actor.id,
            email=actor.email,
            detalle={"objetivo": objetivo.email},
        )
        return self._objetivo(objetivo.id, actor)

    def restablecer_password(self, *, token: str, nueva_password: str, ip: str | None) -> None:
        self._validar_password(nueva_password)
        fila = self._repo.buscar_reset(hash_token(token))

        if (
            fila is None
            or fila.used_at is not None
            or fila.expires_at <= datetime.now(UTC)
        ):
            self._auditar("reset_password", False, ip=ip)
            raise TokenInvalido("Token inválido, expirado o ya utilizado")

        # Consumo atómico: dos peticiones concurrentes no pueden reutilizar el token.
        if not self._repo.marcar_reset_usado_si_pendiente(fila.id):
            raise TokenInvalido("Token inválido, expirado o ya utilizado")

        password_hash = self._hasher.hash(nueva_password)
        self._repo.actualizar_password(fila.usuario_id, password_hash)
        self._repo.invalidar_resets_de(fila.usuario_id)
        self._repo.revocar_sesiones_de(fila.usuario_id)
        self._auditar("reset_password", True, usuario_id=fila.usuario_id, ip=ip)

    # ── Perfil ───────────────────────────────────────────────────────────────

    def obtener_usuario(self, usuario_id: UUID) -> Usuario | None:
        return self._repo.buscar_por_id(usuario_id)

    def actualizar_perfil(
        self,
        *,
        usuario_id: UUID,
        nombre: str,
        cargo: str | None = None,
        telefono: str | None = None,
        bio: str | None = None,
    ) -> Usuario:
        nombre_limpio = validar_nombre(nombre)
        self._repo.actualizar_perfil(
            usuario_id,
            nombre_limpio,
            _opcional(cargo, 120, "El cargo"),
            _opcional(telefono, 40, "El teléfono"),
            _opcional(bio, 500, "La biografía"),
        )
        usuario = self._repo.buscar_por_id(usuario_id)
        if usuario is None:
            raise NoAutenticado("Sesión expirada")
        return usuario

    def actualizar_avatar(
        self, *, usuario_id: UUID, contenido: bytes, content_type: str
    ) -> Usuario:
        if self._almacenamiento is None:
            raise ReglaNegocio("El almacenamiento de avatares no está configurado")
        tipo = (content_type or "").split(";")[0].strip().lower()
        if tipo not in AVATAR_TIPOS:
            raise ReglaNegocio("Formato no permitido. Usa JPEG, PNG o WebP")
        if not contenido:
            raise ReglaNegocio("El archivo está vacío")
        if len(contenido) > AVATAR_MAX_BYTES:
            raise ReglaNegocio("La imagen no puede superar 2 MB")

        anterior = self._repo.avatar_de(usuario_id)
        digest = hashlib.sha256(contenido).hexdigest()[:8]
        key = f"avatares/{usuario_id}-{digest}.{AVATAR_TIPOS[tipo]}"
        self._almacenamiento.subir(key, contenido, tipo)
        self._repo.actualizar_avatar(usuario_id, key, tipo)
        if anterior is not None and anterior[0] != key:
            self._almacenamiento.eliminar(anterior[0])

        usuario = self._repo.buscar_por_id(usuario_id)
        if usuario is None:
            raise NoAutenticado("Sesión expirada")
        return usuario

    def obtener_avatar(self, usuario_id: UUID) -> tuple[str, Iterator[bytes]] | None:
        if self._almacenamiento is None:
            return None
        fila = self._repo.avatar_de(usuario_id)
        if fila is None:
            return None
        key, content_type = fila
        return content_type or "image/jpeg", self._almacenamiento.abrir(key)

    def eliminar_avatar(self, usuario_id: UUID) -> None:
        anterior = self._repo.avatar_de(usuario_id)
        if anterior is not None and self._almacenamiento is not None:
            self._almacenamiento.eliminar(anterior[0])
        self._repo.limpiar_avatar(usuario_id)

    def cambiar_password(
        self, *, usuario_id: UUID, password_actual: str, password_nueva: str
    ) -> None:
        password_hash = self._repo.hash_de(usuario_id)
        if password_hash is None:
            raise NoAutenticado("Sesión expirada")
        if not self._hasher.verificar(password_hash, password_actual):
            raise CredencialesInvalidas("La contraseña actual no es correcta")
        if password_actual == password_nueva:
            raise ReglaNegocio("La nueva contraseña debe ser diferente a la actual")

        self._validar_password(password_nueva)
        self._repo.actualizar_password(usuario_id, self._hasher.hash(password_nueva))
        self._repo.revocar_sesiones_de(usuario_id)
        self._auditar("cambio_password", True, usuario_id=usuario_id)

    # ── Administración ───────────────────────────────────────────────────────

    def crear_usuario(
        self,
        *,
        actor: Usuario,
        email: str,
        nombre: str,
        password: str,
        rol: str,
    ) -> Usuario:
        self._requiere_admin(actor)
        rol_objetivo = self._rol_valido(rol)
        if not actor.rol.puede_gestionar(rol_objetivo):
            raise PermisoDenegado("No puedes crear usuarios con ese rol")

        email_normalizado = normalizar_email(email)
        nombre_limpio = validar_nombre(nombre)
        self._validar_password(password)

        usuario = self._repo.crear_usuario(
            email=email_normalizado,
            nombre=nombre_limpio,
            password_hash=self._hasher.hash(password),
            rol=rol_objetivo,
        )
        self._auditar(
            "admin_crear_usuario",
            True,
            usuario_id=actor.id,
            email=actor.email,
            detalle={"objetivo": usuario.email, "rol": rol_objetivo.value},
        )
        return usuario

    def listar_usuarios(
        self, *, actor: Usuario, search: str | None, page: int, page_size: int
    ) -> tuple[list[Usuario], int]:
        self._requiere_admin(actor)
        page, page_size = self._pagina(page, page_size)
        return self._repo.listar_usuarios(search, offset=(page - 1) * page_size, limit=page_size)

    def cambiar_estado(
        self, *, actor: Usuario, usuario_id: UUID, activo: bool
    ) -> Usuario:
        self._requiere_admin(actor)
        objetivo = self._objetivo(usuario_id, actor)

        if objetivo.id == actor.id:
            raise ReglaNegocio("No puedes modificar tu propio estado")
        if not actor.rol.puede_gestionar(objetivo.rol):
            raise PermisoDenegado("No puedes gestionar a este usuario")

        if (
            objetivo.rol is Rol.SUPERADMIN
            and not activo
            and self._repo.contar_superadmins_activos() <= 1
        ):
            raise ReglaNegocio("No puedes desactivar al último superadmin activo")

        self._repo.actualizar_estado(objetivo.id, activo)
        if not activo:
            self._repo.revocar_sesiones_de(objetivo.id)
        self._auditar(
            "admin_estado_usuario",
            True,
            usuario_id=actor.id,
            email=actor.email,
            detalle={"objetivo": objetivo.email, "activo": activo},
        )
        return self._objetivo(objetivo.id, actor)

    def cambiar_rol(self, *, actor: Usuario, usuario_id: UUID, rol: str) -> Usuario:
        self._requiere_admin(actor)
        objetivo = self._objetivo(usuario_id, actor)
        rol_nuevo = self._rol_valido(rol)

        if objetivo.id == actor.id:
            raise ReglaNegocio("No puedes modificar tu propio rol")
        if not actor.rol.puede_gestionar(objetivo.rol) or not actor.rol.puede_gestionar(rol_nuevo):
            raise PermisoDenegado("No puedes gestionar ese rol")

        if (
            objetivo.rol is Rol.SUPERADMIN
            and rol_nuevo is not Rol.SUPERADMIN
            and self._repo.contar_superadmins_activos() <= 1
        ):
            raise ReglaNegocio("No puedes degradar al último superadmin activo")

        self._repo.actualizar_rol(objetivo.id, rol_nuevo)
        self._repo.revocar_sesiones_de(objetivo.id)
        self._auditar(
            "admin_rol_usuario",
            True,
            usuario_id=actor.id,
            email=actor.email,
            detalle={"objetivo": objetivo.email, "rol": rol_nuevo.value},
        )
        return self._objetivo(objetivo.id, actor)

    def listar_eventos(
        self, *, actor: Usuario, page: int, page_size: int
    ) -> tuple[list[EventoAuth], int]:
        self._requiere_admin(actor)
        page, page_size = self._pagina(page, page_size)
        return self._repo.listar_eventos(offset=(page - 1) * page_size, limit=page_size)

    # ── Internos ─────────────────────────────────────────────────────────────

    # ── Sesiones propias ─────────────────────────────────────────────────────

    def listar_sesiones(self, *, usuario_id: UUID, token_actual: str | None) -> list[SesionActiva]:
        """Sesiones vivas del usuario; la del refresh que llega se marca como actual."""
        actual_id = self._sesion_actual(usuario_id, token_actual)
        return [
            replace(sesion, actual=sesion.id == actual_id)
            for sesion in self._repo.listar_sesiones(usuario_id)
        ]

    def revocar_sesion(
        self, *, usuario_id: UUID, sesion_id: UUID, ip: str | None, user_agent: str | None
    ) -> None:
        if not self._repo.revocar_sesion(usuario_id, sesion_id):
            raise NotFoundError("La sesión no existe o ya fue cerrada")
        self._auditar(
            "sesion_revocada", True, usuario_id=usuario_id, ip=ip, user_agent=user_agent
        )

    def revocar_otras_sesiones(
        self, *, usuario_id: UUID, token_actual: str | None, ip: str | None, user_agent: str | None
    ) -> int:
        conservar = self._sesion_actual(usuario_id, token_actual)
        if conservar is None:
            raise NoAutenticado("Sesión expirada")
        cerradas = self._repo.revocar_sesiones_excepto(usuario_id, conservar)
        self._auditar(
            "sesiones_revocadas", True, usuario_id=usuario_id, ip=ip, user_agent=user_agent
        )
        return cerradas

    def _sesion_actual(self, usuario_id: UUID, token: str | None) -> UUID | None:
        if not token:
            return None
        fila = self._repo.buscar_refresh(hash_token(token))
        if fila is None or fila.usuario_id != usuario_id or fila.revoked_at is not None:
            return None
        return fila.sesion_id

    def _emitir_sesion(
        self,
        usuario: Usuario,
        *,
        ip: str | None,
        user_agent: str | None,
        sesion_id: UUID | None = None,
    ) -> SesionEmitida:
        refresh = nuevo_token_opaco()
        expira = datetime.now(UTC) + timedelta(days=self._settings.refresh_token_days)
        # La rotación del refresh token conserva la sesión: sin esto, cada
        # refresco parecería una sesión nueva y el tiempo de permanencia sería
        # siempre cero.
        sesion = sesion_id or uuid4()
        refresh_id = self._repo.crear_refresh(
            usuario_id=usuario.id,
            token_hash=hash_token(refresh),
            expires_at=expira,
            user_agent=(user_agent or "")[:500] or None,
            ip=ip,
            sesion_id=sesion,
        )
        access = crear_access_token(
            usuario_id=str(usuario.id),
            email=usuario.email,
            rol=usuario.rol.value,
            sesion_id=str(sesion),
        )
        return SesionEmitida(
            access_token=access,
            refresh_token=refresh,
            refresh_id=refresh_id,
            refresh_expira=expira,
            usuario=usuario,
            sesion_id=sesion,
        )

    def _validar_password(self, password: str) -> None:
        validar_password(
            password,
            minimo=self._settings.password_min_length,
            requiere_mixta=self._settings.password_requiere_mixta,
        )

    def _requiere_admin(self, actor: Usuario) -> None:
        if not actor.rol.es_privilegiado:
            raise PermisoDenegado("Requiere rol administrador")

    def _objetivo(self, usuario_id: UUID, actor: Usuario) -> Usuario:
        objetivo = self._repo.buscar_por_id(usuario_id)
        if objetivo is None:
            raise NotFoundError("Usuario no encontrado")
        return objetivo

    @staticmethod
    def _rol_valido(rol: str) -> Rol:
        try:
            return Rol.desde(rol)
        except ValueError as exc:
            raise ReglaNegocio("Rol inválido") from exc

    @staticmethod
    def _pagina(page: int, page_size: int) -> tuple[int, int]:
        if page < 1:
            raise ReglaNegocio("La página debe ser mayor que cero")
        if not 1 <= page_size <= 100:
            raise ReglaNegocio("El tamaño de página debe estar entre 1 y 100")
        return page, page_size

    def _auditar(
        self,
        accion: str,
        exito: bool,
        *,
        usuario_id: UUID | None = None,
        email: str | None = None,
        ip: str | None = None,
        user_agent: str | None = None,
        detalle: dict | None = None,
    ) -> None:
        try:
            self._repo.registrar_evento(
                accion=accion,
                exito=exito,
                usuario_id=usuario_id,
                email=email,
                ip=ip,
                user_agent=user_agent,
                detalle=detalle,
            )
        except Exception:
            logger.warning("No se pudo registrar el evento %s", accion, exc_info=True)
