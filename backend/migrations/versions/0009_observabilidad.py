"""Habilita pg_stat_statements para medir consultas.

Revision ID: 0009_observabilidad
Revises: 0008_alertas
Create Date: 2026-10-25
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0009_observabilidad"
down_revision: str | None = "0008_alertas"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_stat_statements")


def downgrade() -> None:
    # La extensión puede estar en uso; se deja instalada.
    pass
