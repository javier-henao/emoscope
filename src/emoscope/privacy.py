"""Privacidad y minimización de datos.

El texto se analiza en memoria, pero no se guarda tal como llega: se enmascaran
correos, teléfonos e identificadores antes de persistir o mostrar el resultado.
"""

from __future__ import annotations

import re

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+", re.IGNORECASE)
PHONE_RE = re.compile(r"(?<!\d)(?:\+?57[\s.-]?)?(?:3\d{2}|60\d)[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)")
ID_RE = re.compile(r"(?<!\d)\d{6,15}(?!\d)")


def redact_pii(text: str) -> str:
    """Enmascara datos personales básicos y normaliza espacios."""
    if not isinstance(text, str):
        raise ValueError("text debe ser texto")
    redacted = EMAIL_RE.sub("[EMAIL]", text)
    redacted = PHONE_RE.sub("[TELÉFONO]", redacted)
    redacted = ID_RE.sub("[ID]", redacted)
    redacted = re.sub(r"[ \t]+", " ", redacted).strip()
    return redacted


def contains_pii(text: str) -> bool:
    """Indica si el texto contiene un patrón de dato personal reconocido."""
    return bool(EMAIL_RE.search(text) or PHONE_RE.search(text) or ID_RE.search(text))
