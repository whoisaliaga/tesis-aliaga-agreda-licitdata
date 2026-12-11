"""Repositorio PostgreSQL de identidad."""
from datetime import datetime
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from licitdata.modules.identidad.domain.errors import Conflicto
from licitdata.modules.identidad.domain.models import (
    EventoAuth,
    RefreshToken,
    ResetToken,
    Rol,
    SesionActiva,
    Usuario,
)
from licitdata.shared.db import requerida

_COLUMNAS_USUARIO = (
    "id, email, nombre, rol, activo, ultimo_login, ultima_actividad, cargo, "
    "telefono, bio, "
    "avatar_key, avatar_content_type, created_at"
)


def _usuario(row: dict) -> Usuario:
    return Usuario(
        id=row["id"],
        email=row["email"],
        nombre=row["nombre"],
        rol=Rol(row["rol"]),
        activo=row["activo"],
        ultimo_login=row["ultimo_login"],
        ultima_actividad=row["ultima_actividad"],
        cargo=row["cargo"],
        telefono=row["telefono"],
        bio=row["bio"],
        avatar_key=row["avatar_key"],
        avatar_content_type=row["avatar_content_type"],
        created_at=row["created_at"],
    )


class PostgresIdentidadRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    # ── Usuarios ─────────────────────────────────────────────────────────────

    def buscar_por_email(self, email: str) -> Usuario | None:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    f"SELECT {_COLUMNAS_USUARIO} FROM usuarios "
                    "WHERE lower(email) = lower(%s) AND deleted_at IS NULL",
                    (email,),
                )
                row = cur.fetchone()
                return _usuario(requerida(row)) if row else None

    def buscar_por_email_para_login(self, email: str) -> tuple[Usuario, str] | None:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    f"SELECT {_COLUMNAS_USUARIO}, password_hash FROM usuarios "
                    "WHERE lower(email) = lower(%s) AND deleted_at IS NULL",
                    (email,),
                )
                row = cur.fetchone()
                if row is None:
                    return None
                return _usuario(requerida(row)), row["password_hash"]

    def hash_de(self, usuario_id: UUID) -> str | None:
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT password_hash FROM usuarios WHERE id = %s AND deleted_at IS NULL",
                    (usuario_id,),
                )
                row = cur.fetchone()
                return row[0] if row else None

    def buscar_por_id(self, usuario_id: UUID) -> Usuario | None:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    f"SELECT {_COLUMNAS_USUARIO} FROM usuarios "
                    "WHERE id = %s AND deleted_at IS NULL",
                    (usuario_id,),
                )
                row = cur.fetchone()
                return _usuario(requerida(row)) if row else None

    def crear_usuario(
        self, *, email: str, nombre: str, password_hash: str, rol: Rol
    ) -> Usuario:
        try:
            with self._pool.connection() as conn:
                with conn.cursor(row_factory=dict_row) as cur:
                    cur.execute(
                        f"INSERT INTO usuarios (email, nombre, password_hash, rol) "
                        f"VALUES (%s, %s, %s, %s) RETURNING {_COLUMNAS_USUARIO}",
                        (email, nombre, password_hash, rol.value),
                    )
                    row = cur.fetchone()
                    return _usuario(requerida(row))
        except psycopg.errors.UniqueViolation as exc:
            raise Conflicto("Ya existe un usuario con ese email") from exc

    def actualizar_perfil(
        self,
        usuario_id: UUID,
        nombre: str,
        cargo: str | None = None,
        telefono: str | None = None,
        bio: str | None = None,
    ) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE usuarios SET nombre = %s, cargo = %s, telefono = %s, "
                "bio = %s, updated_at = now() "
                "WHERE id = %s AND deleted_at IS NULL",
                (nombre, cargo, telefono, bio, usuario_id),
            )

    def actualizar_avatar(
        self, usuario_id: UUID, avatar_key: str, content_type: str | None
    ) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE usuarios SET avatar_key = %s, avatar_content_type = %s, "
                "updated_at = now() WHERE id = %s",
                (avatar_key, content_type, usuario_id),
            )

    def avatar_de(self, usuario_id: UUID) -> tuple[str, str | None] | None:
        with self._pool.connection() as conn:
            fila = conn.execute(
                "SELECT avatar_key, avatar_content_type FROM usuarios WHERE id = %s",
                (usuario_id,),
            ).fetchone()
            if fila is None or not fila[0]:
                return None
            return fila[0], fila[1]

    def limpiar_avatar(self, usuario_id: UUID) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE usuarios SET avatar_key = NULL, avatar_content_type = NULL, "
                "updated_at = now() WHERE id = %s",
                (usuario_id,),
            )

    # ── Segundo factor (TOTP) ────────────────────────────────────────────────

    def mfa_habilitado(self, usuario_id: UUID) -> bool:
        with self._pool.connection() as conn:
            fila = conn.execute(
                "SELECT mfa_habilitado FROM usuarios WHERE id = %s", (usuario_id,)
            ).fetchone()
            return bool(requerida(fila)[0])

    def mfa_secreto_cifrado(self, usuario_id: UUID) -> str | None:
        with self._pool.connection() as conn:
            fila = conn.execute(
                "SELECT mfa_secret_cifrado FROM usuarios WHERE id = %s",
                (usuario_id,),
            ).fetchone()
            return requerida(fila)[0]

    def guardar_mfa_pendiente(self, usuario_id: UUID, secreto_cifrado: str) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE usuarios SET mfa_secret_cifrado = %s, "
                "mfa_habilitado = false, updated_at = now() WHERE id = %s",
                (secreto_cifrado, usuario_id),
            )

    def habilitar_mfa(self, usuario_id: UUID) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE usuarios SET mfa_habilitado = true, updated_at = now() "
                "WHERE id = %s",
                (usuario_id,),
            )

    def deshabilitar_mfa(self, usuario_id: UUID) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE usuarios SET mfa_habilitado = false, "
                "mfa_secret_cifrado = NULL, updated_at = now() WHERE id = %s",
                (usuario_id,),
            )

    def actualizar_password(self, usuario_id: UUID, password_hash: str) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE usuarios SET password_hash = %s, updated_at = now() "
                "WHERE id = %s AND deleted_at IS NULL",
                (password_hash, usuario_id),
            )

    def actualizar_ultimo_login(self, usuario_id: UUID) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE usuarios SET ultimo_login = now() WHERE id = %s", (usuario_id,)
            )

    def actualizar_estado(self, usuario_id: UUID, activo: bool) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE usuarios SET activo = %s, updated_at = now() WHERE id = %s",
                (activo, usuario_id),
            )

    def actualizar_rol(self, usuario_id: UUID, rol: Rol) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE usuarios SET rol = %s, updated_at = now() WHERE id = %s",
                (rol.value, usuario_id),
            )

    def listar_usuarios(
        self, search: str | None, offset: int, limit: int
    ) -> tuple[list[Usuario], int]:
        filtro = ""
        params: list = []
        if search and search.strip():
            filtro = " AND (lower(email) LIKE lower(%s) OR lower(nombre) LIKE lower(%s))"
            patron = f"%{search.strip()}%"
            params = [patron, patron]

        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    f"SELECT COUNT(*) AS total FROM usuarios "
                    f"WHERE deleted_at IS NULL{filtro}",
                    params,
                )
                total = requerida(cur.fetchone())["total"]
                cur.execute(
                    f"SELECT {_COLUMNAS_USUARIO} FROM usuarios "
                    f"WHERE deleted_at IS NULL{filtro} "
                    "ORDER BY created_at DESC LIMIT %s OFFSET %s",
                    [*params, limit, offset],
                )
                return [_usuario(row) for row in cur.fetchall()], int(total)

    def contar_superadmins_activos(self) -> int:
        with self._pool.connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM usuarios "
                "WHERE rol = 'superadmin' AND activo AND deleted_at IS NULL"
            ).fetchone()
            return int(requerida(row)[0])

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
        with self._pool.connection() as conn:
            row = conn.execute(
                "INSERT INTO refresh_tokens "
                "(usuario_id, token_hash, expires_at, user_agent, ip, sesion_id, "
                "ultima_actividad) "
                "VALUES (%s, %s, %s, %s, %s, COALESCE(%s, gen_random_uuid()), now()) "
                "RETURNING id",
                (usuario_id, token_hash, expires_at, user_agent, ip, sesion_id),
            ).fetchone()
            return requerida(row)[0]

    def buscar_refresh(self, token_hash: str) -> RefreshToken | None:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT id, usuario_id, expires_at, revoked_at, replaced_by, sesion_id "
                    "FROM refresh_tokens WHERE token_hash = %s",
                    (token_hash,),
                )
                row = cur.fetchone()
                if row is None:
                    return None
                return RefreshToken(**row)

    def revocar_refresh(self, token_id: UUID, reemplazado_por: UUID | None = None) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE refresh_tokens SET revoked_at = now(), replaced_by = %s "
                "WHERE id = %s AND revoked_at IS NULL",
                (reemplazado_por, token_id),
            )

    def revocar_refresh_si_activo(self, token_id: UUID) -> bool:
        """Revoca de forma atómica; solo el primer refresco concurrente gana."""
        with self._pool.connection() as conn:
            fila = conn.execute(
                "UPDATE refresh_tokens SET revoked_at = now() "
                "WHERE id = %s AND revoked_at IS NULL RETURNING id",
                (token_id,),
            ).fetchone()
            return fila is not None

    def marcar_reemplazo(self, token_id: UUID, reemplazo_id: UUID) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE refresh_tokens SET replaced_by = %s WHERE id = %s",
                (reemplazo_id, token_id),
            )

    def revocar_sesiones_de(self, usuario_id: UUID) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE refresh_tokens SET revoked_at = now() "
                "WHERE usuario_id = %s AND revoked_at IS NULL",
                (usuario_id,),
            )

    def listar_sesiones(self, usuario_id: UUID) -> list[SesionActiva]:
        """Sesiones vivas del usuario, una por sesión y no por token.

        La rotación del refresh token crea una fila nueva con el mismo
        `sesion_id`: agrupar por esa columna evita que el usuario vea la misma
        sesión repetida y conserva el inicio real de la sesión.
        """
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT sesion_id AS id, "
                    "max(user_agent) AS user_agent, max(ip) AS ip, "
                    "min(created_at) AS created_at, max(expires_at) AS expires_at, "
                    "max(ultima_actividad) AS ultima_actividad "
                    "FROM refresh_tokens "
                    "WHERE usuario_id = %s AND revoked_at IS NULL AND expires_at > now() "
                    "GROUP BY sesion_id ORDER BY min(created_at) DESC",
                    (usuario_id,),
                )
                return [SesionActiva(**fila) for fila in cur.fetchall()]

    def registrar_actividad(self, usuario_id: UUID, sesion_id: UUID | None) -> None:
        """Marca la última actividad de la sesión y del usuario.

        Dos escrituras por evento y no una por petición: el llamador decide
        cuándo escribir (una vez por minuto y sesión es suficiente para medir
        la permanencia).
        """
        with self._pool.connection() as conn:
            if sesion_id is not None:
                conn.execute(
                    "UPDATE refresh_tokens SET ultima_actividad = now() WHERE sesion_id = %s",
                    (sesion_id,),
                )
            conn.execute(
                "UPDATE usuarios SET ultima_actividad = now() WHERE id = %s",
                (usuario_id,),
            )

    def revocar_sesion(self, usuario_id: UUID, sesion_id: UUID) -> bool:
        with self._pool.connection() as conn:
            return (
                conn.execute(
                    "UPDATE refresh_tokens SET revoked_at = now() "
                    "WHERE usuario_id = %s AND sesion_id = %s AND revoked_at IS NULL",
                    (usuario_id, sesion_id),
                ).rowcount
                > 0
            )

    def revocar_sesiones_excepto(self, usuario_id: UUID, conservar_id: UUID) -> int:
        with self._pool.connection() as conn:
            return conn.execute(
                "UPDATE refresh_tokens SET revoked_at = now() "
                "WHERE usuario_id = %s AND sesion_id <> %s AND revoked_at IS NULL",
                (usuario_id, conservar_id),
            ).rowcount

    # ── Retención ────────────────────────────────────────────────────────────

    def depurar(self, *, eventos_dias: int, tokens_dias: int) -> dict[str, int]:
        """Borra auditoría vieja y tokens vencidos, revocados o usados.

        Los tokens vivos no se tocan; los inservibles se conservan `tokens_dias`
        para poder detectar la reutilización de un refresh recién rotado.
        """
        with self._pool.connection() as conn:
            eventos = conn.execute(
                "DELETE FROM auth_eventos WHERE created_at < now() - make_interval(days => %s)",
                (eventos_dias,),
            ).rowcount
            refresh = conn.execute(
                "DELETE FROM refresh_tokens "
                "WHERE COALESCE(revoked_at, expires_at) < now() - make_interval(days => %s) "
                "AND (revoked_at IS NOT NULL OR expires_at < now())",
                (tokens_dias,),
            ).rowcount
            resets = conn.execute(
                "DELETE FROM password_reset_tokens "
                "WHERE COALESCE(used_at, expires_at) < now() - make_interval(days => %s) "
                "AND (used_at IS NOT NULL OR expires_at < now())",
                (tokens_dias,),
            ).rowcount
        return {"auth_eventos": eventos, "refresh_tokens": refresh, "reset_tokens": resets}

    # ── Recuperación ─────────────────────────────────────────────────────────

    def crear_reset(self, *, usuario_id: UUID, token_hash: str, expires_at: datetime) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "INSERT INTO password_reset_tokens (usuario_id, token_hash, expires_at) "
                "VALUES (%s, %s, %s)",
                (usuario_id, token_hash, expires_at),
            )

    def buscar_reset(self, token_hash: str) -> ResetToken | None:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT id, usuario_id, expires_at, used_at "
                    "FROM password_reset_tokens WHERE token_hash = %s",
                    (token_hash,),
                )
                row = cur.fetchone()
                return ResetToken(**row) if row else None

    def marcar_reset_usado(self, token_id: UUID) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE password_reset_tokens SET used_at = now() WHERE id = %s",
                (token_id,),
            )

    def marcar_reset_usado_si_pendiente(self, token_id: UUID) -> bool:
        """Marca el token de reset de forma atómica: un solo uso real."""
        with self._pool.connection() as conn:
            fila = conn.execute(
                "UPDATE password_reset_tokens SET used_at = now() "
                "WHERE id = %s AND used_at IS NULL AND expires_at > now() "
                "RETURNING id",
                (token_id,),
            ).fetchone()
            return fila is not None

    def invalidar_resets_de(self, usuario_id: UUID) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE password_reset_tokens SET used_at = now() "
                "WHERE usuario_id = %s AND used_at IS NULL",
                (usuario_id,),
            )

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
        with self._pool.connection() as conn:
            conn.execute(
                "INSERT INTO auth_eventos "
                "(usuario_id, email, accion, exito, ip, user_agent, detalle) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (
                    usuario_id,
                    email,
                    accion,
                    exito,
                    ip,
                    (user_agent or "")[:500] or None,
                    Jsonb(detalle) if detalle else None,
                ),
            )

    def listar_eventos(self, offset: int, limit: int) -> tuple[list[EventoAuth], int]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute("SELECT COUNT(*) AS total FROM auth_eventos")
                total = int(requerida(cur.fetchone())["total"])
                cur.execute(
                    "SELECT id, email, accion, exito, ip, created_at FROM auth_eventos "
                    "ORDER BY created_at DESC LIMIT %s OFFSET %s",
                    (limit, offset),
                )
                return [EventoAuth(**row) for row in cur.fetchall()], total
