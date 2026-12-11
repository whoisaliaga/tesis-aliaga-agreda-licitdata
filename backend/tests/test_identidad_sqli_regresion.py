"""Probe SQLi de listar_usuarios."""
import os
import uuid

import pytest
from psycopg_pool import ConnectionPool

from licitdata.modules.identidad.domain.models import Rol
from licitdata.modules.identidad.infrastructure.repository import PostgresIdentidadRepository

URL = os.getenv("LICITDATA_TEST_DATABASE_URL")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not URL, reason="sin DB")]


def test_listar_usuarios_no_inyecta():
    pool = ConnectionPool(URL, min_size=1, max_size=1, open=True)
    repo = PostgresIdentidadRepository(pool)
    email = f"probe-sqli-{uuid.uuid4().hex[:8]}@licitdata.test"
    try:
        repo.crear_usuario(email=email, nombre="P", password_hash="h", rol=Rol.ANALISTA)
        filas, total = repo.listar_usuarios("' OR 1=1 --", offset=0, limit=10)
        assert total == 0
        assert filas == []
    finally:
        with pool.connection() as conn:
            conn.execute("DELETE FROM usuarios WHERE email = %s", (email,))
        pool.close()
