from __future__ import annotations

import pytest

from emoscope.csv_ingest import CsvRow
from emoscope.domain import Emotion, Sentiment
from emoscope.service import EmoScopeService


class TestAnalyzeText:
    def test_analyzes_and_saves(self, service, repository):
        result = service.analyze_text("Excelente atención, gracias")
        assert result.sentiment is Sentiment.POS
        assert result.emotion is Emotion.JOY
        assert result.urgent is False
        assert repository.get(result.id) == result

    def test_urgent_negative(self, service):
        result = service.analyze_text("Pésimo servicio, estoy enojado")
        assert result.urgent is True
        assert "Enojo" in result.urgency_reason

    def test_custom_id(self, service):
        result = service.analyze_text("Hola", analysis_id="custom-1")
        assert result.id == "custom-1"

    def test_generated_id_is_uuid(self, service):
        result = service.analyze_text("Hola")
        assert len(result.id) == 32
        assert result.id != "Hola"

    def test_redacts_email(self, service):
        result = service.analyze_text("Escribe a ana@example.com")
        assert "[EMAIL]" in result.text
        assert "ana@example.com" not in result.text

    def test_redacts_phone(self, service):
        result = service.analyze_text("Llama al 3001234567")
        assert "[TELÉFONO]" in result.text

    def test_redacts_id(self, service):
        result = service.analyze_text("Cédula 10000001")
        assert "[ID]" in result.text

    def test_can_disable_redaction(self, settings, analyzer, repository):
        custom = settings.model_copy(update={"redact_pii": False})
        service = EmoScopeService(analyzer=analyzer, repository=repository, settings=custom)
        result = service.analyze_text("Escribe a ana@example.com")
        assert "ana@example.com" in result.text

    @pytest.mark.parametrize("text", ["", "   ", None, 123])
    def test_rejects_invalid_text(self, service, text):
        with pytest.raises(ValueError):
            service.analyze_text(text)

    def test_rejects_too_long_text(self, service):
        with pytest.raises(ValueError, match="máximo"):
            service.analyze_text("x" * 201)

    def test_rejects_empty_id(self, service):
        with pytest.raises(ValueError, match="id"):
            service.analyze_text("Hola", analysis_id=" ")

    def test_rejects_long_id(self, service):
        with pytest.raises(ValueError, match="64"):
            service.analyze_text("Hola", analysis_id="x" * 65)

    def test_model_version_is_kept(self, service):
        result = service.analyze_text("Hola")
        assert result.model_version == "demo-lexicon-0.1"

    def test_duplicate_id_updates_record(self, service):
        first = service.analyze_text("Excelente", analysis_id="same")
        second = service.analyze_text("Pésimo", analysis_id="same")
        assert first.id == second.id
        assert service.repository.get("same") == second


class TestBatch:
    def test_analyze_rows(self, service):
        rows = [CsvRow("1", "Excelente"), CsvRow("2", "Pésimo")]
        results = service.analyze_rows(rows)
        assert [result.id for result in results] == ["1", "2"]
        assert results[0].sentiment is Sentiment.POS
        assert results[1].sentiment is Sentiment.NEG

    def test_empty_batch(self, service):
        with pytest.raises(ValueError, match="filas"):
            service.analyze_rows([])

    def test_batch_limit(self, service):
        rows = [CsvRow(str(index), "Hola") for index in range(6)]
        with pytest.raises(ValueError, match="máximo"):
            service.analyze_rows(rows)

    def test_recent(self, service):
        service.analyze_text("Uno")
        service.analyze_text("Dos")
        assert len(service.recent()) == 2

    def test_recent_urgent_filter(self, service):
        service.analyze_text("Pésimo servicio, estoy enojado")
        service.analyze_text("Excelente servicio")
        assert len(service.recent(urgent=True)) == 1

    def test_stats(self, service):
        service.analyze_text("Excelente")
        service.analyze_text("Pésimo")
        stats = service.stats()
        assert stats.total == 2
        assert stats.by_sentiment.get("POS") == 1
        assert stats.by_sentiment.get("NEG") == 1
