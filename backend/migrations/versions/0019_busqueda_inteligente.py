"""Búsqueda tolerante a tildes y errores de tipeo.

Revision ID: 0019_busqueda_inteligente
Revises: 0018_documentos_origen
Create Date: 2026-10-26
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0019_busqueda_inteligente"
down_revision: str | None = "0018_documentos_origen"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    # unaccent() no es IMMUTABLE; el envoltorio permite usarlo en índices.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION f_unaccent(texto text) RETURNS text
        LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT AS
        $$ SELECT public.unaccent('public.unaccent', texto) $$
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_lic_nombre_trgm "
        "ON licitaciones USING gin (f_unaccent(nombre) gin_trgm_ops)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_lic_organismo_trgm "
        "ON licitaciones USING gin (f_unaccent(organismo) gin_trgm_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_lic_organismo_trgm")
    op.execute("DROP INDEX IF EXISTS ix_lic_nombre_trgm")
    op.execute("DROP FUNCTION IF EXISTS f_unaccent(text)")
