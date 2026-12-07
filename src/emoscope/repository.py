"""Persistencia local de análisis.

SQLite es suficiente para el MVP y para un despliegue de un solo proceso. La
interfaz está aislada para poder cambiar a PostgreSQL en M3 sin tocar la API.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from emoscope.domain import Analysis, Emotion, Sentiment


@dataclass(frozen=True)
class RepositoryStats:
    total: int
    urgent: int
    by_emotion: dict[str, int]
    by_sentiment: dict[str, int]

    def to_dict(self) -> dict[str, object]:
        return {
            "total": self.total,
            "urgent": self.urgent,
            "by_emotion": dict(self.by_emotion),
            "by_sentiment": dict(self.by_sentiment),
        }


class AnalysisRepository:
    """Repositorio SQLite con operaciones pequeñas y testeables."""

    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._create_schema()

    def _create_schema(self) -> None:
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS analyses (
                id TEXT PRIMARY KEY,
                text TEXT NOT NULL,
                sentiment TEXT NOT NULL,
                sentiment_score REAL NOT NULL,
                emotion TEXT NOT NULL,
                emotion_score REAL NOT NULL,
                urgent INTEGER NOT NULL,
                urgency_reason TEXT NOT NULL,
                model_version TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self._connection.commit()

    def save(self, analysis: Analysis) -> Analysis:
        self._connection.execute(
            """
            INSERT INTO analyses (
                id, text, sentiment, sentiment_score, emotion, emotion_score,
                urgent, urgency_reason, model_version, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                text=excluded.text,
                sentiment=excluded.sentiment,
                sentiment_score=excluded.sentiment_score,
                emotion=excluded.emotion,
                emotion_score=excluded.emotion_score,
                urgent=excluded.urgent,
                urgency_reason=excluded.urgency_reason,
                model_version=excluded.model_version
            """,
            (
                analysis.id,
                analysis.text,
                analysis.sentiment.value,
                analysis.sentiment_score,
                analysis.emotion.value,
                analysis.emotion_score,
                int(analysis.urgent),
                analysis.urgency_reason,
                analysis.model_version,
                datetime.now(UTC).isoformat(),
            ),
        )
        self._connection.commit()
        return analysis

    def get(self, analysis_id: str) -> Analysis | None:
        row = self._connection.execute(
            "SELECT * FROM analyses WHERE id = ?", (analysis_id,)
        ).fetchone()
        return self._row_to_analysis(row) if row else None

    def list_recent(self, *, limit: int = 50, urgent: bool | None = None) -> list[Analysis]:
        if limit <= 0:
            raise ValueError("limit debe ser positivo")
        query = "SELECT * FROM analyses"
        params: list[object] = []
        if urgent is not None:
            query += " WHERE urgent = ?"
            params.append(int(urgent))
        query += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
        params.append(limit)
        rows = self._connection.execute(query, params).fetchall()
        return [self._row_to_analysis(row) for row in rows]

    def stats(self) -> RepositoryStats:
        total = self._connection.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
        urgent = self._connection.execute(
            "SELECT COUNT(*) FROM analyses WHERE urgent = 1"
        ).fetchone()[0]
        by_emotion = {
            row[0]: row[1]
            for row in self._connection.execute(
                "SELECT emotion, COUNT(*) FROM analyses GROUP BY emotion"
            ).fetchall()
        }
        by_sentiment = {
            row[0]: row[1]
            for row in self._connection.execute(
                "SELECT sentiment, COUNT(*) FROM analyses GROUP BY sentiment"
            ).fetchall()
        }
        return RepositoryStats(
            total=int(total),
            urgent=int(urgent),
            by_emotion=by_emotion,
            by_sentiment=by_sentiment,
        )

    def delete_older_than(self, days: int) -> int:
        if days <= 0:
            raise ValueError("days debe ser positivo")
        cursor = self._connection.execute(
            "DELETE FROM analyses WHERE created_at < datetime('now', ?)",
            (f"-{days} days",),
        )
        self._connection.commit()
        return int(cursor.rowcount)

    def clear(self) -> None:
        self._connection.execute("DELETE FROM analyses")
        self._connection.commit()

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> AnalysisRepository:
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    @staticmethod
    def _row_to_analysis(row: sqlite3.Row) -> Analysis:
        return Analysis(
            id=row["id"],
            text=row["text"],
            sentiment=Sentiment(row["sentiment"]),
            sentiment_score=float(row["sentiment_score"]),
            emotion=Emotion(row["emotion"]),
            emotion_score=float(row["emotion_score"]),
            urgent=bool(row["urgent"]),
            urgency_reason=row["urgency_reason"],
            model_version=row["model_version"],
        )
