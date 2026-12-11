"""Migra el proveedor de IA a MiniMax.

Revision ID: 0030_ia_minimax
Revises: 0029_mfa_totp
Create Date: 2026-11-14
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0030_ia_minimax"
down_revision: str | None = "0029_mfa_totp"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_BASE_URL = "https://api.minimax.io/v1"
_MODELO = "MiniMax-M3.1-Flash"


def upgrade() -> None:
    op.execute(
        f"""
        UPDATE system_ai_provider
        SET proveedor = 'minimax',
            base_url = '{_BASE_URL}',
            modelo = '{_MODELO}'
        WHERE id = 1
        """
    )


def downgrade() -> None:
    # La política no tiene reversa completa: se restaura el proveedor anterior.
    op.execute(
        "UPDATE system_ai_provider SET proveedor = 'llmapi', "
        "base_url = 'https://api.llmapi.ai/v1', "
        "modelo = 'deepseek-v4.1-flash-1017' WHERE id = 1"
    )
