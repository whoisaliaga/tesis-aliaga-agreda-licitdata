"""Perfil social del usuario.

Revision ID: 0012_perfil
Revises: 0011_sin_items
Create Date: 2026-10-25
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012_perfil"
down_revision: str | None = "0011_sin_items"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("usuarios", sa.Column("cargo", sa.String(120), nullable=True))
    op.add_column("usuarios", sa.Column("telefono", sa.String(40), nullable=True))
    op.add_column("usuarios", sa.Column("bio", sa.Text(), nullable=True))
    op.add_column("usuarios", sa.Column("avatar_key", sa.String(300), nullable=True))
    op.add_column(
        "usuarios", sa.Column("avatar_content_type", sa.String(50), nullable=True)
    )


def downgrade() -> None:
    for columna in ("avatar_content_type", "avatar_key", "bio", "telefono", "cargo"):
        op.drop_column("usuarios", columna)
