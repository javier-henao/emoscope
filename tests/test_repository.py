from __future__ import annotations

import dataclasses
import sqlite3

import pytest

from emoscope.domain import Emotion, Sentiment
from emoscope.repository import AnalysisRepository


class TestRepository:
    def test_save_and_get(self, repository, analysis):
        saved = repository.save(analysis)
        assert saved == analysis
        assert repository.get(analysis.id) == analysis

    def test_get_missing(self, repository):
        assert repository.get("no-existe") is None

    def test_upsert(self, repository, analysis):
        repository.save(analysis)
        updated = dataclasses.replace(analysis, urgent=False, urgency_reason="Actualizado")
        repository.save(updated)
        assert repository.get(analysis.id) == updated
        assert repository.stats().total == 1

    def test_list_empty(self, repository):
        assert repository.list_recent() == []

    def test_list_returns_newest_first(self, repository, analysis):
        first = dataclasses.replace(analysis, id="a-1")
        second = dataclasses.replace(analysis, id="a-2")
        repository.save(first)
        repository.save(second)
        assert [item.id for item in repository.list_recent()] == ["a-2", "a-1"]

    def test_list_limit(self, repository, analysis):
        repository.save(dataclasses.replace(analysis, id="a-1"))
        repository.save(dataclasses.replace(analysis, id="a-2"))
        assert len(repository.list_recent(limit=1)) == 1

    def test_list_limit_invalid(self, repository):
        with pytest.raises(ValueError):
            repository.list_recent(limit=0)

    def test_list_urgent_filter(self, repository, analysis):
        repository.save(dataclasses.replace(analysis, id="urgent", urgent=True))
        repository.save(dataclasses.replace(analysis, id="normal", urgent=False))
        assert [item.id for item in repository.list_recent(urgent=True)] == ["urgent"]
        assert [item.id for item in repository.list_recent(urgent=False)] == ["normal"]

    def test_stats_empty(self, repository):
        stats = repository.stats()
        assert stats.total == 0
        assert stats.urgent == 0
        assert stats.by_emotion == {}
        assert stats.by_sentiment == {}

    def test_stats_counts(self, repository, analysis):
        repository.save(dataclasses.replace(analysis, id="a-1", urgent=True))
        repository.save(dataclasses.replace(analysis, id="a-2", urgent=False))
        stats = repository.stats()
        assert stats.total == 2
        assert stats.urgent == 1
        assert stats.by_emotion.get(Emotion.ANGER.value) == 2
        assert stats.by_sentiment.get(Sentiment.NEG.value) == 2

    def test_stats_to_dict(self, repository):
        data = repository.stats().to_dict()
        assert set(data) == {"total", "urgent", "by_emotion", "by_sentiment"}

    def test_clear(self, repository, analysis):
        repository.save(analysis)
        repository.clear()
        assert repository.stats().total == 0

    def test_delete_reviewed_only_removes_reviewed(self, repository, analysis):
        repository.save(dataclasses.replace(analysis, id="pending"))
        repository.save(dataclasses.replace(analysis, id="reviewed"))
        repository.set_reviewed("reviewed", True)

        deleted = repository.delete_reviewed()

        assert deleted == 1
        assert [item.id for item in repository.list_recent()] == ["pending"]

    def test_delete_older_than(self, repository, analysis):
        repository.save(analysis)
        repository._connection.execute(
            "UPDATE analyses SET created_at = '2000-01-01T00:00:00+00:00'"
        )
        repository._connection.commit()
        assert repository.delete_older_than(1) == 1
        assert repository.get(analysis.id) is None

    def test_delete_older_than_invalid(self, repository):
        with pytest.raises(ValueError):
            repository.delete_older_than(0)

    def test_close_and_context(self, tmp_path, analysis):
        path = tmp_path / "context.sqlite3"
        with AnalysisRepository(path) as repo:
            repo.save(analysis)
        reopened = AnalysisRepository(path)
        assert reopened.get(analysis.id) == analysis
        reopened.close()

    def test_created_at_is_stored(self, repository, analysis):
        repository.save(analysis)
        row = repository._connection.execute(
            "SELECT created_at FROM analyses WHERE id = ?", (analysis.id,)
        ).fetchone()
        assert row["created_at"]

    def test_set_reviewed_and_undo(self, repository, analysis):
        repository.save(analysis)

        assert repository.set_reviewed(analysis.id, True) is True
        assert repository.get(analysis.id).reviewed is True
        assert repository.set_reviewed(analysis.id, False) is True
        assert repository.get(analysis.id).reviewed is False
        assert repository.set_reviewed("no-existe", True) is False

    def test_list_reviewed_filter(self, repository, analysis):
        repository.save(dataclasses.replace(analysis, id="pendiente"))
        repository.save(dataclasses.replace(analysis, id="revisado"))
        repository.set_reviewed("revisado", True)

        assert [item.id for item in repository.list_recent(reviewed=False)] == ["pendiente"]
        assert [item.id for item in repository.list_recent(reviewed=True)] == ["revisado"]

    def test_stats_can_count_only_pending(self, repository, analysis):
        repository.save(dataclasses.replace(analysis, id="p-urgente", urgent=True))
        repository.save(dataclasses.replace(analysis, id="p-normal", urgent=False))
        repository.save(dataclasses.replace(analysis, id="r-urgente", urgent=True))
        repository.set_reviewed("r-urgente", True)

        total_stats = repository.stats()
        pending = repository.stats(reviewed=False)
        reviewed = repository.stats(reviewed=True)

        assert total_stats.total == 3
        assert total_stats.urgent == 2
        assert pending.total == 2
        assert pending.urgent == 1
        assert reviewed.total == 1
        assert reviewed.urgent == 1

    def test_upsert_preserves_reviewed_state(self, repository, analysis):
        repository.save(analysis)
        repository.set_reviewed(analysis.id, True)

        updated = dataclasses.replace(analysis, urgent=False, urgency_reason="Actualizado")
        repository.save(updated)

        assert repository.get(analysis.id).reviewed is True

    def test_list_all_returns_every_row_newest_first(self, repository, analysis):
        for index in range(55):
            repository.save(dataclasses.replace(analysis, id=f"a-{index}"))

        records = repository.list_all()

        assert len(records) == 55
        assert records[0].analysis.id == "a-54"
        assert records[-1].analysis.id == "a-0"
        assert all(record.created_at for record in records)

    def test_list_all_empty(self, repository):
        assert repository.list_all() == []

    def test_list_all_applies_urgent_reviewed_and_sentiment_filters(self, repository, analysis):
        repository.save(
            dataclasses.replace(analysis, id="neg-urgent", urgent=True, sentiment=Sentiment.NEG)
        )
        repository.save(
            dataclasses.replace(analysis, id="pos", urgent=False, sentiment=Sentiment.POS)
        )
        repository.save(
            dataclasses.replace(analysis, id="neu", urgent=False, sentiment=Sentiment.NEU)
        )
        repository.set_reviewed("pos", True)

        assert {item.analysis.id for item in repository.list_all(urgent=True)} == {"neg-urgent"}
        assert {item.analysis.id for item in repository.list_all(reviewed=True)} == {"pos"}
        assert {item.analysis.id for item in repository.list_all(reviewed=False)} == {
            "neg-urgent",
            "neu",
        }
        assert {item.analysis.id for item in repository.list_all(sentiment="NEG")} == {"neg-urgent"}
        assert {
            item.analysis.id
            for item in repository.list_all(urgent=False, reviewed=False, sentiment="NEU")
        } == {"neu"}


class TestReviewMigration:
    def test_old_database_gets_reviewed_column_with_pending_rows(self, tmp_path):
        path = tmp_path / "legacy.sqlite3"
        connection = sqlite3.connect(path)
        connection.execute(
            """
            CREATE TABLE analyses (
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
        connection.execute(
            "INSERT INTO analyses VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "legacy-1",
                "Texto heredado",
                "NEG",
                0.9,
                "anger",
                0.8,
                1,
                "motivo",
                "demo",
                "2026-12-10T00:00:00+00:00",
            ),
        )
        connection.commit()
        connection.close()

        repo = AnalysisRepository(path)
        try:
            saved = repo.get("legacy-1")
            assert saved is not None
            assert saved.reviewed is False
            assert repo.stats(reviewed=False).total == 1
            columns = {row[1] for row in repo._connection.execute("PRAGMA table_info(analyses)")}
            assert "reviewed" in columns
        finally:
            repo.close()

        reopened = AnalysisRepository(path)
        try:
            assert reopened.set_reviewed("legacy-1", True) is True
            migrated = reopened.get("legacy-1")
            assert migrated is not None
            assert migrated.reviewed is True
        finally:
            reopened.close()
