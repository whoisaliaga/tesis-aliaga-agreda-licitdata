"""Índices de búsqueda, filtro y estado.

Revision ID: 0025_indices_rendimiento
Revises: 0024_elimina_historico
Create Date: 2026-11-05

Los índices que faltan explican el plan de la búsqueda y de los filtros:
`codigo_externo` no tenía trigram (la rama `ILIKE` degradaba a un barrido
secuencial), `nit_entidad` no tenía btree, `fecha_ultima_publicacion` no
tenía índice para el filtro `soloEnCurso`, la vista de documentos no podía
servir `estado`/`texto_extraido_en` y el índice de notificaciones no podía
sustentar el `ORDER BY created_at DESC` porque `leida` estaba en el medio.

La migración es aditiva: solo crea índices. El `downgrade` los elimina.
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0025_indices_rendimiento"
down_revision: str | None = "0024_elimina_historico"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Búsqueda por código: trigram para que `codigo_externo ILIKE` use índice.
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_lic_codigo_trgm "
        "ON licitaciones USING gin (codigo_externo gin_trgm_ops)"
    )
    # Búsqueda por NIT de la entidad: igualdad directa.
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_lic_nit_entidad "
        "ON licitaciones (nit_entidad)"
    )
    # Filtro `soloEnCurso`: procesos actualizados en los últimos 30 días.
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_lic_fecha_ultima_publicacion "
        "ON licitaciones (fecha_ultima_publicacion DESC NULLS LAST)"
    )
    # Documentos por licitación y estado, con la fecha de extracción
    # incluida: cubre la búsqueda de documentos pendientes de extraer sin
    # volver a la tabla.
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_documentos_lic_estado "
        "ON licitaciones_documentos (licitacion_id, estado) "
        "INCLUDE (texto_extraido_en)"
    )
    # Notificaciones del usuario en orden cronológico: `leida` fuera del medio.
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_notificaciones_usuario_created "
        "ON notificaciones (usuario_id, created_at DESC)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_notificaciones_usuario_created")
    op.execute("DROP INDEX IF EXISTS ix_documentos_lic_estado")
    op.execute("DROP INDEX IF EXISTS ix_lic_fecha_ultima_publicacion")
    op.execute("DROP INDEX IF EXISTS ix_lic_nit_entidad")
    op.execute("DROP INDEX IF EXISTS ix_lic_codigo_trgm")
