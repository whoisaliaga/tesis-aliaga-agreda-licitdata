"""Fija el proveedor LLMAPI y sus modelos permitidos.

Revision ID: 0014_ia_llmapi
Revises: 0013_analisis_presente
Create Date: 2026-10-25
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0014_ia_llmapi"
down_revision: str | None = "0013_analisis_presente"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_BASE_URL = "https://api.llmapi.ai/v1"
_MODELOS = ("gemma-4-31b-it", "deepseek-v4.1-flash-1017")


def upgrade() -> None:
    op.execute(
        f"""
        UPDATE system_ai_provider
        SET proveedor = 'llmapi',
            base_url = '{_BASE_URL}',
            modelo = CASE
                WHEN modelo IN ('{_MODELOS[0]}', '{_MODELOS[1]}') THEN modelo
                ELSE '{_MODELOS[1]}'
            END
        WHERE id = 1
        """
    )


def downgrade() -> None:
    # La política no tiene reversa: solo se restaura el proveedor genérico.
    op.execute(
        "UPDATE system_ai_provider SET proveedor = 'openai-compatible', "
        "base_url = 'https://api.openai.com/v1' WHERE id = 1"
    )
