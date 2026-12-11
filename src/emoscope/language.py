"""Detección de idioma: EmoScope solo analiza comentarios en español.

La validación es deliberadamente conservadora: un texto se rechaza únicamente
cuando otro idioma se detecta con claridad. Así se aceptan comentarios
informales, con errores o con anglicismos frecuentes («el delivery llegó
tarde», «pésimo el wifi»). El detector se construye una sola vez, incluye todos
los idiomas de Lingua y carga los modelos bajo demanda para no reservar cientos
de megabytes al arrancar.
"""

from __future__ import annotations

import re
from functools import lru_cache

from lingua import Language, LanguageDetector, LanguageDetectorBuilder

SPANISH_ERROR = "Solo se aceptan comentarios en español."

_CONFIDENCE_THRESHOLD = 0.35
_MARGIN_THRESHOLD = 0.25

# Palabras que delatan español aunque el detector se confunda por un
# anglicismo o por un texto muy corto. Se excluyen palabras compartidas con
# portugués, italiano o francés para no aceptar esos idiomas por accidente.
_SPANISH_MARKERS = frozenset(
    {
        "fue",
        "muy",
        "más",
        "pero",
        "gracias",
        "hola",
        "buenos",
        "buenas",
        "servicio",
        "atención",
        "producto",
        "llegó",
        "llegaron",
        "quiero",
        "necesito",
        "siempre",
        "también",
        "aquí",
        "señor",
        "señora",
        "día",
        "días",
    }
)
_WORD_RE = re.compile(r"[a-záéíóúüñ]+", re.IGNORECASE)


def _has_spanish_markers(text: str) -> bool:
    """Busca señales léxicas inequívocas de español."""
    return any(token in _SPANISH_MARKERS for token in _WORD_RE.findall(text.lower()))


@lru_cache(maxsize=1)
def _detector() -> LanguageDetector:
    """Construye el detector completo una sola vez por proceso.

    ``from_all_languages`` evita que un idioma no listado (alemán, ruso,
    japonés, etc.) se interprete como español. No se precargan todos los
    modelos: Lingua los carga de forma perezosa y los comparte entre procesos.
    """
    return LanguageDetectorBuilder.from_all_languages().build()


@lru_cache(maxsize=4096)
def is_spanish(text: str) -> bool:
    """Devuelve ``False`` solo cuando otro idioma se detecta con claridad.

    Un texto vacío, sin puntuación o ambiguo se considera aceptable: la
    validación de contenido se resuelve antes en el servicio y aquí se evita
    rechazar por una señal débil. La comparación usa todos los idiomas, no solo
    el conjunto romance, para no aceptar por error un texto en otro idioma.
    """
    if not isinstance(text, str) or not text.strip():
        return True
    scores = _detector().compute_language_confidence_values(text)
    if not scores:
        return True
    dominant = scores[0]
    if dominant.language == Language.SPANISH or _has_spanish_markers(text):
        return True
    spanish = next(
        (score.value for score in scores if score.language == Language.SPANISH),
        0.0,
    )
    clearly_other = (
        dominant.value >= _CONFIDENCE_THRESHOLD and dominant.value - spanish >= _MARGIN_THRESHOLD
    )
    return not clearly_other


def ensure_spanish(text: str) -> None:
    """Lanza ``ValueError`` con el mensaje contractual si el texto no es español."""
    if not is_spanish(text):
        raise ValueError(SPANISH_ERROR)


__all__ = ["SPANISH_ERROR", "ensure_spanish", "is_spanish"]
