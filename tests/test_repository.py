from __future__ import annotations

import dataclasses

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
