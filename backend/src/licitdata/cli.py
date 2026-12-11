"""CLI de operación: bootstrap y migración de datos."""
import argparse
import getpass
import os
import sys
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from licitdata.modules.documentos.application.service import DocumentosService
from licitdata.modules.documentos.infrastructure.archivos import SecopArchivosClient
from licitdata.modules.documentos.infrastructure.repository import PostgresDocumentosRepository
from licitdata.modules.identidad.domain.models import Rol
from licitdata.modules.identidad.domain.politicas import normalizar_email, validar_password
from licitdata.modules.identidad.infrastructure.hasher import Argon2Hasher
from licitdata.modules.identidad.infrastructure.repository import PostgresIdentidadRepository
from licitdata.modules.ingesta.application.service import IngestaService
from licitdata.modules.ingesta.infrastructure.repository import PostgresIngestaRepository
from licitdata.modules.ingesta.infrastructure.soda import SodaClient, cerrar_clientes
from licitdata.modules.notificaciones.application.service import NotificacionesService
from licitdata.modules.notificaciones.infrastructure.repository import (
    PostgresNotificacionesRepository,
)
from licitdata.modules.ofertas.application.service import OfertasService
from licitdata.modules.ofertas.infrastructure.repository import PostgresOfertasRepository
from licitdata.modules.ofertas.infrastructure.soda import SodaOfertas
from licitdata.shared import totp
from licitdata.shared.config import get_settings
from licitdata.shared.db import close_pool, get_pool
from licitdata.shared.secrets import cifrar, descifrar
from licitdata.shared.storage import get_almacenamiento

_ORIGEN_SQL = """
    SELECT l.codigo_externo, l.nombre, l.descripcion, l.organismo, l.nit_entidad,
           l.codigo_estado, l.tipo, l.moneda, l.monto_estimado,
           l.fecha_publicacion, l.fecha_cierre, l.fecha_adjudicacion,
           l.departamento, l.ciudad, l.link, l.referencia_proceso, l.codigo_unspsc,
           l.nombre_proveedor_adjudicado, l.nit_proveedor_adjudicado, l.valor_adjudicado,
           l.fase, l.tipo_contrato, l.area_codigos,
           l.n_manifestaciones, l.n_visualizaciones,
           (SELECT count(*) FROM licitaciones_ofertas o WHERE o.licitacion_id = l.id)
    FROM licitaciones l
    WHERE l.deleted_at IS NULL
      AND (%s::date IS NULL OR l.fecha_publicacion >= %s::date)
    ORDER BY l.fecha_publicacion DESC NULLS LAST, l.id DESC
    LIMIT %s
"""

_DESTINO_SQL = """
    INSERT INTO licitaciones (
        codigo_externo, nombre, descripcion, organismo, nit_entidad,
        estado_codigo, tipo_codigo, moneda_iso, monto_estimado,
        fecha_publicacion, fecha_cierre, fecha_adjudicacion,
        departamento_codigo, ciudad, url_proceso, referencia_proceso, codigo_unspsc,
        nombre_proveedor_adjudicado, nit_proveedor_adjudicado, valor_adjudicado,
        fase, tipo_contrato, area_codigos, manifestaciones_count, visualizaciones,
        oferentes_count
    ) VALUES (
        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s, %s, %s, %s, %s
    )
    ON CONFLICT (codigo_externo) DO UPDATE SET
        nombre = EXCLUDED.nombre,
        descripcion = EXCLUDED.descripcion,
        organismo = EXCLUDED.organismo,
        nit_entidad = EXCLUDED.nit_entidad,
        estado_codigo = EXCLUDED.estado_codigo,
        tipo_codigo = EXCLUDED.tipo_codigo,
        moneda_iso = EXCLUDED.moneda_iso,
        monto_estimado = EXCLUDED.monto_estimado,
        fecha_publicacion = EXCLUDED.fecha_publicacion,
        fecha_cierre = EXCLUDED.fecha_cierre,
        fecha_adjudicacion = EXCLUDED.fecha_adjudicacion,
        departamento_codigo = EXCLUDED.departamento_codigo,
        ciudad = EXCLUDED.ciudad,
        url_proceso = EXCLUDED.url_proceso,
        referencia_proceso = EXCLUDED.referencia_proceso,
        codigo_unspsc = EXCLUDED.codigo_unspsc,
        nombre_proveedor_adjudicado = EXCLUDED.nombre_proveedor_adjudicado,
        nit_proveedor_adjudicado = EXCLUDED.nit_proveedor_adjudicado,
        valor_adjudicado = EXCLUDED.valor_adjudicado,
        fase = EXCLUDED.fase,
        tipo_contrato = EXCLUDED.tipo_contrato,
        area_codigos = EXCLUDED.area_codigos,
        manifestaciones_count = EXCLUDED.manifestaciones_count,
        visualizaciones = EXCLUDED.visualizaciones,
        oferentes_count = EXCLUDED.oferentes_count,
        updated_at = now()
"""


_BOGOTA = ZoneInfo("America/Bogota")


def _con_bogota(valor):
    if valor is None:
        return None
    if valor.tzinfo is None:
        return valor.replace(tzinfo=_BOGOTA)
    return valor


def _crear_admin(args: argparse.Namespace) -> int:
    email = normalizar_email(args.email)
    nombre = (args.nombre or "").strip()
    if not nombre:
        print("El nombre es obligatorio", file=sys.stderr)
        return 2

    password = args.password or os.getenv("LICITDATA_ADMIN_PASSWORD")
    if not password:
        if not sys.stdin.isatty():
            print("Indica --password o define LICITDATA_ADMIN_PASSWORD", file=sys.stderr)
            return 2
        password = getpass.getpass("Contraseña del superadmin: ")

    try:
        settings = get_settings()
        validar_password(
            password,
            minimo=settings.password_min_length,
            requiere_mixta=settings.password_requiere_mixta,
        )
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 2

    repo = PostgresIdentidadRepository(get_pool())
    if repo.buscar_por_email(email) is not None:
        print(f"Ya existe un usuario con el email {email}", file=sys.stderr)
        return 1

    usuario = repo.crear_usuario(
        email=email,
        nombre=nombre,
        password_hash=Argon2Hasher().hash(password),
        rol=Rol.SUPERADMIN,
    )
    print(f"Superadmin creado: {usuario.email} ({usuario.id})")
    return 0


def _mfa_habilitar(args: argparse.Namespace) -> int:
    """Genera un secreto TOTP y lo deja pendiente de confirmación."""
    email = normalizar_email(args.email)
    repo = PostgresIdentidadRepository(get_pool())
    usuario = repo.buscar_por_email(email)
    if usuario is None:
        print(f"No existe un usuario con el email {email}", file=sys.stderr)
        return 1
    secreto = totp.generar_secreto()
    repo.guardar_mfa_pendiente(usuario.id, cifrar(secreto))
    print(f"Secreto TOTP (guardalo hasta confirmar): {secreto}")
    print(totp.provisioning_uri(secreto, email=usuario.email))
    print("Escaneá la URI y confirmá con: mfa-confirmar --email ... --codigo ...")
    return 0


def _mfa_confirmar(args: argparse.Namespace) -> int:
    email = normalizar_email(args.email)
    repo = PostgresIdentidadRepository(get_pool())
    usuario = repo.buscar_por_email(email)
    if usuario is None:
        print(f"No existe un usuario con el email {email}", file=sys.stderr)
        return 1
    cifrado = repo.mfa_secreto_cifrado(usuario.id)
    secreto = descifrar(cifrado) if cifrado else None
    if not secreto or not totp.verificar(secreto, args.codigo):
        print("Código inválido", file=sys.stderr)
        return 1
    repo.habilitar_mfa(usuario.id)
    print(f"MFA habilitado para {usuario.email}")
    return 0


def _mfa_deshabilitar(args: argparse.Namespace) -> int:
    email = normalizar_email(args.email)
    repo = PostgresIdentidadRepository(get_pool())
    usuario = repo.buscar_por_email(email)
    if usuario is None:
        print(f"No existe un usuario con el email {email}", file=sys.stderr)
        return 1
    repo.deshabilitar_mfa(usuario.id)
    print(f"MFA deshabilitado para {usuario.email}")
    return 0


def _sincronizar(args: argparse.Namespace) -> int:
    settings = get_settings()
    hasta = args.hasta or date.today()
    desde = args.desde or (hasta - timedelta(days=settings.sync_dias_atras))
    limite = args.limit or None

    fuente = SodaClient(
        settings.secop_base_url,
        app_token=settings.secop_app_token,
        page_size=settings.soda_page_size,
        timeout=settings.soda_timeout,
    )
    try:
        servicio = IngestaService(
            fuente,
            PostgresIngestaRepository(get_pool()),
            fuente_proponentes=fuente,
            nits_empresa=settings.nits_empresa,
            retencion_meses=settings.retencion_meses,
        )
        resultado = servicio.sincronizar(desde, hasta, limite=limite)
    finally:
        fuente.close()

    print(
        f"Sincronización {resultado.id} [{resultado.estado}] "
        f"{desde}..{hasta}: leídas={resultado.filas_leidas}, "
        f"insertadas={resultado.filas_insertadas}, "
        f"actualizadas={resultado.filas_actualizadas}, errores={resultado.errores}"
    )
    if resultado.mensaje:
        print(resultado.mensaje, file=sys.stderr)
    return 0 if resultado.estado == "ok" else 1


def _backfill(args: argparse.Namespace) -> int:
    settings = get_settings()
    fuente = SodaClient(
        settings.secop_base_url,
        app_token=settings.secop_app_token,
        page_size=settings.soda_page_size,
        timeout=settings.soda_timeout,
    )
    try:
        servicio = IngestaService(
            fuente,
            PostgresIngestaRepository(get_pool()),
            fuente_proponentes=fuente,
            nits_empresa=settings.nits_empresa,
            retencion_meses=0,
        )
        cursor = args.desde
        while cursor <= args.hasta:
            siguiente = (
                date(cursor.year + 1, 1, 1)
                if cursor.month == 12
                else date(cursor.year, cursor.month + 1, 1)
            )
            fin = min(siguiente - timedelta(days=1), args.hasta)
            resultado = servicio.rellenar(cursor, fin, limite=args.limit or None)
            print(
                f"{cursor}..{fin}: leídas={resultado.filas_leidas}, "
                f"insertadas={resultado.filas_insertadas}, "
                f"actualizadas={resultado.filas_actualizadas}, "
                f"errores={resultado.errores}"
            )
            cursor = fin + timedelta(days=1)
    finally:
        fuente.close()
    return 0


def _retener(args: argparse.Namespace) -> int:
    settings = get_settings()
    fuente = SodaClient(settings.secop_base_url)
    try:
        servicio = IngestaService(
            fuente,
            PostgresIngestaRepository(get_pool()),
            retencion_meses=args.meses,
        )
        retenidas = servicio.retener(meses=args.meses, hard=args.hard)
    finally:
        fuente.close()
    print(f"Retención aplicada ({'hard' if args.hard else 'soft'}): {retenidas} filas")
    return 0


def _marcar_participacion(args: argparse.Namespace) -> int:
    settings = get_settings()
    fuente = SodaClient(settings.secop_base_url)
    try:
        servicio = IngestaService(
            fuente,
            PostgresIngestaRepository(get_pool()),
            fuente_proponentes=fuente,
            nits_empresa=settings.nits_empresa,
        )
        marcadas = servicio.marcar_participacion()
    finally:
        fuente.close()
    print(f"Procesos marcados como participación: {marcadas}")
    return 0


def _sincronizar_oferentes(args: argparse.Namespace) -> int:
    settings = get_settings()
    fuente = SodaClient(
        settings.secop_base_url,
        app_token=settings.secop_app_token,
        page_size=settings.soda_page_size,
        timeout=settings.soda_timeout,
    )
    try:
        servicio = OfertasService(SodaOfertas(fuente), PostgresOfertasRepository(get_pool()))
        total = servicio.sincronizar_alcance()
    finally:
        fuente.close()
    print(f"Oferentes sincronizados: {total}")
    return 0


def _indexar_documentos(args: argparse.Namespace) -> int:
    settings = get_settings()
    fuente = SodaClient(
        settings.secop_base_url,
        app_token=settings.secop_app_token,
        page_size=settings.soda_page_size,
        timeout=settings.soda_timeout,
    )
    try:
        servicio = DocumentosService(
            SecopArchivosClient(fuente),
            PostgresDocumentosRepository(get_pool()),
            get_almacenamiento(),
            max_mb=settings.documento_max_mb,
            max_descarga=settings.documentos_max_descarga,
        )
        resumen = servicio.sincronizar_abiertas(limite=args.limite)
    finally:
        fuente.close()
    print(
        "Procesos revisados: {revisados} con documentos: {procesos} "
        "archivos: {archivos} errores: {errores}".format(**resumen)
    )
    return 0


def _generar_alertas(args: argparse.Namespace) -> int:
    servicio = NotificacionesService(PostgresNotificacionesRepository(get_pool()))
    print(f"Alertas creadas: {servicio.generar_alertas()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m licitdata.cli")
    sub = parser.add_subparsers(dest="comando", required=True)

    admin = sub.add_parser("crear-admin", help="Crea el primer usuario superadmin")
    admin.add_argument("--email", required=True)
    admin.add_argument("--nombre", required=True)
    admin.add_argument("--password", help="Si se omite, se lee LICITDATA_ADMIN_PASSWORD")
    admin.set_defaults(func=_crear_admin)

    sync = sub.add_parser("sincronizar", help="Sincroniza licitaciones desde SECOP II")
    sync.add_argument("--desde", type=date.fromisoformat)
    sync.add_argument("--hasta", type=date.fromisoformat)
    sync.add_argument("--limit", type=int, default=0, help="Máximo de filas; 0 = sin límite")
    sync.set_defaults(func=_sincronizar)

    backfill = sub.add_parser(
        "backfill", help="Carga histórica por fecha de publicación, sin retención"
    )
    backfill.add_argument("--desde", type=date.fromisoformat, required=True)
    backfill.add_argument("--hasta", type=date.fromisoformat, required=True)
    backfill.add_argument(
        "--limit", type=int, default=0, help="Máximo de filas por mes; 0 = todas"
    )
    backfill.set_defaults(func=_backfill)

    retener = sub.add_parser("retener", help="Aplica retención a licitaciones cerradas")
    retener.add_argument("--meses", type=int, default=24)
    retener.add_argument("--hard", action="store_true", help="Borra físicamente")
    retener.set_defaults(func=_retener)

    participacion = sub.add_parser(
        "marcar-participacion", help="Marca procesos donde la empresa es proponente"
    )
    participacion.set_defaults(func=_marcar_participacion)

    oferentes = sub.add_parser(
        "sincronizar-oferentes",
        help="Sincroniza oferentes de abiertas, participadas y seguidas",
    )
    oferentes.set_defaults(func=_sincronizar_oferentes)

    documentos = sub.add_parser(
        "documentos-indexar",
        help="Indexa documentos de procesos abiertos desde el volcado oficial",
    )
    documentos.add_argument("--limite", type=int, default=None)
    documentos.set_defaults(func=_indexar_documentos)

    alertas = sub.add_parser("generar-alertas", help="Genera alertas de cierre de hoy")
    alertas.set_defaults(func=_generar_alertas)

    mfa_habilitar = sub.add_parser(
        "mfa-habilitar", help="Genera el secreto TOTP de un usuario (pendiente)"
    )
    mfa_habilitar.add_argument("--email", required=True)
    mfa_habilitar.set_defaults(func=_mfa_habilitar)

    mfa_confirmar = sub.add_parser(
        "mfa-confirmar", help="Confirma y habilita el TOTP con un código"
    )
    mfa_confirmar.add_argument("--email", required=True)
    mfa_confirmar.add_argument("--codigo", required=True)
    mfa_confirmar.set_defaults(func=_mfa_confirmar)

    mfa_deshabilitar = sub.add_parser(
        "mfa-deshabilitar", help="Deshabilita el TOTP de un usuario"
    )
    mfa_deshabilitar.add_argument("--email", required=True)
    mfa_deshabilitar.set_defaults(func=_mfa_deshabilitar)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    finally:
        cerrar_clientes()
        close_pool()


if __name__ == "__main__":
    raise SystemExit(main())
