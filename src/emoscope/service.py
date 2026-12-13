"""Caso de uso: analizar texto, aplicar privacidad y persistir."""

from __future__ import annotations

import uuid
from collections.abc import Iterator, Mapping

from emoscope.config import Settings
from emoscope.csv_ingest import CsvRow
from emoscope.domain import Analysis
from emoscope.inference import TextAnalyzer
from emoscope.language import SPANISH_ERROR, ensure_spanish, is_spanish
from emoscope.privacy import redact_pii
from emoscope.repository import (
    AnalysisPage,
    AnalysisRepository,
    EmailDelivery,
    RepositoryStats,
    StoredAnalysis,
)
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
        ensure_spanish(clean)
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
        rejected = [row.id for row in rows if not is_spanish(row.text)]
        if rejected:
            raise ValueError(f"{SPANISH_ERROR} Filas rechazadas: {', '.join(rejected)}.")
        return [self.analyze_text(row.text, analysis_id=row.id) for row in rows]

    def recent(
        self,
        *,
        limit: int = 20,
        urgent: bool | None = None,
        reviewed: bool | None = None,
    ) -> list[Analysis]:
        return self.repository.list_recent(limit=limit, urgent=urgent, reviewed=reviewed)

    def recent_page(
        self,
        *,
        page: int = 1,
        page_size: int = 12,
        urgent: bool | None = None,
        reviewed: bool | None = None,
        sentiment: str | None = None,
        order: str = "recent",
    ) -> AnalysisPage:
        """Devuelve una página del historial para la UI."""
        return self.repository.list_page(
            page=page,
            page_size=page_size,
            urgent=urgent,
            reviewed=reviewed,
            sentiment=sentiment,
            order=order,
        )

    def filter_counts(self) -> dict[str, int]:
        return self.repository.filter_counts()

    def get_stored(self, analysis_id: str) -> StoredAnalysis | None:
        return self.repository.get_stored(analysis_id)

    def email_deliveries(self, analysis_id: str) -> list[EmailDelivery]:
        return self.repository.list_email_deliveries(analysis_id)

    def email_deliveries_for(self, analysis_ids: list[str]) -> dict[str, list[EmailDelivery]]:
        return self.repository.email_deliveries_for(analysis_ids)

    def save_nps_scores(self, scores: Mapping[str, int]) -> None:
        self.repository.save_nps_scores(scores)

    def nps_scores(self) -> dict[str, int]:
        return self.repository.all_nps_scores()

    def stats(self, *, reviewed: bool | None = None) -> RepositoryStats:
        return self.repository.stats(reviewed=reviewed)

    def set_reviewed(self, analysis_id: str, reviewed: bool) -> bool:
        """Marca o desmarca un análisis; devuelve si existía."""
        return self.repository.set_reviewed(analysis_id, reviewed)

    def export_history(
        self,
        *,
        urgent: bool | None = None,
        reviewed: bool | None = None,
        sentiment: str | None = None,
    ) -> list[StoredAnalysis]:
        """Devuelve el historial persistido, opcionalmente filtrado, para exportarlo."""
        return self.repository.list_all(urgent=urgent, reviewed=reviewed, sentiment=sentiment)

    def iter_export_history(
        self,
        *,
        urgent: bool | None = None,
        reviewed: bool | None = None,
        sentiment: str | None = None,
    ) -> Iterator[StoredAnalysis]:
        """Itera el historial para exportarlo sin cargarlo completo en memoria."""
        return self.repository.iter_all(
            urgent=urgent,
            reviewed=reviewed,
            sentiment=sentiment,
        )

    def clear_reviewed(self) -> int:
        """Borra solo los análisis revisados y conserva los pendientes."""
        return self.repository.delete_reviewed()

    def clear_history(self) -> None:
        """Borra todos los análisis guardados y deja las estadísticas en cero."""
        self.repository.clear()
