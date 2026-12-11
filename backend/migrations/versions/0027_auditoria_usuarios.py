"""Auditoría de usuarios: identidad de sesión, última actividad y bitácora.

Revision ID: 0027_auditoria_usuarios
Revises: 0026_historial_respuestas
Create Date: 2026-11-09

Hoy la plataforma audita la autenticación (`auth_eventos`) y sabe qué sesiones
existen (`refresh_tokens`), pero no sabe cuánto estuvo un usuario ni qué hizo
dentro de la aplicación. Esta migración deja las tres cosas posibles:

* `refresh_tokens.sesion_id`: la identidad de la sesión, que sobrevive a la
  rotación del refresh token. Antes, cada rotación creaba una fila nueva y la
  sesión "empezaba" de cero; con esta columna la sesión conserva su inicio y
  su última actividad.
* `refresh_tokens.ultima_actividad` y `usuarios.ultima_actividad`: cuándo se
  vio por última vez la sesión y el usuario. La permanencia se calcula con
  estos dos datos.
* La tabla `actividad`: la bitácora de lo que hizo cada usuario (abrió un
  proceso, exportó, pidió un análisis, respondió una pregunta, administró
  usuarios), con la misma forma que `auth_eventos`.

La migración es aditiva: dos columnas, una tabla y sus índices. El `downgrade`
los elimina. No se toca ni `auth_eventos` ni los datos de los tokens.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0027_auditoria_usuarios"
down_revision: str | None = "0026_historial_respuestas"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ── Identidad de sesión ────────────────────────────────────────────────
    op.add_column(
        "refresh_tokens",
        sa.Column(
            "sesion_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
    )
    op.add_column(
        "refresh_tokens",
        sa.Column("ultima_actividad", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "usuarios",
        sa.Column("ultima_actividad", sa.DateTime(timezone=True), nullable=True),
    )
    # Cada token vivo pasó a ser su propia sesión: el valor por omisión es un
    # identificador distinto por fila, así que se conserva el inicio que ya
    # tenía cada una y no se mezclan sesiones de usuarios distintos.
    op.create_index("ix_refresh_tokens_sesion", "refresh_tokens", ["sesion_id"])
    op.create_index(
        "ix_refresh_tokens_sesion_usuario", "refresh_tokens", ["sesion_id", "usuario_id"]
    )
    op.create_index(
        "ix_usuarios_ultima_actividad", "usuarios", ["ultima_actividad"]
    )

    # ── Bitácora de actividad ─────────────────────────────────────────────
    op.create_table(
        "actividad",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "usuario_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("usuarios.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("accion", sa.String(length=60), nullable=False),
        sa.Column("exito", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("ip", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=500), nullable=True),
        sa.Column("detalle", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    # La consulta habitual es por fecha y por usuario.
    op.create_index("ix_actividad_created", "actividad", ["created_at"])
    op.create_index("ix_actividad_usuario_created", "actividad", ["usuario_id", "created_at"])
    op.create_index("ix_actividad_accion_created", "actividad", ["accion", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_actividad_accion_created", table_name="actividad")
    op.drop_index("ix_actividad_usuario_created", table_name="actividad")
    op.drop_index("ix_actividad_created", table_name="actividad")
    op.drop_table("actividad")
    op.drop_index("ix_usuarios_ultima_actividad", table_name="usuarios")
    op.drop_index("ix_refresh_tokens_sesion_usuario", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_sesion", table_name="refresh_tokens")
    op.drop_column("usuarios", "ultima_actividad")
    op.drop_column("refresh_tokens", "ultima_actividad")
    op.drop_column("refresh_tokens", "sesion_id")
