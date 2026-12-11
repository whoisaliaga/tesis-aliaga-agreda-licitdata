"""TOTP: generación, verificación y URI de aprovisionamiento."""
from licitdata.shared import totp


def test_genera_y_verifica_el_codigo_actual():
    secreto = totp.generar_secreto()

    assert totp.verificar(secreto, totp.codigo(secreto))


def test_rechaza_un_codigo_incorrecto():
    secreto = totp.generar_secreto()

    assert not totp.verificar(secreto, "000000" if totp.codigo(secreto) != "000000" else "111111")
    assert not totp.verificar(secreto, "abc")
    assert not totp.verificar(secreto, "")


def test_acepta_el_paso_anterior_y_el_siguiente():
    secreto = totp.generar_secreto()
    ahora = 1_800_000_000.0

    assert totp.verificar(secreto, totp.codigo(secreto, momento=ahora - 30), momento=ahora)
    assert totp.verificar(secreto, totp.codigo(secreto, momento=ahora + 30), momento=ahora)
    assert not totp.verificar(
        secreto, totp.codigo(secreto, momento=ahora - 120), momento=ahora
    )


def test_la_uri_de_aprovisionamiento_lleva_el_secreto_y_el_emisor():
    secreto = totp.generar_secreto()

    uri = totp.provisioning_uri(secreto, email="ana@example.com")

    assert uri.startswith("otpauth://totp/")
    assert secreto in uri
    assert "issuer=LicitData" in uri
