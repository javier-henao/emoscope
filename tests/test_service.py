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

    def test_redacts_name_address_and_dotted_id_before_saving(self, service):
        text = (
            "Soy Carlos Pérez, vivo en la Calle 10 # 5-20, mi cédula es "
            "1.234.567.890 y mi celular 300 123 4567. Pésimo servicio."
        )

        result = service.analyze_text(text)

        assert result.text == (
            "Soy [NOMBRE], vivo en la [DIRECCIÓN], mi cédula es [ID] "
            "y mi celular [TELÉFONO]. Pésimo servicio."
        )
        assert service.repository.get(result.id).text == result.text
        assert "Carlos Pérez" not in result.text
        assert "1.234.567.890" not in result.text
        assert "Calle 10 # 5-20" not in result.text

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

    def test_batch_redacts_pii_before_saving(self, service):
        rows = [
            CsvRow(
                "1",
                "Soy Ana, vivo en Carrera 45 No. 12-34, cédula 1.234.567.890.",
            )
        ]

        results = service.analyze_rows(rows)

        assert results[0].text == ("Soy [NOMBRE], vivo en [DIRECCIÓN], cédula [ID].")
        assert service.repository.get("1").text == results[0].text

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

    def test_set_reviewed_filters_and_pending_stats(self, service):
        result = service.analyze_text("Pésimo servicio, estoy enojado")
        assert service.stats(reviewed=False).urgent == 1

        assert service.set_reviewed(result.id, True) is True

        assert service.stats(reviewed=False).urgent == 0
        assert service.stats(reviewed=True).total == 1
        assert service.recent(reviewed=True)[0].id == result.id
        assert service.recent(reviewed=False) == []
        assert service.set_reviewed("no-existe", True) is False

    def test_export_history_returns_stored_rows(self, service):
        result = service.analyze_text("Excelente atención, gracias")

        stored = service.export_history()

        assert len(stored) == 1
        assert stored[0].analysis.id == result.id
        assert stored[0].analysis.text == result.text
        assert stored[0].created_at

    def test_export_history_applies_filters(self, service):
        negative = service.analyze_text("Pésimo servicio, estoy enojado")
        positive = service.analyze_text("Excelente atención, gracias")
        service.set_reviewed(positive.id, True)

        assert {item.analysis.id for item in service.export_history(urgent=True)} == {negative.id}
        assert {item.analysis.id for item in service.export_history(reviewed=True)} == {positive.id}
        assert {item.analysis.id for item in service.export_history(reviewed=False)} == {
            negative.id
        }
        assert {item.analysis.id for item in service.export_history(sentiment="NEG")} == {
            negative.id
        }


class TestClearHistory:
    def test_clear_reviewed_keeps_pending(self, service):
        pending = service.analyze_text("Excelente atención, gracias")
        reviewed = service.analyze_text("Pésimo servicio, estoy enojado")
        service.set_reviewed(reviewed.id, True)

        deleted = service.clear_reviewed()

        assert deleted == 1
        assert [item.id for item in service.recent()] == [pending.id]
        assert service.stats().total == 1
        assert service.stats(reviewed=False).total == 1
        assert service.stats(reviewed=True).total == 0

    def test_clear_history_resets_stats_and_recent(self, service):
        service.analyze_text("Excelente")
        service.analyze_text("Pésimo servicio, estoy enojado")
        assert service.stats().total == 2

        service.clear_history()

        stats = service.stats()
        assert stats.total == 0
        assert stats.urgent == 0
        assert stats.by_emotion == {}
        assert stats.by_sentiment == {}
        assert service.recent() == []


class _SpyAnalyzer:
    model_version = "spy-0.1"

    def __init__(self) -> None:
        self.predictions = 0

    def load(self) -> None:
        pass

    def predict(self, text):
        self.predictions += 1
        raise AssertionError("La inferencia no debe ejecutarse para un texto rechazado")


class TestLanguageValidation:
    def test_rejects_before_inference(self, settings, repository):
        analyzer = _SpyAnalyzer()
        service = EmoScopeService(analyzer=analyzer, repository=repository, settings=settings)

        with pytest.raises(ValueError):
            service.analyze_text("Good morning, I would like a refund please.")

        assert analyzer.predictions == 0

    def test_rejects_clear_foreign_text(self, service):
        with pytest.raises(ValueError, match="Solo se aceptan comentarios en español"):
            service.analyze_text("Good morning, I would like a refund please.")

    def test_rejected_text_is_not_saved(self, service):
        with pytest.raises(ValueError):
            service.analyze_text("Bonjour, je voudrais un remboursement.")

        assert service.stats().total == 0
        assert service.recent() == []

    def test_accepts_spanish_with_english_words(self, service):
        result = service.analyze_text("el delivery llegó tarde")
        assert result.text == "el delivery llegó tarde"
        assert service.stats().total == 1

    def test_accepts_informal_spanish(self, service):
        result = service.analyze_text("pésimo el wifi")
        assert result.text == "pésimo el wifi"

    def test_batch_reports_rejected_rows_and_saves_nothing(self, service):
        rows = [CsvRow("1", "Excelente atención"), CsvRow("2", "Good morning, refund please.")]

        with pytest.raises(ValueError) as error:
            service.analyze_rows(rows)

        message = str(error.value)
        assert message.startswith("Solo se aceptan comentarios en español.")
        assert "2" in message
        assert service.repository.get("1") is None
        assert service.repository.get("2") is None
        assert service.stats().total == 0
