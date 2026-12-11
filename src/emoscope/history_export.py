"""Exportación del historial a CSV compatible con Excel."""

from __future__ import annotations

import csv
import re
import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from io import StringIO
from urllib.parse import quote

from emoscope.privacy import redact_pii
from emoscope.repository import StoredAnalysis

EXPORT_COLUMNS = (
    "id",
    "fecha",
    "texto",
    "sentimiento",
    "emoción",
    "urgente",
    "motivo",
    "revisado",
)

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")
DEFAULT_FILTER = "todos"
CSV_EXTENSION = ".csv"
MAX_FILENAME_STEM = 80
BOM = "\ufeff"

INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f\u2028\u2029]')
WHITESPACE = re.compile(r"\s+")
WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}


@dataclass(frozen=True)
class ExportFilter:
    """Filtro de exportación y su traducción a columnas del repositorio."""

    key: str
    label: str
    urgent: bool | None = None
    reviewed: bool | None = None
    sentiment: str | None = None


EXPORT_FILTERS: dict[str, ExportFilter] = {
    "todos": ExportFilter("todos", "Todo el historial"),
    "pendientes": ExportFilter("pendientes", "Pendientes", reviewed=False),
    "revisados": ExportFilter("revisados", "Revisados", reviewed=True),
    "urgentes": ExportFilter("urgentes", "Urgentes", urgent=True),
    "negativos": ExportFilter("negativos", "Negativos", sentiment="NEG"),
}


def resolve_export_filter(value: str | None) -> ExportFilter:
    """Normaliza el filtro solicitado y cae en ``todos`` si no se reconoce."""
    key = (value or "").strip().lower()
    return EXPORT_FILTERS.get(key, EXPORT_FILTERS[DEFAULT_FILTER])


def default_export_filename(
    filter_key: str = DEFAULT_FILTER,
    *,
    today: date | None = None,
) -> str:
    """Genera ``emoscope_<filtro>_<fecha>.csv`` con un filtro ya validado."""
    key = resolve_export_filter(filter_key).key
    stamp = (today or datetime.now(UTC).date()).isoformat()
    return f"emoscope_{key}_{stamp}{CSV_EXTENSION}"


def sanitize_filename(name: str | None, fallback: str) -> str:
    """Devuelve un nombre de archivo seguro para Windows y para la cabecera HTTP."""
    candidate = (name or "").strip()
    if not candidate:
        return fallback

    candidate = candidate.replace("\\", "/").split("/")[-1]
    candidate = INVALID_FILENAME_CHARS.sub("", candidate)
    candidate = WHITESPACE.sub(" ", candidate).strip(" .")
    stem = (
        candidate[: -len(CSV_EXTENSION)] if candidate.lower().endswith(CSV_EXTENSION) else candidate
    )
    stem = stem.strip(" .")
    if not stem:
        return fallback
    if stem.split(".")[0].strip().upper() in WINDOWS_RESERVED_NAMES:
        stem = f"_{stem}"
    stem = stem[:MAX_FILENAME_STEM].rstrip(" .")
    return f"{stem or 'emoscope'}{CSV_EXTENSION}"


def content_disposition(filename: str) -> str:
    """Construye una cabecera segura con respaldo ASCII y variante UTF-8."""
    fallback = unicodedata.normalize("NFKD", filename).encode("ascii", "ignore").decode("ascii")
    fallback = sanitize_filename(fallback, default_export_filename())
    encoded = quote(filename, safe="")
    return f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{encoded}"


def sanitize_spreadsheet_cell(value: object) -> str:
    """Evita que Excel interprete una celda como fórmula."""
    text = "" if value is None else str(value)
    if text.startswith(FORMULA_PREFIXES):
        return "'" + text
    return text


def _record_row(record: StoredAnalysis) -> list[str]:
    analysis = record.analysis
    return [
        analysis.id,
        record.created_at,
        # Re-enmascara al exportar: cubre registros antiguos guardados antes de
        # ampliar la cobertura de nombres, direcciones y cédulas.
        redact_pii(analysis.text),
        analysis.sentiment_label,
        analysis.emotion_label,
        "Sí" if analysis.urgent else "No",
        analysis.urgency_reason,
        "Sí" if analysis.reviewed else "No",
    ]


def _csv_line(values: Iterable[object]) -> str:
    """Serializa una fila con el mismo fin de línea que Excel espera."""
    output = StringIO(newline="")
    csv.writer(output, lineterminator="\r\n").writerow(
        [sanitize_spreadsheet_cell(value) for value in values]
    )
    return output.getvalue()


def iter_history_csv(records: Iterable[StoredAnalysis]) -> Iterator[str]:
    """Genera el CSV por filas para no duplicar el historial en memoria."""
    yield BOM + _csv_line(EXPORT_COLUMNS)
    for record in records:
        yield _csv_line(_record_row(record))


def build_history_csv(records: Iterable[StoredAnalysis]) -> bytes:
    """Construye el CSV completo con BOM UTF-8 y celdas neutralizadas."""
    return "".join(iter_history_csv(records)).encode("utf-8")
