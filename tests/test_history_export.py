from __future__ import annotations

import codecs
import csv
from datetime import date
from io import StringIO

import pytest

from emoscope.domain import Analysis, Emotion, Sentiment
from emoscope.history_export import (
    EXPORT_COLUMNS,
    EXPORT_FILTERS,
    build_history_csv,
    content_disposition,
    default_export_filename,
    resolve_export_filter,
    sanitize_filename,
    sanitize_spreadsheet_cell,
)
from emoscope.repository import StoredAnalysis


def _stored(
    *,
    analysis_id: str = "a-1",
    text: str = "Excelente atención, ¡feliz!",
    sentiment: Sentiment = Sentiment.POS,
    sentiment_score: float = 0.9,
    emotion: Emotion = Emotion.JOY,
    emotion_score: float = 0.8,
    urgent: bool = False,
    urgency_reason: str = "Sin señales de urgencia.",
    model_version: str = "demo",
    reviewed: bool = False,
    created_at: str = "2026-12-10T12:00:00+00:00",
) -> StoredAnalysis:
    return StoredAnalysis(
        created_at=created_at,
        analysis=Analysis(
            id=analysis_id,
            text=text,
            sentiment=sentiment,
            sentiment_score=sentiment_score,
            emotion=emotion,
            emotion_score=emotion_score,
            urgent=urgent,
            urgency_reason=urgency_reason,
            model_version=model_version,
            reviewed=reviewed,
        ),
    )


def _rows(content: bytes) -> list[list[str]]:
    return list(csv.reader(StringIO(content.decode("utf-8-sig"))))


class TestBuildHistoryCsv:
    def test_has_bom_headers_and_spanish_labels(self):
        content = build_history_csv([_stored(reviewed=True)])

        assert content.startswith(codecs.BOM_UTF8)
        decoded = content.decode("utf-8-sig")
        assert "\r\n" in decoded
        assert _rows(content) == [
            list(EXPORT_COLUMNS),
            [
                "a-1",
                "2026-12-10T12:00:00+00:00",
                "Excelente atención, ¡feliz!",
                "Positivo",
                "Alegría",
                "No",
                "Sin señales de urgencia.",
                "Sí",
            ],
        ]

    def test_empty_history_has_only_the_header(self):
        content = build_history_csv([])

        assert content.startswith(codecs.BOM_UTF8)
        assert _rows(content) == [list(EXPORT_COLUMNS)]

    def test_quotes_commas_quotes_and_newlines_round_trip(self):
        text = 'Dijo "hola",\ny luego se fue'

        rows = _rows(build_history_csv([_stored(text=text)]))

        assert rows[1][2] == text

    def test_redacts_legacy_pii_again_on_export(self):
        content = build_history_csv(
            [
                _stored(
                    text=(
                        "Escribe a ana@example.com o llama al 300 123 4567. "
                        "Vivo en Calle 45 # 12-34."
                    )
                )
            ]
        )

        exported = _rows(content)[1][2]
        assert "ana@example.com" not in exported
        assert "300 123 4567" not in exported
        assert "Calle 45" not in exported
        assert "[EMAIL]" in exported
        assert "[TELÉFONO]" in exported
        assert "[DIRECCIÓN]" in exported

    def test_sanitizes_every_dangerous_data_cell(self):
        content = build_history_csv(
            [
                _stored(
                    analysis_id="=id",
                    text="+texto",
                    urgency_reason="@motivo",
                )
            ]
        )

        row = _rows(content)[1]
        assert row[0] == "'=id"
        assert row[2] == "'+texto"
        assert row[6] == "'@motivo"


class TestSanitizeSpreadsheetCell:
    @pytest.mark.parametrize(
        "value",
        ["=1+1", "+CMD", "-2+3", "@SUM(A1)", "\t=1", "\r=1", "\n=1"],
    )
    def test_prefixes_dangerous_values_with_apostrophe(self, value):
        assert sanitize_spreadsheet_cell(value) == "'" + value

    @pytest.mark.parametrize(
        "value",
        ["texto normal", "Positivo", "Comentario con 2+2", "Envío con eñe"],
    )
    def test_keeps_safe_values_unchanged(self, value):
        assert sanitize_spreadsheet_cell(value) == value


class TestExportFilters:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("todos", "todos"),
            ("Pendientes", "pendientes"),
            (" revisados ", "revisados"),
            ("urgentes", "urgentes"),
            ("negativos", "negativos"),
        ],
    )
    def test_resolves_known_filters(self, value, expected):
        assert resolve_export_filter(value).key == expected

    @pytest.mark.parametrize("value", [None, "", "otro", "=peligroso"])
    def test_unknown_filter_falls_back_to_all(self, value):
        assert resolve_export_filter(value).key == "todos"

    def test_filter_semantics_match_queue(self):
        filters = {
            key: (item.urgent, item.reviewed, item.sentiment)
            for key, item in EXPORT_FILTERS.items()
        }

        assert filters["todos"] == (None, None, None)
        assert filters["pendientes"] == (None, False, None)
        assert filters["revisados"] == (None, True, None)
        assert filters["urgentes"] == (True, None, None)
        assert filters["negativos"] == (None, None, "NEG")


class TestDefaultExportFilename:
    def test_uses_filter_and_iso_date(self):
        assert (
            default_export_filename("urgentes", today=date(2026, 12, 10))
            == "emoscope_urgentes_2026-12-10.csv"
        )

    def test_unknown_filter_uses_todos(self):
        assert (
            default_export_filename("desconocido", today=date(2026, 12, 10))
            == "emoscope_todos_2026-12-10.csv"
        )


class TestSanitizeFilename:
    @pytest.mark.parametrize("name", [None, "", "   ", "<>", "."])
    def test_uses_fallback_when_nothing_valid_remains(self, name):
        assert sanitize_filename(name, "emoscope_todos_2026-12-10.csv") == (
            "emoscope_todos_2026-12-10.csv"
        )

    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("../../etc/passwd", "passwd.csv"),
            (r"C:\Users\ana\informe.csv", "informe.csv"),
            ('mi "informe".csv', "mi informe.csv"),
            ("linea\nrota.csv", "linearota.csv"),
            ("reporte<final>?.csv", "reportefinal.csv"),
            ("informe", "informe.csv"),
            ("INFORME.CSV", "INFORME.csv"),
        ],
    )
    def test_removes_paths_quotes_newlines_and_invalid_chars(self, name, expected):
        assert sanitize_filename(name, "fallback.csv") == expected

    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("CON.csv", "_CON.csv"),
            ("aux", "_aux.csv"),
            ("LPT9.txt", "_LPT9.txt.csv"),
        ],
    )
    def test_prefixes_windows_reserved_names(self, name, expected):
        assert sanitize_filename(name, "fallback.csv") == expected

    def test_limits_length_and_keeps_csv_extension(self):
        result = sanitize_filename("a" * 200, "fallback.csv")

        assert result == "a" * 80 + ".csv"


class TestContentDisposition:
    def test_includes_ascii_fallback_and_utf8_variant(self):
        header = content_disposition("informe_año.csv")

        assert header.startswith('attachment; filename="informe_ano.csv"; ')
        assert "filename*=UTF-8''informe_a%C3%B1o.csv" in header

    def test_never_contains_control_characters(self):
        header = content_disposition("informe.csv")

        assert "\r" not in header
        assert "\n" not in header
