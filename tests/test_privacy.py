from __future__ import annotations

import pytest

from emoscope.privacy import contains_pii, redact_pii

SAMPLE = (
    "Soy Carlos Pérez, vivo en la Calle 10 # 5-20, mi cédula es 1.234.567.890 "
    "y mi celular 300 123 4567. Pésimo servicio."
)
SAMPLE_REDACTED = (
    "Soy [NOMBRE], vivo en la [DIRECCIÓN], mi cédula es [ID] "
    "y mi celular [TELÉFONO]. Pésimo servicio."
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Escribe a ana@example.com", "Escribe a [EMAIL]"),
        ("Mi correo es ANA.PEREZ+test@dominio.co", "Mi correo es [EMAIL]"),
        ("Llama al 3001234567", "Llama al [TELÉFONO]"),
        ("Llama al +57 300 123 4567", "Llama al [TELÉFONO]"),
        ("Cédula 10000001", "Cédula [ID]"),
        ("Cédula 123456789012345", "Cédula [ID]"),
        ("Cédula 1.234.567.890", "Cédula [ID]"),
        ("Cédula 1 234 567 890", "Cédula [ID]"),
        ("Mi documento es 12.345.678", "Mi documento es [ID]"),
        ("CC 10203040", "CC [ID]"),
        ("Correo ana@example.com y cel 3001234567", "Correo [EMAIL] y cel [TELÉFONO]"),
        ("Sin datos personales", "Sin datos personales"),
        ("  hola   mundo  ", "hola mundo"),
        ("", ""),
    ],
)
def test_redact_pii(text, expected):
    assert redact_pii(text) == expected


def test_redacts_full_sample():
    assert redact_pii(SAMPLE) == SAMPLE_REDACTED


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Vivo en Calle 10 # 5-20", "Vivo en [DIRECCIÓN]"),
        ("Vivo en Carrera 45 No. 12-34", "Vivo en [DIRECCIÓN]"),
        ("Vivo en Cra 7 # 12-34", "Vivo en [DIRECCIÓN]"),
        ("Vivo en Cl 10 # 5-20", "Vivo en [DIRECCIÓN]"),
        ("Vivo en Av. Siempre Viva 123", "Vivo en [DIRECCIÓN]"),
        ("Vivo en Transversal 5 # 10-20", "Vivo en [DIRECCIÓN]"),
        ("Vivo en Diagonal 6 # 3-45", "Vivo en [DIRECCIÓN]"),
    ],
)
def test_redacts_colombian_addresses(text, expected):
    assert redact_pii(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Soy Carlos Pérez", "Soy [NOMBRE]"),
        ("Me llamo Ana María Gómez", "Me llamo [NOMBRE]"),
        ("Mi nombre es Juan de la Cruz", "Mi nombre es [NOMBRE]"),
        ("Mi nombre es Juan", "Mi nombre es [NOMBRE]"),
        ("mi nombre es juan pérez", "mi nombre es [NOMBRE]"),
        ("Mi nombre es: Juan", "Mi nombre es: [NOMBRE]"),
        ("Mi nombre es : ana maría", "Mi nombre es : [NOMBRE]"),
        ("Soy cliente", "Soy cliente"),
        ("Soy Cliente", "Soy Cliente"),
        ("Soy cliente frecuente", "Soy cliente frecuente"),
        ("Soy el cliente", "Soy el cliente"),
        ("Mi nombre es cliente", "Mi nombre es cliente"),
        ("Mi nombre es un secreto", "Mi nombre es un secreto"),
    ],
)
def test_redacts_names_after_markers(text, expected):
    assert redact_pii(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "El producto cuesta $1.234.567",
        "El precio es 1.234.567",
        "El salario es 1.500.000",
        "El total fue de 1.500.000",
        "Pagué 1.234.567 pesos",
        "La espera fue de 150000",
        "Llevo 180000 segundos esperando",
        "Son las 10:30 de la mañana",
        "Llevo 40 minutos en la fila",
        "Pedido 12345",
    ],
)
def test_does_not_redact_normal_figures(text):
    assert redact_pii(text) == text


def test_five_digit_number_is_not_id():
    assert redact_pii("Pedido 12345") == "Pedido 12345"


@pytest.mark.parametrize(
    "text",
    [
        "ana@example.com",
        "3001234567",
        "10000001",
        "Cédula 1.234.567.890",
        "Vivo en Calle 10 # 5-20",
        "Soy Carlos Pérez",
        "mi nombre es juan pérez",
        "Mi nombre es: Ana",
    ],
)
def test_pii_is_detected(text):
    assert contains_pii(text)


@pytest.mark.parametrize(
    "text",
    [
        "El servicio llegó tarde",
        "Soy cliente",
        "Mi nombre es un secreto",
        "El precio es 1.234.567",
        "Llevo 40 minutos",
    ],
)
def test_plain_text_has_no_pii(text):
    assert not contains_pii(text)


def test_non_string_input():
    with pytest.raises(ValueError):
        redact_pii(123)


def test_non_string_input_in_contains_pii():
    with pytest.raises(ValueError):
        contains_pii(123)
