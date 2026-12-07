from __future__ import annotations

import pytest

from emoscope.privacy import contains_pii, redact_pii


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Escribe a ana@example.com", "Escribe a [EMAIL]"),
        ("Mi correo es ANA.PEREZ+test@dominio.co", "Mi correo es [EMAIL]"),
        ("Llama al 3001234567", "Llama al [TELÉFONO]"),
        ("Llama al +57 300 123 4567", "Llama al [TELÉFONO]"),
        ("Cédula 10000001", "Cédula [ID]"),
        ("Cédula 123456789012345", "Cédula [ID]"),
        ("Correo ana@example.com y cel 3001234567", "Correo [EMAIL] y cel [TELÉFONO]"),
        ("Sin datos personales", "Sin datos personales"),
        ("  hola   mundo  ", "hola mundo"),
        ("", ""),
    ],
)
def test_redact_pii(text, expected):
    assert redact_pii(text) == expected


def test_five_digit_number_is_not_id():
    assert redact_pii("Pedido 12345") == "Pedido 12345"


def test_email_is_detected():
    assert contains_pii("ana@example.com")


def test_phone_is_detected():
    assert contains_pii("3001234567")


def test_id_is_detected():
    assert contains_pii("10000001")


def test_plain_text_has_no_pii():
    assert not contains_pii("El servicio llegó tarde")


def test_non_string_input():
    with pytest.raises(ValueError):
        redact_pii(123)
