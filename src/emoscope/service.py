"""Caso de uso: analizar texto, aplicar privacidad y persistir."""

from __future__ import annotations

import uuid

from emoscope.config import Settings
from emoscope.csv_ingest import CsvRow
from emoscope.domain import Analysis
from emoscope.inference import TextAnalyzer
from emoscope.privacy import redact_pii
from emoscope.repository import AnalysisRepository, RepositoryStats
from emoscope.urgent import decide_urgency


class EmoScopeService:
    """Orquesta inferencia, regla de urgencia, privacidad e historial."""

    def __init__(
        self,
        *,
        analyzer: TextAnalyzer,
        repository: AnalysisRepository,
        settings: Settings,
    ):
        self.analyzer = analyzer
        self.repository = repository
        self.settings = settings

    def analyze_text(self, text: str, *, analysis_id: str | None = None) -> Analysis:
        if not isinstance(text, str):
            raise ValueError("El texto debe ser texto")
        clean = text.strip()
        if not clean:
            raise ValueError("El texto no puede estar vacío")
        if len(clean) > self.settings.max_text_length:
            raise ValueError(
                f"El texto supera el máximo de {self.settings.max_text_length} caracteres"
            )
        if analysis_id is not None:
            if not isinstance(analysis_id, str) or not analysis_id.strip():
                raise ValueError("El id no puede estar vacío")
            if len(analysis_id.strip()) > 64:
                raise ValueError("El id supera 64 caracteres")
            analysis_id = analysis_id.strip()
        else:
            analysis_id = uuid.uuid4().hex

        prediction = self.analyzer.predict(clean)
        decision = decide_urgency(
            emotion=prediction.emotion,
            emotion_score=prediction.emotion_score,
            sentiment=prediction.sentiment,
            sentiment_score=prediction.sentiment_score,
            settings=self.settings,
        )
        stored_text = redact_pii(clean) if self.settings.redact_pii else clean
        analysis = Analysis(
            id=analysis_id,
            text=stored_text,
            sentiment=prediction.sentiment,
            sentiment_score=prediction.sentiment_score,
            emotion=prediction.emotion,
            emotion_score=prediction.emotion_score,
            urgent=decision.urgent,
            urgency_reason=decision.reason,
            model_version=prediction.model_version,
        )
        return self.repository.save(analysis)

    def analyze_rows(self, rows: list[CsvRow]) -> list[Analysis]:
        if not rows:
            raise ValueError("No hay filas para analizar")
        if len(rows) > self.settings.max_batch_rows:
            raise ValueError(f"El lote supera el máximo de {self.settings.max_batch_rows} filas")
        return [self.analyze_text(row.text, analysis_id=row.id) for row in rows]

    def recent(self, *, limit: int = 20, urgent: bool | None = None) -> list[Analysis]:
        return self.repository.list_recent(limit=limit, urgent=urgent)

    def stats(self) -> RepositoryStats:
        return self.repository.stats()
