"""Privacidad y minimización de datos.

El texto se analiza en memoria, pero no se guarda tal como llega: se enmascaran
correos, teléfonos, nombres, direcciones colombianas e identificadores antes de
persistir o mostrar el resultado.

Cobertura:

- Correos electrónicos.
- Teléfonos móviles/fijos de Colombia, con o sin ``+57`` y separadores.
- Cédulas de 6 a 15 dígitos en formato continuo, con puntos o con espacios.
- Direcciones que empiezan con Calle, Carrera, Cra, Cl, Av, Avenida,
  Transversal, TV, Diagonal o DG y continúan con un número.
- Nombres propios que siguen a ``soy`` o ``me llamo`` con mayúscula inicial y
  los que siguen a ``mi nombre es``, aunque vengan en minúscula o tras dos
  puntos. Se ignoran roles como ``cliente`` o ``usuario``.

Límites conocidos:

- Nombres sin marcador (``Carlos Pérez estuvo aquí``), en minúscula tras
  ``soy`` o ``me llamo``, alias o apodos no se detectan.
- Direcciones sin palabra clave (rurales, ``Km``, ``Manzana``, ``Conjunto``) o
  sin número no se detectan.
- Pasaportes u documentos alfanuméricos no se reconocen.
- Un número aislado con forma de cédula puede enmascararse; las pistas de
  precio (``$``, ``precio``, ``pesos``) y de tiempo (``minutos``, ``horas``)
  reducen los falsos positivos, pero no eliminan toda ambigüedad.
"""

from __future__ import annotations

import re

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+", re.IGNORECASE)
PHONE_RE = re.compile(r"(?<!\d)(?:\+?57[\s.-]?)?(?:3\d{2}|60\d)[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)")

ADDRESS_RE = re.compile(
    r"\b(?:calle|cll|cl|carrera|cra|kr|avenida|av|transversal|tv|diagonal|dg)\.?"
    r"\s+(?:[a-záéíóúñ]+\s+){0,6}"
    r"\d+[a-z]?"
    r"(?:\s*(?:#|n[oó]\.?|n[uú]m(?:ero)?\.?)\s*\d[\w-]*(?:[\s-]*\d[\w-]*)?)?"
    r"(?:\s+(?:bis|sur|norte|este|oeste|apto|apartamento|torre|bloque|interior|int|casa)"
    r"\b\.?(?:\s*\d[\w-]*)?)?",
    re.IGNORECASE,
)

_NAME_TITLE = r"(?:(?:[Ee]l|[Ll]a|[Dd]on|[Dd]oña|[Ss]eñor(?:a)?|[Ss]r\.?|[Ss]ra\.?)\s+)?"
_NAME_WORD = r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+"
_NAME_TAIL = r"(?:\s+(?:(?:de|del|la|las|los|san|santa)\s+)*[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+){0,3}"

NAME_RE = re.compile(
    r"((?i:\b(?:soy|me llamo)\b))"
    r"(\s*:?\s+)"
    r"(" + _NAME_TITLE + _NAME_WORD + _NAME_TAIL + r")"
)

_EXPLICIT_WORD = r"[A-Za-zÁÉÍÓÚÑáéíóúñ][a-záéíóúñ]+"
_EXPLICIT_TAIL = r"(?:\s+(?:(?:de|del|la|las|los|san|santa)\s+)*" + _EXPLICIT_WORD + r"){0,3}"
EXPLICIT_NAME_RE = re.compile(
    r"((?i:\bmi nombre es\b))"
    r"(\s*:?\s+)"
    r"(" + _NAME_TITLE + _EXPLICIT_WORD + _EXPLICIT_TAIL + r")"
)

GROUPED_ID_RE = re.compile(r"(?<!\d)\d{1,3}(?:[ .]\d{3})+(?!\d)")
CONTINUOUS_ID_RE = re.compile(r"(?<!\d)\d{6,15}(?!\d)")

_DOCUMENT_LABEL_RE = re.compile(
    r"(?i)\b(?:c[eé]dula|documento|identificaci[oó]n|nit|pasaporte|dni|cc|id)\b"
)
_PRICE_PREFIX_RE = re.compile(
    r"(?i)(?:\$|€|£|\b(?:precio|valor|cuesta|valen?|cost[oó]|pagu[eé]|pago|factura|"
    r"pesos|cop|usd|eur|d[oó]lares|euros|salario|sueldo|monto|total|compra|cuota|"
    r"abono|deuda|ingreso|tarifa|arriendo|cuenta))"
    r"(?:\s+(?:fue|es|son|era|de|del|por|:)){0,2}\s*$"
)
_PRICE_SUFFIX_RE = re.compile(r"(?i)^(?:[.,]\d{1,2})?\s*(?:pesos|cop|usd|eur|d[oó]lares|euros)\b")
_TIME_PREFIX_RE = re.compile(
    r"(?i)\b(?:espera|esper[eé]|tard[oó]|demor[oó]|dur[oó]|duraci[oó]n|tiempo|llevo)\b"
    r"(?:\s+(?:fue|es|son|de|del|por|:)){0,2}\s*$"
)
_TIME_SUFFIX_RE = re.compile(
    r"(?i)^\s*(?:minutos?|mins?|horas?|hrs?|segundos?|segs?|d[ií]as?|semanas?|"
    r"meses?|a[ñn]os?)\b"
)

_NON_NAME_WORDS = frozenset(
    {
        "cliente",
        "clienta",
        "usuario",
        "usuaria",
        "consumidor",
        "consumidora",
        "persona",
        "comprador",
        "compradora",
        "titular",
        "afiliado",
        "afiliada",
        "vecino",
        "vecina",
        "habitante",
        "trabajador",
        "trabajadora",
        "empleado",
        "empleada",
        "ciudadano",
        "ciudadana",
    }
)

_NAME_STOPWORDS = frozenset(
    {
        "el",
        "la",
        "los",
        "las",
        "un",
        "una",
        "unos",
        "unas",
        "mi",
        "mis",
        "tu",
        "tus",
        "su",
        "sus",
        "este",
        "esta",
        "estos",
        "estas",
        "ese",
        "esa",
        "esos",
        "esas",
        "aquel",
        "aquella",
        "muy",
        "mismo",
        "misma",
        "secreto",
        "privado",
        "privada",
        "comun",
        "común",
        "dificil",
        "difícil",
        "raro",
        "rara",
        "largo",
        "larga",
        "corto",
        "corta",
        "feo",
        "fea",
        "bonito",
        "bonita",
        "igual",
        "otro",
        "otra",
        "poco",
        "mucho",
        "nada",
        "algo",
        "solo",
        "sólo",
        "todo",
        "toda",
    }
)


def _redact_name(match: re.Match[str]) -> str:
    """Reemplaza un nombre salvo que en realidad sea un rol."""
    marker, spaces, name = match.group(1), match.group(2), match.group(3)
    tokens = [token.strip(".").lower() for token in name.split()]
    if any(token in _NON_NAME_WORDS for token in tokens):
        return match.group(0)
    return f"{marker}{spaces}[NOMBRE]"


def _redact_explicit_name(match: re.Match[str]) -> str:
    """Enmascara el nombre tras «mi nombre es», incluso en minúscula."""
    marker, spaces, name = match.group(1), match.group(2), match.group(3)
    first = name.split()[0].strip(".").lower()
    if first in _NON_NAME_WORDS or first in _NAME_STOPWORDS:
        return match.group(0)
    return f"{marker}{spaces}[NOMBRE]"


def _in_document_context(text: str, start: int, end: int) -> bool:
    """Busca etiquetas de documento cerca del número."""
    before = text[max(0, start - 30) : start]
    after = text[end : end + 20]
    return bool(_DOCUMENT_LABEL_RE.search(before) or _DOCUMENT_LABEL_RE.search(after))


def _looks_like_amount_or_time(text: str, start: int, end: int) -> bool:
    """Detecta precios, horas y unidades para no ocultarlos como cédulas."""
    before = text[max(0, start - 30) : start]
    after = text[end : end + 25]
    return bool(
        _PRICE_PREFIX_RE.search(before)
        or _TIME_PREFIX_RE.search(before)
        or _PRICE_SUFFIX_RE.search(after)
        or _TIME_SUFFIX_RE.search(after)
    )


def _redact_ids(text: str) -> str:
    """Enmascara cédulas conservando cifras de precio o de tiempo."""

    def replace(match: re.Match[str]) -> str:
        value = match.group(0)
        digits = re.sub(r"\D", "", value)
        if not 6 <= len(digits) <= 15:
            return value
        start, end = match.span()
        if _in_document_context(text, start, end):
            return "[ID]"
        if _looks_like_amount_or_time(text, start, end):
            return value
        return "[ID]"

    text = GROUPED_ID_RE.sub(replace, text)
    return CONTINUOUS_ID_RE.sub(replace, text)


def redact_pii(text: str) -> str:
    """Enmascara datos personales básicos y normaliza espacios."""
    if not isinstance(text, str):
        raise ValueError("text debe ser texto")
    redacted = EMAIL_RE.sub("[EMAIL]", text)
    redacted = PHONE_RE.sub("[TELÉFONO]", redacted)
    redacted = NAME_RE.sub(_redact_name, redacted)
    redacted = EXPLICIT_NAME_RE.sub(_redact_explicit_name, redacted)
    redacted = ADDRESS_RE.sub("[DIRECCIÓN]", redacted)
    redacted = _redact_ids(redacted)
    redacted = re.sub(r"[ \t]+", " ", redacted).strip()
    return redacted


def contains_pii(text: str) -> bool:
    """Indica si el texto contiene un patrón de dato personal reconocido."""
    if not isinstance(text, str):
        raise ValueError("text debe ser texto")
    normalized = re.sub(r"[ \t]+", " ", text).strip()
    return redact_pii(text) != normalized
