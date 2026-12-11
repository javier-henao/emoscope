"""Persistencia local de análisis.

SQLite es suficiente para el MVP y para un despliegue de un solo proceso. La
interfaz está aislada para poder cambiar a PostgreSQL en M3 sin tocar la API.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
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


@dataclass(frozen=True)
class StoredAnalysis:
    """Análisis persistido junto con la fecha en que se guardó."""

    created_at: str
    analysis: Analysis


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
                created_at TEXT NOT NULL,
                reviewed INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        columns = {
            row[1] for row in self._connection.execute("PRAGMA table_info(analyses)").fetchall()
        }
        if "reviewed" not in columns:
            self._connection.execute(
                "ALTER TABLE analyses ADD COLUMN reviewed INTEGER NOT NULL DEFAULT 0"
            )
        self._connection.commit()

    def save(self, analysis: Analysis) -> Analysis:
        self._connection.execute(
            """
            INSERT INTO analyses (
                id, text, sentiment, sentiment_score, emotion, emotion_score,
                urgent, urgency_reason, model_version, created_at, reviewed
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                int(analysis.reviewed),
            ),
        )
        self._connection.commit()
        return analysis

    def get(self, analysis_id: str) -> Analysis | None:
        row = self._connection.execute(
            "SELECT * FROM analyses WHERE id = ?", (analysis_id,)
        ).fetchone()
        return self._row_to_analysis(row) if row else None

    def list_recent(
        self,
        *,
        limit: int = 50,
        urgent: bool | None = None,
        reviewed: bool | None = None,
    ) -> list[Analysis]:
        if limit <= 0:
            raise ValueError("limit debe ser positivo")
        filters: list[str] = []
        params: list[object] = []
        if urgent is not None:
            filters.append("urgent = ?")
            params.append(int(urgent))
        if reviewed is not None:
            filters.append("reviewed = ?")
            params.append(int(reviewed))
        query = "SELECT * FROM analyses"
        if filters:
            query += " WHERE " + " AND ".join(filters)
        query += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
        params.append(limit)
        rows = self._connection.execute(query, params).fetchall()
        return [self._row_to_analysis(row) for row in rows]

    def _all_query(
        self,
        *,
        urgent: bool | None = None,
        reviewed: bool | None = None,
        sentiment: str | None = None,
    ) -> tuple[str, list[object]]:
        """Construye la consulta del historial con filtros opcionales."""
        filters: list[str] = []
        params: list[object] = []
        if urgent is not None:
            filters.append("urgent = ?")
            params.append(int(urgent))
        if reviewed is not None:
            filters.append("reviewed = ?")
            params.append(int(reviewed))
        if sentiment is not None:
            filters.append("sentiment = ?")
            params.append(sentiment)
        query = "SELECT * FROM analyses"
        if filters:
            query += " WHERE " + " AND ".join(filters)
        query += " ORDER BY created_at DESC, rowid DESC"
        return query, params

    def list_all(
        self,
        *,
        urgent: bool | None = None,
        reviewed: bool | None = None,
        sentiment: str | None = None,
    ) -> list[StoredAnalysis]:
        """Devuelve el historial filtrado, del más reciente al más antiguo."""
        query, params = self._all_query(
            urgent=urgent,
            reviewed=reviewed,
            sentiment=sentiment,
        )
        rows = self._connection.execute(query, params).fetchall()
        return [
            StoredAnalysis(created_at=row["created_at"], analysis=self._row_to_analysis(row))
            for row in rows
        ]

    def iter_all(
        self,
        *,
        urgent: bool | None = None,
        reviewed: bool | None = None,
        sentiment: str | None = None,
    ) -> Iterator[StoredAnalysis]:
        """Itera el historial sin materializar todas las filas en memoria."""
        query, params = self._all_query(
            urgent=urgent,
            reviewed=reviewed,
            sentiment=sentiment,
        )
        cursor = self._connection.execute(query, params)
        for row in cursor:
            yield StoredAnalysis(
                created_at=row["created_at"],
                analysis=self._row_to_analysis(row),
            )

    def stats(self, *, reviewed: bool | None = None) -> RepositoryStats:
        filters: list[str] = []
        params: list[object] = []
        if reviewed is not None:
            filters.append("reviewed = ?")
            params.append(int(reviewed))
        where = f" WHERE {' AND '.join(filters)}" if filters else ""
        urgent_where = f" WHERE {' AND '.join([*filters, 'urgent = 1'])}"
        total = self._connection.execute(
            "SELECT COUNT(*) FROM analyses" + where, params
        ).fetchone()[0]
        urgent = self._connection.execute(
            "SELECT COUNT(*) FROM analyses" + urgent_where, params
        ).fetchone()[0]
        by_emotion = {
            row[0]: row[1]
            for row in self._connection.execute(
                "SELECT emotion, COUNT(*) FROM analyses" + where + " GROUP BY emotion",
                params,
            ).fetchall()
        }
        by_sentiment = {
            row[0]: row[1]
            for row in self._connection.execute(
                "SELECT sentiment, COUNT(*) FROM analyses" + where + " GROUP BY sentiment",
                params,
            ).fetchall()
        }
        return RepositoryStats(
            total=int(total),
            urgent=int(urgent),
            by_emotion=by_emotion,
            by_sentiment=by_sentiment,
        )

    def set_reviewed(self, analysis_id: str, reviewed: bool) -> bool:
        """Marca o desmarca un análisis; devuelve si el id existía."""
        cursor = self._connection.execute(
            "UPDATE analyses SET reviewed = ? WHERE id = ?",
            (int(reviewed), analysis_id),
        )
        self._connection.commit()
        return cursor.rowcount > 0

    def delete_older_than(self, days: int) -> int:
        if days <= 0:
            raise ValueError("days debe ser positivo")
        cursor = self._connection.execute(
            "DELETE FROM analyses WHERE created_at < datetime('now', ?)",
            (f"-{days} days",),
        )
        self._connection.commit()
        return int(cursor.rowcount)

    def delete_reviewed(self) -> int:
        """Borra solo los análisis marcados como revisados y devuelve el total."""
        cursor = self._connection.execute("DELETE FROM analyses WHERE reviewed = 1")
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
            reviewed=bool(row["reviewed"]),
        )
