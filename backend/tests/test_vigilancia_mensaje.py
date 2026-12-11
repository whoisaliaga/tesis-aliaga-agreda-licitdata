"""Formato del mensaje de Telegram de una oportunidad."""
from datetime import UTC, datetime
from decimal import Decimal

from licitdata.modules.vigilancia.domain.mensaje import Boton, formatear_mensaje
from licitdata.modules.vigilancia.domain.models import EnvioPendiente

# Martes 2026-11-17 15:00 UTC = 10:00 en Bogotá.
_AHORA = datetime(2026, 11, 17, 15, 0, tzinfo=UTC)


def _envio(**cambios) -> EnvioPendiente:
    base = dict(
        id=1,
        licitacion_id=7,
        codigo="CO1.PCCNTR.123",
        nombre="Renovación de licenciamiento <API> & soporte",
        organismo="MINISTERIO DE HACIENDA Y CREDITO PUBLICO",
        monto_estimado=Decimal("1206705686"),
        moneda_iso="COP",
        fecha_cierre=datetime(2026, 11, 23, 15, 0, tzinfo=UTC),
        interes=72,
        motivos=["Incluye licenciamiento y soporte de API Management", "Monto relevante"],
        url_proceso="https://community.secop.gov.co/Public/Tendering/123",
        intentos=0,
    )
    base.update(cambios)
    return EnvioPendiente(**base)


def _formatear(envio, app_url="https://licitdata.example.com"):
    return formatear_mensaje(envio, zona="America/Bogota", app_url=app_url, ahora=_AHORA)


def test_encabezado_con_nivel_y_barra_de_interes():
    texto = _formatear(_envio()).texto

    assert texto.startswith("🟡 <b>Nueva oportunidad · Interés medio</b>")
    assert "<code>▰▰▰▰▰▰▰▱▱▱</code>  <b>72</b>/100" in texto


def test_niveles_de_interes():
    assert "🟢" in _formatear(_envio(interes=85)).texto.splitlines()[0]
    assert "Interés bajo" in _formatear(_envio(interes=40)).texto


def test_datos_con_iconos_escapados_y_dias_al_cierre():
    texto = _formatear(_envio()).texto

    assert "<b>Renovación de licenciamiento &lt;API&gt; &amp; soporte</b>" in texto
    assert "🏛 Ministerio De Hacienda Y Credito Publico" in texto
    assert "💰 $1.206.705.686 COP" in texto
    assert "⏳ 23/11/2026 10:00 · en 6 días" in texto


def test_cierre_hoy_y_manana_se_resaltan():
    hoy = _formatear(_envio(fecha_cierre=datetime(2026, 11, 17, 22, 0, tzinfo=UTC))).texto
    manana = _formatear(_envio(fecha_cierre=datetime(2026, 11, 18, 22, 0, tzinfo=UTC))).texto

    assert "<b>cierra hoy</b>" in hoy
    assert "<b>cierra mañana</b>" in manana


def test_motivos_acotados_y_origen_ia():
    texto = _formatear(_envio(motivos=["a", "b", "c", "d"])).texto

    assert "<b>Por qué interesa</b>" in texto
    assert "• c" in texto
    assert "• d" not in texto
    assert "<i>Evaluado por IA · código CO1.PCCNTR.123</i>" in texto


def test_motivos_de_reglas_sin_prefijo_tecnico():
    texto = _formatear(_envio(motivos=["[Reglas] Keyword 'nube' (+20)"])).texto

    assert "• Keyword 'nube' (+20)" in texto
    assert "[Reglas]" not in texto
    assert "Evaluado por reglas de vigilancia" in texto


def test_titulo_largo_se_recorta():
    texto = _formatear(_envio(nombre="x" * 400)).texto

    assert "x" * 179 + "…" in texto
    assert "x" * 181 not in texto


def test_botones_a_licitdata_y_secop():
    mensaje = _formatear(_envio())

    assert mensaje.botones == (
        Boton("📊 Abrir en LicitData", "https://licitdata.example.com/licitaciones/CO1.PCCNTR.123"),
        Boton("🔗 Ver en SECOP", "https://community.secop.gov.co/Public/Tendering/123"),
    )
    assert "<a href" not in mensaje.texto


def test_sin_boton_a_localhost_porque_telegram_lo_rechaza():
    mensaje = _formatear(_envio(), app_url="http://localhost:8183")

    assert [b.texto for b in mensaje.botones] == ["🔗 Ver en SECOP"]
