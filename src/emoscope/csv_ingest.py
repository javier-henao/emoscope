"""Ingesta y validación de comentarios por CSV.

El contrato es mínimo y explícito: dos columnas obligatorias, ``id`` y ``text``.
El archivo se decodifica como UTF-8 (con BOM opcional), se rechazan duplicados y
se aplican límites de filas y de longitud para proteger la demo.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass


class CsvValidationError(ValueError):
    """El CSV no cumple el contrato de entrada."""


@dataclass(frozen=True)
class CsvRow:
    id: str
    text: str

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise CsvValidationError("El id de una fila está vacío")
        if not self.text.strip():
            raise CsvValidationError("El texto de una fila está vacío")


def _decode(data: bytes | str) -> str:
    if isinstance(data, str):
        return data
    if not isinstance(data, (bytes, bytearray)):
        raise CsvValidationError("El CSV debe ser bytes o texto")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CsvValidationError("El CSV debe estar codificado en UTF-8") from exc


def _normalize_header(fieldnames: list[str] | None) -> dict[str, str]:
    if not fieldnames:
        raise CsvValidationError("El CSV está vacío o no tiene encabezados")
    mapping: dict[str, str] = {}
    for name in fieldnames:
        if name is None:
            continue
        normalized = name.strip().lower()
        if normalized in mapping:
            raise CsvValidationError(f"Columna duplicada: {normalized}")
        mapping[normalized] = name
    missing = {"id", "text"} - set(mapping)
    if missing:
        raise CsvValidationError(
            f"Faltan columnas obligatorias: {', '.join(sorted(missing))}. El CSV debe tener id,text"
        )
    return mapping


def parse_csv(
    data: bytes | str,
    *,
    max_rows: int = 500,
    max_text_length: int = 2000,
) -> list[CsvRow]:
    """Convierte un CSV en filas validadas, sin efectos secundarios."""
    if max_rows <= 0:
        raise CsvValidationError("max_rows debe ser positivo")
    if max_text_length <= 0:
        raise CsvValidationError("max_text_length debe ser positivo")

    content = _decode(data)
    if not content.strip():
        raise CsvValidationError("El CSV está vacío")

    reader = csv.DictReader(io.StringIO(content))
    headers = _normalize_header(reader.fieldnames)
    id_key, text_key = headers["id"], headers["text"]
    rows: list[CsvRow] = []
    seen: set[str] = set()

    for line_number, raw in enumerate(reader, start=2):
        row = dict(raw)
        extra = row.pop(None, None)
        if extra:
            raise CsvValidationError(
                f"Fila {line_number}: columnas extra; usa comillas para los textos con comas"
            )
        values = [value for value in row.values() if isinstance(value, str) and value.strip()]
        if not values:
            continue
        row_id = (row.get(id_key) or "").strip()
        text = (row.get(text_key) or "").strip()
        if not row_id:
            raise CsvValidationError(f"Fila {line_number}: id vacío")
        if not text:
            raise CsvValidationError(f"Fila {line_number}: text vacío")
        if len(row_id) > 64:
            raise CsvValidationError(f"Fila {line_number}: id demasiado largo")
        if len(text) > max_text_length:
            raise CsvValidationError(
                f"Fila {line_number}: text supera {max_text_length} caracteres"
            )
        if "\x00" in row_id or "\x00" in text:
            raise CsvValidationError(f"Fila {line_number}: contiene un byte NUL")
        if row_id in seen:
            raise CsvValidationError(f"Fila {line_number}: id duplicado ({row_id})")
        if len(rows) >= max_rows:
            raise CsvValidationError(f"El CSV supera el máximo de {max_rows} filas")
        seen.add(row_id)
        rows.append(CsvRow(id=row_id, text=text))

    if not rows:
        raise CsvValidationError("El CSV no contiene filas de datos")
    return rows
