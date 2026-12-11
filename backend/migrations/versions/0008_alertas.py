"""Notificaciones y alertas de cierre.

Revision ID: 0008_alertas
Revises: 0007_ofertas
Create Date: 2026-10-25
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_alertas"
down_revision: str | None = "0007_ofertas"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "preferencias_alerta_cierre",
        sa.Column(
            "usuario_id",
            sa.Uuid(),
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "dias_antes",
            sa.ARRAY(sa.SmallInteger()),
            nullable=False,
            server_default=sa.text("'{5,3,1}'::smallint[]"),
        ),
        sa.Column("alcance", sa.String(20), nullable=False, server_default="ambas"),
        sa.Column("canal", sa.String(20), nullable=False, server_default="in-app"),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint(
            "alcance IN ('seguidas', 'participadas', 'ambas')",
            name="ck_preferencia_alcance",
        ),
        sa.CheckConstraint("canal IN ('in-app')", name="ck_preferencia_canal"),
    )

    op.create_table(
        "notificaciones",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "usuario_id",
            sa.Uuid(),
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "licitacion_id",
            sa.BigInteger(),
            sa.ForeignKey("licitaciones.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("licitacion_codigo", sa.String(50), nullable=True),
        sa.Column("tipo", sa.String(30), nullable=False, server_default="cierre"),
        sa.Column("titulo", sa.String(200), nullable=False),
        sa.Column("mensaje", sa.Text(), nullable=True),
        sa.Column("leida", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_notificaciones_usuario",
        "notificaciones",
        ["usuario_id", "leida", sa.text("created_at DESC")],
    )

    op.create_table(
        "alertas_cierre_enviadas",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "usuario_id",
            sa.Uuid(),
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "licitacion_id",
            sa.BigInteger(),
            sa.ForeignKey("licitaciones.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dias_antes", sa.SmallInteger(), nullable=False),
        sa.Column("fecha_cierre_programada", sa.Date(), nullable=False),
        sa.Column(
            "enviada_en", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint(
            "usuario_id",
            "licitacion_id",
            "dias_antes",
            "fecha_cierre_programada",
            name="ux_alerta_enviada",
        ),
    )


def downgrade() -> None:
    op.drop_table("alertas_cierre_enviadas")
    op.drop_table("notificaciones")
    op.drop_table("preferencias_alerta_cierre")
