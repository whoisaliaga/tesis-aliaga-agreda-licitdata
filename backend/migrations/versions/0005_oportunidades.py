"""Oportunidades: campos de proceso, participación y documentos.

Revision ID: 0005_oportunidades
Revises: 0004_sincronizaciones
Create Date: 2026-10-24
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_oportunidades"
down_revision: str | None = "0004_sincronizaciones"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("licitaciones", sa.Column("id_portafolio", sa.String(30), nullable=True))
    op.add_column(
        "licitaciones",
        sa.Column("participamos", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("licitaciones", sa.Column("adjudicado", sa.Boolean(), nullable=True))
    op.add_column(
        "licitaciones", sa.Column("estado_procedimiento", sa.String(50), nullable=True)
    )
    op.add_column(
        "licitaciones",
        sa.Column("respuestas_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "licitaciones",
        sa.Column("proveedores_unicos_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "licitaciones",
        sa.Column("fecha_ultima_publicacion", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("licitaciones", sa.Column("numero_lotes", sa.Integer(), nullable=True))
    op.add_column("licitaciones", sa.Column("duracion", sa.Integer(), nullable=True))
    op.add_column("licitaciones", sa.Column("unidad_duracion", sa.String(50), nullable=True))
    op.add_column(
        "licitaciones", sa.Column("justificacion_modalidad", sa.String(500), nullable=True)
    )
    op.add_column(
        "licitaciones", sa.Column("nombre_adjudicador", sa.String(300), nullable=True)
    )

    op.create_index(
        "ix_lic_participamos",
        "licitaciones",
        ["participamos"],
        postgresql_where=sa.text("participamos AND deleted_at IS NULL"),
    )
    op.create_index(
        "ix_lic_abiertas",
        "licitaciones",
        ["fecha_cierre", "estado_codigo"],
        postgresql_where=sa.text(
            "deleted_at IS NULL AND estado_codigo NOT IN (105, 106)"
        ),
    )

    op.create_table(
        "licitaciones_documentos",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "licitacion_id",
            sa.BigInteger(),
            sa.ForeignKey("licitaciones.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("id_documento", sa.String(100), nullable=False),
        sa.Column("nombre", sa.String(500), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column("extension", sa.String(20), nullable=True),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("tamano", sa.BigInteger(), nullable=True),
        sa.Column("hash", sa.String(64), nullable=True),
        sa.Column("storage_key", sa.String(500), nullable=True),
        sa.Column("estado", sa.String(20), nullable=False, server_default="pendiente"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("fecha_carga", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("licitacion_id", "id_documento", name="ux_documento_licitacion"),
        sa.CheckConstraint(
            "estado IN ('pendiente', 'descargando', 'listo', 'error')",
            name="ck_documentos_estado",
        ),
    )
    op.create_index(
        "ix_documentos_licitacion", "licitaciones_documentos", ["licitacion_id"]
    )


def downgrade() -> None:
    op.drop_table("licitaciones_documentos")
    op.drop_index("ix_lic_abiertas", table_name="licitaciones")
    op.drop_index("ix_lic_participamos", table_name="licitaciones")
    for columna in (
        "nombre_adjudicador",
        "justificacion_modalidad",
        "unidad_duracion",
        "duracion",
        "numero_lotes",
        "fecha_ultima_publicacion",
        "proveedores_unicos_count",
        "respuestas_count",
        "estado_procedimiento",
        "adjudicado",
        "participamos",
        "id_portafolio",
    ):
        op.drop_column("licitaciones", columna)
