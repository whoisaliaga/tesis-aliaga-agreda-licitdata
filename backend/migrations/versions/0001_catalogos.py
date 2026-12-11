"""Catálogos maestros: esquema y datos de referencia.

Revision ID: 0001_catalogos
Revises:
Create Date: 2026-10-24

Los datos corresponden al contrato vigente verificado contra la base de datos del
sistema anterior: 15 estados SECOP II, 18 modalidades, 2 monedas, 6 áreas de negocio
y 33 departamentos de Colombia.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_catalogos"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


ESTADOS = [
    (101, "Presentación de oferta", "Proceso abierto recibiendo ofertas"),
    (102, "Fase de ofertas", "En etapa de ofertas"),
    (103, "Presentación de observaciones", "Etapa de observaciones al pliego"),
    (104, "Manifestación de interés (Menor Cuantía)", "Menor cuantía en manifestación de interés"),
    (105, "Adjudicado", "Proceso con adjudicatario"),
    (106, "No Definido", "Estado no informado por la fuente"),
    (107, "Fase de Selección (Presentación de ofertas)", "Selección con presentación de ofertas"),
    (108, "Proceso de ofertas", "Proceso de ofertas"),
    (109, "Selección de ofertas (borrador)", "Borrador de selección"),
    (110, "Envío de aclaraciones", "Etapa de envío de aclaraciones al proceso"),
    (111, "Fase de estimación", "Etapa de estimación del proceso"),
    (112, "Fase de Concurso", "Concurso"),
    (113, "Pré-Calificación de competidores", "Precalificación"),
    (114, "Presentación de oferta (precalificación)", "Oferta en precalificación"),
    (115, "Presentación de observaciones (precalificación)", "Observaciones en precalificación"),
]

TIPOS = [
    ("C-DIR", "Contratación directa", "c-dir", "Contratación directa"),
    ("C-DIR-OF", "Contratación Directa (con ofertas)", "c-dir-of", "Directa con ofertas"),
    ("CM", "Concurso de méritos abierto", "cm", "Concurso de méritos"),
    ("CM-PRE", "Concurso de méritos con precalificación", "cm-pre", "Concurso con precalificación"),
    ("EN-SC", "Enajenación de bienes con sobre cerrado", "en-sc", "Enajenación sobre cerrado"),
    ("EN-SUB", "Enajenación de bienes con subasta", "en-sub", "Enajenación con subasta"),
    ("LIC-AMP", "Licitación Pública Acuerdo Marco de Precios", "lic-amp", "Acuerdo marco de precios"),
    ("LIC-OBRA", "Licitación pública Obra Pública", "lic-obra", "Obra pública"),
    ("LIC-PUB", "Licitación pública", "lic-pub", "Convocatoria pública abierta"),
    ("MIN-C", "Mínima cuantía", "min-c", "Procesos de mínima cuantía"),
    ("ND", "No Definido", "nd", "Modalidad no informada"),
    ("R-ESP", "Contratación régimen especial", "r-esp", "Régimen especial"),
    ("R-ESP-OF", "Contratación régimen especial (con ofertas)", "r-esp-of", "Régimen especial con ofertas"),
    ("SA-SI", "Selección abreviada subasta inversa", "sa-si", "Subasta inversa"),
    ("SAMC", "Selección Abreviada de Menor Cuantía", "samc", "Menor cuantía con manifestación de interés"),
    ("SAMC-SI", "SAMC Sin Manifestación de Interés", "samc-si", "Selección Abreviada Menor Cuantía sin manifestación de interés"),
    ("SOL-INF", "Solicitud de información a los Proveedores", "sol-inf", "Solicitud de información (no es proceso de compra)"),
    ("SUB-P", "Subasta de prueba", "sub-p", "Subasta de prueba"),
]

MONEDAS = [
    (1, "Peso Colombiano", "$", "COP"),
    (2, "Dólar Americano", "US$", "USD"),
]

AREAS = [
    (
        1,
        "Cloud",
        [
            "cloud", "nube", "computación en la nube", "servicios en la nube", "aws",
            "amazon web services", "google cloud", "gcp", "azure", "microsoft azure",
            "infraestructura como servicio", "iaas", "paas", "saas", "centro de datos",
            "data center", "servidores", "hosting", "colocation", "almacenamiento en la nube",
            "migración a la nube", "cloud migration", "kubernetes", "k8s", "contenedores",
            "docker", "serverless", "virtualización", "vmware", "openstack",
            "disaster recovery cloud", "backup cloud", "alta disponibilidad cloud",
            "cloud público", "cloud privado", "cloud híbrido", "multi-cloud", "finops",
        ],
    ),
    (
        2,
        "Ciberseguridad",
        [
            "ciberseguridad", "seguridad informática", "seguridad de la información",
            "seguridad ti", "infosec", "cybersecurity", "soc",
            "centro de operaciones de seguridad", "monitoreo de seguridad", "siem",
            "soar", "vulnerabilidades", "gestión de vulnerabilidades",
            "escaneo de vulnerabilidades", "pentesting", "test de penetración",
            "pruebas de penetración", "ethical hacking", "red team", "blue team",
            "ciberataque", "ransomware", "phishing", "malware", "antimalware", "edr",
            "xdr", "threat hunting", "inteligencia de amenazas", "incident response",
            "respuesta a incidentes", "forense digital", "firewall", "waf", "ids", "ips",
            "ddos", "zero trust", "confianza cero", "sase", "ztna", "autenticación",
            "mfa", "single sign on", "sso", "iam", "pam", "certificados digitales", "pki",
            "firma electrónica", "cifrado", "encriptación", "tls", "ssl", "ipsec", "vpn",
            "respaldo de datos", "backup", "recuperación de datos", "dlp",
            "iso 27001", "nist", "pci dss", "auditoría de seguridad", "devsecops",
            "cloud security", "seguridad cloud", "container security",
        ],
    ),
    (
        3,
        "Digital",
        [
            "transformación digital", "digitalización", "modernización", "desarrollo de software",
            "fábrica de software", "aplicación web", "web app", "progressive web app", "pwa",
            "aplicación móvil", "app móvil", "app nativa", "flutter", "react native", "kotlin",
            "swift", "sistema web", "plataforma web", "portal web", "intranet", "extranet",
            "sistema de gestión", "erp", "crm", "hris", "lms", "bpm",
            "integración de sistemas", "api", "rest", "graphql", "soap", "middleware",
            "ipaas", "microservicios", "arquitectura microservicios", "event driven", "kafka",
            "rabbitmq", "inteligencia artificial", "ia", "ai", "machine learning", "ml",
            "deep learning", "analítica de datos", "data analytics", "business intelligence",
            "bi", "big data", "data lake", "data warehouse", "etl", "data pipeline",
            "visualización datos", "dashboard", "reporting", "kpi", "nlp",
            "procesamiento lenguaje natural", "computer vision", "generative ai", "genai",
            "llm", "chatbot", "asistente virtual", "rpa", "automatización robótica",
            "low code", "no code", "experiencia de usuario", "ux", "usabilidad",
            "accesibilidad", "wcag", "e-commerce", "ecommerce", "marketplace",
            "pasarela pagos",
        ],
    ),
    (
        4,
        "Infraestructura y Data Center",
        [
            "data center", "centro de datos", "colocation", "sala de servidores", "rack",
            "servidores físicos", "hardware", "cableado estructurado", "ups",
            "climatización de precisión", "arriendo de servidores",
            "infraestructura tecnológica", "almacenamiento de datos", "storage",
            "virtualización", "respaldo físico",
        ],
    ),
    (
        5,
        "Redes y Telecomunicaciones",
        [
            "red de datos", "redes de comunicaciones", "conectividad", "enlace de datos",
            "fibra óptica", "wan", "lan", "wifi", "telecomunicaciones", "ancho de banda",
            "proveedor de internet", "enlace dedicado", "switch", "router",
            "firewall perimetral", "telefonía ip", "videoconferencia",
        ],
    ),
    (
        6,
        "Soporte y Outsourcing TI",
        [
            "mesa de ayuda", "service desk", "help desk", "soporte técnico",
            "soporte informático", "outsourcing de ti", "externalización de servicios ti",
            "sla", "acuerdo de nivel de servicio", "administración de sistemas",
            "operación de plataformas", "monitoreo de plataformas",
        ],
    ),
]

DEPARTAMENTOS = [
    ("05", "Antioquia"),
    ("08", "Atlántico"),
    ("11", "Distrito Capital de Bogotá"),
    ("13", "Bolívar"),
    ("15", "Boyacá"),
    ("17", "Caldas"),
    ("18", "Caquetá"),
    ("19", "Cauca"),
    ("20", "Cesar"),
    ("23", "Córdoba"),
    ("25", "Cundinamarca"),
    ("27", "Chocó"),
    ("41", "Huila"),
    ("44", "La Guajira"),
    ("47", "Magdalena"),
    ("50", "Meta"),
    ("52", "Nariño"),
    ("54", "Norte de Santander"),
    ("63", "Quindío"),
    ("66", "Risaralda"),
    ("68", "Santander"),
    ("70", "Sucre"),
    ("73", "Tolima"),
    ("76", "Valle del Cauca"),
    ("81", "Arauca"),
    ("85", "Casanare"),
    ("86", "Putumayo"),
    ("88", "San Andrés, Providencia y Santa Catalina"),
    ("91", "Amazonas"),
    ("94", "Guainía"),
    ("95", "Guaviare"),
    ("97", "Vaupés"),
    ("99", "Vichada"),
]


def upgrade() -> None:
    estados = op.create_table(
        "estados_licitacion",
        sa.Column("codigo", sa.SmallInteger(), primary_key=True),
        sa.Column("nombre", sa.String(80), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.bulk_insert(
        estados,
        [
            {"codigo": c, "nombre": n, "descripcion": d}
            for c, n, d in ESTADOS
        ],
    )

    tipos = op.create_table(
        "tipos_licitacion",
        sa.Column("codigo", sa.String(10), primary_key=True),
        sa.Column("nombre", sa.String(120), nullable=False),
        sa.Column("slug", sa.String(30), nullable=False, unique=True),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.bulk_insert(
        tipos,
        [
            {"codigo": c, "nombre": n, "slug": s, "descripcion": d}
            for c, n, s, d in TIPOS
        ],
    )

    monedas = op.create_table(
        "monedas",
        sa.Column("codigo", sa.SmallInteger(), primary_key=True),
        sa.Column("nombre", sa.String(60), nullable=False),
        sa.Column("simbolo", sa.String(5), nullable=False),
        sa.Column("codigo_iso", sa.String(3), nullable=False, unique=True),
    )
    op.bulk_insert(
        monedas,
        [
            {"codigo": c, "nombre": n, "simbolo": s, "codigo_iso": iso}
            for c, n, s, iso in MONEDAS
        ],
    )

    areas = op.create_table(
        "areas_negocio",
        sa.Column("codigo", sa.SmallInteger(), primary_key=True),
        sa.Column("nombre", sa.String(60), nullable=False),
        sa.Column("palabras_clave", sa.ARRAY(sa.Text()), nullable=False, server_default="{}"),
    )
    op.bulk_insert(
        areas,
        [
            {"codigo": c, "nombre": n, "palabras_clave": k}
            for c, n, k in AREAS
        ],
    )

    departamentos = op.create_table(
        "departamentos",
        sa.Column("codigo", sa.String(2), primary_key=True),
        sa.Column("nombre", sa.String(80), nullable=False),
    )
    op.bulk_insert(
        departamentos,
        [{"codigo": c, "nombre": n} for c, n in DEPARTAMENTOS],
    )


def downgrade() -> None:
    op.drop_table("departamentos")
    op.drop_table("areas_negocio")
    op.drop_table("monedas")
    op.drop_table("tipos_licitacion")
    op.drop_table("estados_licitacion")
