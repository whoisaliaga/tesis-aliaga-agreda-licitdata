"""Datos deterministas para la suite E2E de QA.

Uso:
    DATABASE_URL=postgresql://... uv run python scripts/qa_seed.py
    DATABASE_URL=postgresql://... uv run python scripts/qa_seed.py --clean

No toca SECOP ni LLMAPI: siembra licitaciones, documentos, oferentes y análisis ya
procesados. Todos los registros usan prefijos QA- para poder limpiarlos sin riesgo.
"""
from __future__ import annotations

import argparse
import os
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg
from psycopg.types.json import Jsonb

from licitdata.modules.analisis.infrastructure.repository import PostgresAnalisisRepository
from licitdata.modules.identidad.infrastructure.hasher import Argon2Hasher

BOGOTA = ZoneInfo("America/Bogota")
PASSWORD = "QaClave2026!"  # noqa: S105 - credencial determinista de QA
USUARIOS = (
    ("qa-admin@licitdata.test", "QA Admin", "superadmin"),
    ("qa-analista@licitdata.test", "QA Analista", "analista"),
)
LICITACIONES = (
    "QA-OPEN-001",
    "QA-FOLLOW-002",
    "QA-CLOSED-003",
)


def _dias(dias: int, hora: int = 17) -> datetime:
    fecha = datetime.now(BOGOTA).date() + timedelta(days=dias)
    return datetime(fecha.year, fecha.month, fecha.day, hora, tzinfo=BOGOTA).astimezone(UTC)


def _sql_limpiar(conn) -> None:
    conn.execute("DELETE FROM licitaciones WHERE codigo_externo LIKE 'QA-%'")
    conn.execute("DELETE FROM usuarios WHERE email LIKE 'qa-%@licitdata.test'")


def _upsert_usuario(conn, email: str, nombre: str, rol: str) -> str:
    fila = conn.execute(
        "SELECT id FROM usuarios WHERE lower(email) = lower(%s) AND deleted_at IS NULL",
        (email,),
    ).fetchone()
    if fila is not None:
        conn.execute(
            "UPDATE usuarios SET nombre = %s, rol = %s, activo = TRUE, "
            "password_hash = %s, deleted_at = NULL, cargo = NULL, telefono = NULL, "
            "bio = NULL, avatar_key = NULL, avatar_content_type = NULL WHERE id = %s",
            (nombre, rol, Argon2Hasher().hash(PASSWORD), fila[0]),
        )
        return str(fila[0])
    fila = conn.execute(
        "INSERT INTO usuarios (email, nombre, password_hash, rol) "
        "VALUES (%s, %s, %s, %s) RETURNING id",
        (email, nombre, Argon2Hasher().hash(PASSWORD), rol),
    ).fetchone()
    return str(fila[0])


def _upsert_licitacion(
    conn,
    codigo: str,
    *,
    nombre: str,
    cierre: datetime,
    estado: int = 101,
    participamos: bool = False,
    monto: float | None = 1_200_000_000,
    descripcion: str | None = None,
) -> int:
    fila = conn.execute(
        """
        INSERT INTO licitaciones (
            codigo_externo, nombre, descripcion, organismo, nit_entidad,
            estado_codigo, tipo_codigo, moneda_iso, monto_estimado,
            fecha_publicacion, fecha_cierre, departamento_codigo, ciudad,
            url_proceso, referencia_proceso, id_portafolio, participamos,
            estado_procedimiento, respuestas_count, proveedores_unicos_count
        ) VALUES (
            %s, %s, %s, 'Entidad QA', '900123456',
            %s, 'LIC-PUB', 'COP', %s,
            %s, %s, '11', 'Bogotá',
            'https://community.secop.gov.co/', %s, %s, %s,
            'Presentación de oferta', 3, 2
        )
        ON CONFLICT (codigo_externo) DO UPDATE SET
            nombre = EXCLUDED.nombre,
            descripcion = EXCLUDED.descripcion,
            estado_codigo = EXCLUDED.estado_codigo,
            fecha_cierre = EXCLUDED.fecha_cierre,
            participamos = EXCLUDED.participamos,
            updated_at = now()
        RETURNING id
        """,
        (
            codigo,
            nombre,
            descripcion or f"Proceso de prueba {codigo}",
            estado,
            monto,
            _dias(-10),
            cierre,
            f"QA-REF-{codigo}",
            f"CO1.BDOS.{codigo}",
            participamos,
        ),
    ).fetchone()
    return int(fila[0])


BULK_CANTIDAD = 40
_TEXTO_LARGO = (
    "Contratar el suministro, instalación, puesta en marcha y soporte de una plataforma "
    "integral de servicios tecnológicos para la entidad, incluyendo licenciamiento, "
    "capacitación, mesa de ayuda y garantía extendida durante toda la vigencia del contrato"
)


def _sembrar_masivos(conn) -> None:
    """Procesos QA-BULK para probar paginación, títulos largos y montos vacíos."""
    for i in range(1, BULK_CANTIDAD + 1):
        nombre = f"Proceso masivo {i:03d}"
        if i % 3 == 0:
            nombre = f"{nombre}: {_TEXTO_LARGO}"
        _upsert_licitacion(
            conn,
            f"QA-BULK-{i:03d}",
            nombre=nombre,
            cierre=_dias(30 + i),
            monto=None if i % 4 == 0 else 1_000_000 * i,
        )


def _documento(conn, licitacion_id: int, doc_id: str, nombre: str, texto: str) -> None:
    conn.execute(
        """
        INSERT INTO licitaciones_documentos (
            licitacion_id, id_documento, nombre, descripcion, extension, url,
            estado, storage_key, texto, texto_metodo, texto_paginas,
            texto_hash, texto_extraido_en
        ) VALUES (%s, %s, %s, %s, 'pdf', %s, 'listo', %s, %s, 'pdf', 8, %s, now())
        ON CONFLICT (licitacion_id, id_documento) DO UPDATE SET
            nombre = EXCLUDED.nombre,
            texto = EXCLUDED.texto,
            estado = 'listo',
            texto_extraido_en = now(),
            updated_at = now()
        """,
        (
            licitacion_id,
            doc_id,
            nombre,
            nombre,
            f"https://example.test/{doc_id}.pdf",
            f"qa/{doc_id}.pdf",
            texto,
            "qa-texto-" + doc_id,
        ),
    )


def _oferta(conn, licitacion_id: int, nit: str, nombre: str) -> None:
    conn.execute(
        """
        INSERT INTO licitaciones_ofertas (licitacion_id, nit_proveedor, nombre_proveedor)
        VALUES (%s, %s, %s)
        ON CONFLICT (licitacion_id, nit_proveedor) DO UPDATE SET
            nombre_proveedor = EXCLUDED.nombre_proveedor
        """,
        (licitacion_id, nit, nombre),
    )


def _contexto(documentos: int = 2) -> dict:
    return {
        "licitacion": {
            "codigo": "QA-OPEN-001",
            "nombre": "Servicios gestionados de nube y ciberseguridad",
            "organismo": "Entidad QA",
            "estadoCodigo": 101,
            "fechaCierre": _dias(5).isoformat(),
            "diasCierre": 5,
            "montoEstimado": 1_200_000_000,
            "moneda": "COP",
            "urlProceso": "https://community.secop.gov.co/",
        },
        "documentos": [
            {
                "id": 1,
                "nombre": "pliego-de-condiciones.pdf",
                "estado": "listo",
                "metodo": "pdf",
                "paginas": 8,
                "caracteres": 4200,
                "error": None,
            },
            {
                "id": 2,
                "nombre": "anexo-tecnico.pdf",
                "estado": "listo",
                "metodo": "ocr",
                "paginas": 4,
                "caracteres": 1800,
                "error": None,
            },
        ][:documentos],
        "oferentes": [
            {"nit": "900111222", "nombre": "Proveedor QA Uno"},
            {"nit": "900333444", "nombre": "Proveedor QA Dos"},
        ],
        "catalogo": [
            {
                "servicioId": 20,
                "linea": "Cloud",
                "nombre": "Cloud Services",
                "puntaje": 3,
                "terminos": ["cloud", "nube", "migración"],
            },
            {
                "servicioId": 24,
                "linea": "Ciberseguridad",
                "nombre": "SOC",
                "puntaje": 2,
                "terminos": ["soc", "monitoreo"],
            },
        ],
        "recopilacion": [
            {
                "fuente": "SECOP II - Procesos",
                "dataset": "p6dx-8zbt",
                "consulta": "id_del_proceso='QA-OPEN-001'",
                "filas": 1,
                "estado": "ok",
                "detalle": "Portafolio resuelto desde la base local",
                "consultadoEn": datetime.now(UTC).isoformat(),
                "datasetActualizadoEn": datetime(2026, 10, 25, 8, 44, tzinfo=UTC).isoformat(),
            },
            {
                "fuente": "SECOP Archivos",
                "dataset": "dmgg-8hin",
                "consulta": "proceso='CO1.BDOS.QA'",
                "filas": documentos,
                "estado": "ok",
                "detalle": None,
                "consultadoEn": datetime.now(UTC).isoformat(),
                "datasetActualizadoEn": datetime(2026, 10, 25, 8, 44, tzinfo=UTC).isoformat(),
            },
            {
                "fuente": "SECOP II - Proponentes",
                "dataset": "hgi6-6wh3",
                "consulta": "id_procedimiento IN (1)",
                "filas": 2,
                "estado": "ok",
                "detalle": None,
                "consultadoEn": datetime.now(UTC).isoformat(),
                "datasetActualizadoEn": datetime(2026, 10, 25, 8, 44, tzinfo=UTC).isoformat(),
            },
        ],
        "faltantes": ["anexo-economico.xlsx: tipo no soportado"],
        "totales": {
            "documentos": documentos,
            "conTexto": documentos,
            "oferentes": 2,
            "caracteresTexto": 6000,
        },
        "generadoEn": datetime.now(UTC).isoformat(),
    }


RESULTADO = {
    "resumenEjecutivo": (
        "Proceso viable para la empresa: la entidad requiere operación de nube y "
        "monitoreo de seguridad por 24 meses. El pliego exige experiencia "
        "acreditada y un aliado local para soporte presencial."
    ),
    "informacionClave": [
        "Presupuesto oficial: COP 1.200.000.000.",
        "Cierre en 5 días hábiles.",
        "Se exige certificación ISO 27001 vigente.",
    ],
    "riesgos": [
        "El plazo de cierre es corto para conseguir la certificación faltante.",
        "No se identificó anexo económico legible.",
    ],
    "preguntasEntidad": [
        "¿Se acepta certificación ISO 27001 en trámite?",
        "¿El soporte presencial puede ser subcontratado?",
    ],
    "relacionEmpresa": [
        {
            "servicio": "Cloud Services",
            "evidencia": "Migración y operación de nube híbrida.",
            "brecha": "Ninguna identificada.",
            "accion": "Presentar caso de éxito sectorial.",
        },
        {
            "servicio": "SOC",
            "evidencia": "Monitoreo 24x7 y respuesta a incidentes.",
            "brecha": "Requiere aliado para presencia local.",
            "accion": "Buscar aliado antes del cierre.",
        },
    ],
    "competencia": ["Proveedor QA Uno", "Proveedor QA Dos"],
    "evidencia": [
        {
            "documento": "pliego-de-condiciones.pdf",
            "pagina": 3,
            "cita": "El proponente deberá acreditar certificación ISO 27001.",
        }
    ],
    "recomendacion": {
        "decision": "participar",
        "confianza": 78,
        "condiciones": [
            "Conseguir aliado local para soporte presencial.",
            "Acreditar ISO 27001 antes del cierre.",
        ],
        "justificacion": "La capacidad técnica encaja; el riesgo es documental.",
    },
}


def _analisis_listo(conn, licitacion_id: int, solicitado_por: str, input_hash: str) -> None:
    conn.execute(
        """
        INSERT INTO analisis_presente (
            licitacion_id, perfil, estado, input_hash, solicitado_por,
            contexto, resultado, resumen, recomendacion, confianza, completed_at
        ) VALUES (%s, 'presente', 'listo', %s, %s, %s, %s, %s, 'participar', 78, now())
        ON CONFLICT (licitacion_id, perfil) DO UPDATE SET
            estado = 'listo', input_hash = EXCLUDED.input_hash,
            contexto = EXCLUDED.contexto, resultado = EXCLUDED.resultado,
            resumen = EXCLUDED.resumen, recomendacion = 'participar',
            confianza = 78, error = NULL, completed_at = now(), updated_at = now(),
            revisado_por = NULL, revisado_en = NULL, notas_revision = NULL
        """,
        (
            licitacion_id,
            input_hash,
            solicitado_por,
            Jsonb(_contexto()),
            Jsonb(RESULTADO),
            RESULTADO["resumenEjecutivo"],
        ),
    )


def _analisis_sin_ia(conn, licitacion_id: int, solicitado_por: str, input_hash: str) -> None:
    conn.execute(
        """
        INSERT INTO analisis_presente (
            licitacion_id, perfil, estado, input_hash, solicitado_por, contexto, error
        ) VALUES (%s, 'presente', 'sin_ia', %s, %s, %s, %s)
        ON CONFLICT (licitacion_id, perfil) DO UPDATE SET
            estado = 'sin_ia', input_hash = EXCLUDED.input_hash,
            contexto = EXCLUDED.contexto, error = EXCLUDED.error,
            resultado = NULL, resumen = NULL, recomendacion = NULL,
            confianza = NULL, updated_at = now()
        """,
        (
            licitacion_id,
            input_hash,
            solicitado_por,
            Jsonb(_contexto(documentos=1)),
            "La IA no está configurada. Define la API key en Administración → Configuración IA.",
        ),
    )


def sembrar(url: str) -> None:
    with psycopg.connect(url) as conn:
        _sql_limpiar(conn)
        ids = {
            email: _upsert_usuario(conn, email, nombre, rol)
            for email, nombre, rol in USUARIOS
        }
        admin = ids["qa-admin@licitdata.test"]
        usuario = ids["qa-analista@licitdata.test"]

        abierta = _upsert_licitacion(
            conn,
            "QA-OPEN-001",
            nombre="Servicios gestionados de nube y ciberseguridad",
            cierre=_dias(5),
            descripcion=(
                "Servicios de cloud, SOC, monitoreo y mesa de ayuda para la entidad."
            ),
        )
        seguida = _upsert_licitacion(
            conn,
            "QA-FOLLOW-002",
            nombre="Modernización de infraestructura y seguridad",
            cierre=_dias(3),
            monto=850_000_000,
        )
        _upsert_licitacion(
            conn,
            "QA-CLOSED-003",
            nombre="Proceso cerrado de prueba",
            cierre=_dias(-20),
            estado=106,
            participamos=True,
        )
        _sembrar_masivos(conn)

        _documento(
            conn,
            abierta,
            "QA-DOC-1",
            "pliego-de-condiciones.pdf",
            "El proponente deberá acreditar certificación ISO 27001 vigente. "
            "Se requiere operación de nube y monitoreo de seguridad.",
        )
        _documento(
            conn,
            abierta,
            "QA-DOC-2",
            "anexo-tecnico.pdf",
            "Alcance técnico: migración, operación cloud y centro de operaciones.",
        )
        _oferta(conn, abierta, "900111222", "Proveedor QA Uno")
        _oferta(conn, abierta, "900333444", "Proveedor QA Dos")

        conn.execute(
            "INSERT INTO licitaciones_seguidas (usuario_id, licitacion_id) "
            "VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (usuario, seguida),
        )
        conn.execute(
            "INSERT INTO preferencias_alerta_cierre (usuario_id, dias_antes, alcance) "
            "VALUES (%s, '{5,3,1}', 'ambas') "
            "ON CONFLICT (usuario_id) DO UPDATE SET dias_antes = EXCLUDED.dias_antes",
            (usuario,),
        )
        # Se borra antes de insertar: la semilla tiene que dejar la notificación
        # sin leer en cada corrida, aunque la anterior la haya marcado leída.
        conn.execute(
            "DELETE FROM notificaciones "
            "WHERE usuario_id = %s AND licitacion_codigo = 'QA-FOLLOW-002'",
            (usuario,),
        )
        # La alerta queda registrada como en el flujo real. Sin esto, el worker
        # que corre la sincronización diaria encuentra el proceso (cierra en 3
        # días) y crea una SEGUNDA notificación del mismo proceso: la pantalla
        # de notificaciones muestra el aviso duplicado y la suite E2E falla de
        # forma intermitente, según cuándo corra el worker.
        conn.execute(
            "DELETE FROM alertas_cierre_enviadas "
            "WHERE usuario_id = %s AND licitacion_id = %s",
            (usuario, seguida),
        )
        conn.execute(
            "INSERT INTO alertas_cierre_enviadas "
            "(usuario_id, licitacion_id, dias_antes, fecha_cierre_programada) "
            "VALUES (%s, %s, 3, %s)",
            (usuario, seguida, _dias(3).date()),
        )
        conn.execute(
            "INSERT INTO notificaciones "
            "(usuario_id, licitacion_id, licitacion_codigo, titulo, mensaje) "
            "VALUES (%s, %s, 'QA-FOLLOW-002', %s, %s)",
            (
                usuario,
                seguida,
                "Cierra en 3 días: Modernización de infraestructura y seguridad",
                "El proceso QA-FOLLOW-002 cierra en 3 días.",
            ),
        )

    repo = PostgresAnalisisRepository(_pool(url))
    with psycopg.connect(url) as conn:
        _analisis_listo(conn, abierta, admin, repo.hash_insumos(abierta))
        _analisis_sin_ia(conn, seguida, usuario, repo.hash_insumos(seguida))

    print("Datos de QA sembrados:")
    print(f"  usuarios: {', '.join(email for email, _, _ in USUARIOS)}")
    print(f"  contraseña: {PASSWORD}")
    print(f"  licitaciones: {', '.join(LICITACIONES)}")


def _pool(url: str):
    from psycopg_pool import ConnectionPool

    pool = ConnectionPool(url, min_size=1, max_size=2, open=True)
    return pool


def limpiar(url: str) -> None:
    with psycopg.connect(url) as conn:
        _sql_limpiar(conn)
    print("Datos de QA eliminados")


def main() -> int:
    parser = argparse.ArgumentParser(prog="qa_seed")
    parser.add_argument("--clean", action="store_true")
    parser.add_argument(
        "--database-url",
        default=os.getenv(
            "DATABASE_URL", "postgresql://postgres:postgres@localhost:5435/licitdata"
        ),
    )
    args = parser.parse_args()
    if args.clean:
        limpiar(args.database_url)
    else:
        sembrar(args.database_url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
