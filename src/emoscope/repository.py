"""Persistencia local de análisis.

SQLite es suficiente para el MVP y para un despliegue de un solo proceso. La
interfaz está aislada para poder cambiar a PostgreSQL en M3 sin tocar la API.
"""

from __future__ import annotations

import math
import sqlite3
from collections.abc import Iterable, Iterator, Mapping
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


@dataclass(frozen=True)
class AnalysisPage:
    """Página de historial con metadatos para la UI."""

    items: list[StoredAnalysis]
    page: int
    page_size: int
    total: int
    pages: int

    @property
    def has_previous(self) -> bool:
        return self.page > 1

    @property
    def has_next(self) -> bool:
        return self.page < self.pages

    @property
    def start(self) -> int:
        return 0 if not self.total else (self.page - 1) * self.page_size + 1

    @property
    def end(self) -> int:
        return min(self.page * self.page_size, self.total)


@dataclass(frozen=True)
class EmailDelivery:
    """Evidencia mínima de un envío; nunca guarda el correo ni el cuerpo."""

    id: str
    analysis_id: str
    kind: str
    recipient_masked: str
    status: str
    provider_id: str | None
    error_code: str | None
    created_at: str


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
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_analyses_created ON analyses(created_at DESC)"
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_analyses_reviewed_urgent "
            "ON analyses(reviewed, urgent, created_at DESC)"
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_analyses_sentiment ON analyses(sentiment)"
        )
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS email_deliveries (
                id TEXT PRIMARY KEY,
                analysis_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                recipient_masked TEXT NOT NULL,
                status TEXT NOT NULL,
                provider_id TEXT,
                error_code TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_email_deliveries_analysis "
            "ON email_deliveries(analysis_id, created_at DESC)"
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_email_deliveries_created "
            "ON email_deliveries(created_at DESC)"
        )
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS nps_scores (
                analysis_id TEXT PRIMARY KEY,
                score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 10),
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

    def get_stored(self, analysis_id: str) -> StoredAnalysis | None:
        """Devuelve el análisis y su fecha para la página de detalle."""
        row = self._connection.execute(
            "SELECT * FROM analyses WHERE id = ?", (analysis_id,)
        ).fetchone()
        if row is None:
            return None
        return StoredAnalysis(
            created_at=row["created_at"],
            analysis=self._row_to_analysis(row),
        )

    def list_recent(
        self,
        *,
        limit: int = 50,
        urgent: bool | None = None,
        reviewed: bool | None = None,
    ) -> list[Analysis]:
        if limit <= 0:
            raise ValueError("limit debe ser positivo")
        where, params = self._where(urgent=urgent, reviewed=reviewed)
        query = "SELECT * FROM analyses" + where
        query += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
        params.append(limit)
        rows = self._connection.execute(query, params).fetchall()
        return [self._row_to_analysis(row) for row in rows]

    @staticmethod
    def _where(
        *,
        urgent: bool | None = None,
        reviewed: bool | None = None,
        sentiment: str | None = None,
    ) -> tuple[str, list[object]]:
        """Construye el WHERE compartido por listas, conteos y exportación."""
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
        where = f" WHERE {' AND '.join(filters)}" if filters else ""
        return where, params

    def _all_query(
        self,
        *,
        urgent: bool | None = None,
        reviewed: bool | None = None,
        sentiment: str | None = None,
        order: str = "recent",
    ) -> tuple[str, list[object]]:
        """Construye la consulta del historial con filtros y orden."""
        where, params = self._where(
            urgent=urgent,
            reviewed=reviewed,
            sentiment=sentiment,
        )
        if order not in {"recent", "priority"}:
            raise ValueError("order debe ser 'recent' o 'priority'")
        if order == "priority":
            ordering = " ORDER BY reviewed ASC, urgent DESC, created_at DESC, rowid DESC"
        else:
            ordering = " ORDER BY created_at DESC, rowid DESC"
        return "SELECT * FROM analyses" + where + ordering, params

    def list_page(
        self,
        *,
        page: int = 1,
        page_size: int = 12,
        urgent: bool | None = None,
        reviewed: bool | None = None,
        sentiment: str | None = None,
        order: str = "recent",
    ) -> AnalysisPage:
        """Devuelve una página estable del historial con su total."""
        if page_size <= 0 or page_size > 50:
            raise ValueError("page_size debe estar entre 1 y 50")
        where, params = self._where(
            urgent=urgent,
            reviewed=reviewed,
            sentiment=sentiment,
        )
        total = int(
            self._connection.execute("SELECT COUNT(*) FROM analyses" + where, params).fetchone()[0]
        )
        pages = max(1, math.ceil(total / page_size))
        current = min(max(1, page), pages)
        query, query_params = self._all_query(
            urgent=urgent,
            reviewed=reviewed,
            sentiment=sentiment,
            order=order,
        )
        query += " LIMIT ? OFFSET ?"
        query_params.extend([page_size, (current - 1) * page_size])
        rows = self._connection.execute(query, query_params).fetchall()
        items = [
            StoredAnalysis(created_at=row["created_at"], analysis=self._row_to_analysis(row))
            for row in rows
        ]
        return AnalysisPage(
            items=items,
            page=current,
            page_size=page_size,
            total=total,
            pages=pages,
        )

    def filter_counts(self) -> dict[str, int]:
        """Cuenta cada filtro visible de la cola."""
        queries = {
            "todos": ("", []),
            "pendientes": (" WHERE reviewed = ?", [0]),
            "revisados": (" WHERE reviewed = ?", [1]),
            "urgentes": (" WHERE urgent = ?", [1]),
            "negativos": (" WHERE sentiment = ?", ["NEG"]),
        }
        result: dict[str, int] = {}
        for key, (where, params) in queries.items():
            result[key] = int(
                self._connection.execute(
                    "SELECT COUNT(*) FROM analyses" + where, params
                ).fetchone()[0]
            )
        return result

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

    def save_email_delivery(
        self,
        *,
        delivery_id: str,
        analysis_id: str,
        kind: str,
        recipient_masked: str,
        status: str,
        provider_id: str | None,
        error_code: str | None,
    ) -> EmailDelivery:
        """Registra un envío sin guardar el destinatario ni el cuerpo."""
        self._connection.execute(
            """
            INSERT OR IGNORE INTO email_deliveries (
                id, analysis_id, kind, recipient_masked, status,
                provider_id, error_code, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                delivery_id,
                analysis_id,
                kind,
                recipient_masked,
                status,
                provider_id,
                error_code,
                datetime.now(UTC).isoformat(),
            ),
        )
        self._connection.commit()
        delivery = self.get_email_delivery(delivery_id)
        if delivery is None:  # pragma: no cover - defensa ante SQLite inesperado
            raise RuntimeError("No se pudo registrar el envío")
        return delivery

    def get_email_delivery(self, delivery_id: str) -> EmailDelivery | None:
        row = self._connection.execute(
            "SELECT * FROM email_deliveries WHERE id = ?", (delivery_id,)
        ).fetchone()
        return self._row_to_email_delivery(row) if row else None

    def list_email_deliveries(self, analysis_id: str) -> list[EmailDelivery]:
        rows = self._connection.execute(
            "SELECT * FROM email_deliveries WHERE analysis_id = ? ORDER BY created_at DESC",
            (analysis_id,),
        ).fetchall()
        return [self._row_to_email_delivery(row) for row in rows]

    def count_email_deliveries_since(self, since_iso: str) -> int:
        return int(
            self._connection.execute(
                "SELECT COUNT(*) FROM email_deliveries WHERE created_at >= ?",
                (since_iso,),
            ).fetchone()[0]
        )

    def email_deliveries_for(self, analysis_ids: Iterable[str]) -> dict[str, list[EmailDelivery]]:
        """Carga las entregas de varios análisis en una sola consulta."""
        ids = list(dict.fromkeys(analysis_ids))
        if not ids:
            return {}
        placeholders = ",".join("?" for _ in ids)
        rows = self._connection.execute(
            "SELECT * FROM email_deliveries "
            f"WHERE analysis_id IN ({placeholders}) ORDER BY created_at DESC",
            ids,
        ).fetchall()
        grouped: dict[str, list[EmailDelivery]] = {analysis_id: [] for analysis_id in ids}
        for row in rows:
            delivery = self._row_to_email_delivery(row)
            grouped[delivery.analysis_id].append(delivery)
        return grouped

    def save_nps_scores(self, scores: Mapping[str, int]) -> None:
        """Guarda notas NPS en la tabla lateral, usando la conexión principal."""
        for score in scores.values():
            if isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= 10:
                raise ValueError("La nota NPS debe ser un entero entre 0 y 10")
        now = datetime.now(UTC).isoformat()
        self._connection.executemany(
            """
            INSERT INTO nps_scores (analysis_id, score, created_at) VALUES (?, ?, ?)
            ON CONFLICT(analysis_id) DO UPDATE SET
                score=excluded.score, created_at=excluded.created_at
            """,
            [(analysis_id, score, now) for analysis_id, score in scores.items()],
        )
        self._connection.commit()

    def all_nps_scores(self) -> dict[str, int]:
        rows = self._connection.execute("SELECT analysis_id, score FROM nps_scores").fetchall()
        return {analysis_id: int(score) for analysis_id, score in rows}

    def prune_nps_scores(self, keep_ids: Iterable[str]) -> int:
        """Elimina notas huérfanas; se usa en mantenimiento, no en un GET."""
        keep = set(keep_ids)
        orphans = [analysis_id for analysis_id in self.all_nps_scores() if analysis_id not in keep]
        if orphans:
            self._connection.executemany(
                "DELETE FROM nps_scores WHERE analysis_id = ?",
                [(analysis_id,) for analysis_id in orphans],
            )
            self._connection.commit()
        return len(orphans)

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
        cutoff = f"-{days} days"
        self._connection.execute(
            "DELETE FROM nps_scores WHERE analysis_id IN "
            "(SELECT id FROM analyses WHERE created_at < datetime('now', ?))",
            (cutoff,),
        )
        self._connection.execute(
            "DELETE FROM email_deliveries WHERE analysis_id IN "
            "(SELECT id FROM analyses WHERE created_at < datetime('now', ?))",
            (cutoff,),
        )
        cursor = self._connection.execute(
            "DELETE FROM analyses WHERE created_at < datetime('now', ?)",
            (cutoff,),
        )
        self._connection.commit()
        return int(cursor.rowcount)

    def delete_reviewed(self) -> int:
        """Borra solo los análisis marcados como revisados y devuelve el total."""
        self._connection.execute(
            "DELETE FROM nps_scores WHERE analysis_id IN "
            "(SELECT id FROM analyses WHERE reviewed = 1)"
        )
        self._connection.execute(
            "DELETE FROM email_deliveries WHERE analysis_id IN "
            "(SELECT id FROM analyses WHERE reviewed = 1)"
        )
        cursor = self._connection.execute("DELETE FROM analyses WHERE reviewed = 1")
        self._connection.commit()
        return int(cursor.rowcount)

    def clear(self) -> None:
        self._connection.execute("DELETE FROM nps_scores")
        self._connection.execute("DELETE FROM email_deliveries")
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

    @staticmethod
    def _row_to_email_delivery(row: sqlite3.Row) -> EmailDelivery:
        return EmailDelivery(
            id=row["id"],
            analysis_id=row["analysis_id"],
            kind=row["kind"],
            recipient_masked=row["recipient_masked"],
            status=row["status"],
            provider_id=row["provider_id"],
            error_code=row["error_code"],
            created_at=row["created_at"],
        )
