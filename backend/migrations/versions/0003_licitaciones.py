"""Licitaciones: read model, ítems y seguimiento.

Revision ID: 0003_licitaciones
Revises: 0002_identidad
Create Date: 2026-10-24
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_licitaciones"
down_revision: str | None = "0002_identidad"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SEARCH = (
    "to_tsvector('spanish'::regconfig, "
    "coalesce(nombre, '') || ' ' || coalesce(descripcion, '') || ' ' || "
    "coalesce(organismo, '') || ' ' || coalesce(codigo_externo, '') || ' ' || "
    "coalesce(referencia_proceso, ''))"
)


def upgrade() -> None:
    op.create_table(
        "licitaciones",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("codigo_externo", sa.String(50), nullable=False, unique=True),
        sa.Column("nombre", sa.String(500), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column("organismo", sa.String(300), nullable=True),
        sa.Column("nit_entidad", sa.String(20), nullable=True),
        sa.Column(
            "estado_codigo",
            sa.SmallInteger(),
            sa.ForeignKey("estados_licitacion.codigo"),
            nullable=False,
        ),
        sa.Column(
            "tipo_codigo",
            sa.String(10),
            sa.ForeignKey("tipos_licitacion.codigo"),
            nullable=False,
        ),
        sa.Column(
            "moneda_iso",
            sa.String(3),
            sa.ForeignKey("monedas.codigo_iso"),
            nullable=True,
        ),
        sa.Column("monto_estimado", sa.Numeric(18, 2), nullable=True),
        sa.Column("fecha_publicacion", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fecha_cierre", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fecha_adjudicacion", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "departamento_codigo",
            sa.String(2),
            sa.ForeignKey("departamentos.codigo"),
            nullable=True,
        ),
        sa.Column("ciudad", sa.String(120), nullable=True),
        sa.Column("url_proceso", sa.String(500), nullable=True),
        sa.Column("referencia_proceso", sa.String(100), nullable=True),
        sa.Column("codigo_unspsc", sa.String(20), nullable=True),
        sa.Column("nombre_proveedor_adjudicado", sa.String(300), nullable=True),
        sa.Column("nit_proveedor_adjudicado", sa.String(20), nullable=True),
        sa.Column("valor_adjudicado", sa.Numeric(18, 2), nullable=True),
        sa.Column("fase", sa.String(100), nullable=True),
        sa.Column("tipo_contrato", sa.String(100), nullable=True),
        sa.Column("items_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("oferentes_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("manifestaciones_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("visualizaciones", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "area_codigos",
            postgresql.ARRAY(sa.SmallInteger()),
            nullable=False,
            server_default=sa.text("'{}'::smallint[]"),
        ),
        sa.Column("datos_origen", postgresql.JSONB(), nullable=True),
        sa.Column(
            "search_vector",
            postgresql.TSVECTOR(),
            sa.Computed(_SEARCH, persisted=True),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_index(
        "ix_lic_fecha_publicacion",
        "licitaciones",
        [sa.text("fecha_publicacion DESC NULLS LAST"), sa.text("id DESC")],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_lic_fecha_cierre",
        "licitaciones",
        [sa.text("fecha_cierre DESC NULLS LAST"), sa.text("id DESC")],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_lic_monto",
        "licitaciones",
        [sa.text("monto_estimado DESC NULLS LAST"), sa.text("id DESC")],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_lic_nombre",
        "licitaciones",
        ["nombre"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_lic_estado",
        "licitaciones",
        ["estado_codigo", sa.text("fecha_publicacion DESC NULLS LAST")],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_lic_tipo",
        "licitaciones",
        ["tipo_codigo"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_lic_departamento",
        "licitaciones",
        ["departamento_codigo"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_lic_ciudad",
        "licitaciones",
        ["ciudad"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_lic_search",
        "licitaciones",
        ["search_vector"],
        postgresql_using="gin",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_lic_area",
        "licitaciones",
        ["area_codigos"],
        postgresql_using="gin",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "licitaciones_items",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "licitacion_id",
            sa.BigInteger(),
            sa.ForeignKey("licitaciones.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("numero", sa.Integer(), nullable=True),
        sa.Column("descripcion", sa.String(500), nullable=True),
        sa.Column("cantidad", sa.Numeric(18, 4), nullable=True),
        sa.Column("unidad_medida", sa.String(50), nullable=True),
        sa.Column("valor_unitario", sa.Numeric(18, 2), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_items_licitacion", "licitaciones_items", ["licitacion_id"])

    op.create_table(
        "licitaciones_seguidas",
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
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.PrimaryKeyConstraint("usuario_id", "licitacion_id"),
    )
    op.create_index("ix_seguidas_licitacion", "licitaciones_seguidas", ["licitacion_id"])


def downgrade() -> None:
    op.drop_table("licitaciones_seguidas")
    op.drop_table("licitaciones_items")
    op.drop_table("licitaciones")
