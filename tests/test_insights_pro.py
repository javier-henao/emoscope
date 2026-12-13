from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from emoscope.api.ui.relationship import resolve_period, split_period
from emoscope.csv_ingest import CsvValidationError
from emoscope.domain import Analysis, Emotion, Sentiment
from emoscope.insights.alerts import detect_spike
from emoscope.insights.nps_survey import (
    NpsScoreStore,
    classify_score,
    compare_survey,
    parse_survey_csv,
    survey_analysis_id,
)
from emoscope.insights.relationship import NpsClass
from emoscope.repository import AnalysisRepository, StoredAnalysis

ROOT = Path(__file__).resolve().parents[1]
DEMO_CSV = ROOT / "static" / "ejemplos" / "encuesta_nps_demo.csv"


def _stored(
    analysis_id: str,
    *,
    sentiment: Sentiment,
    emotion: Emotion = Emotion.OTHERS,
    created_at: str = "2026-12-10T15:00:00+00:00",
    urgent: bool = False,
    text: str = "Comentario de prueba",
) -> StoredAnalysis:
    return StoredAnalysis(
        created_at=created_at,
        analysis=Analysis(
            id=analysis_id,
            text=text,
            sentiment=sentiment,
            sentiment_score=0.9,
            emotion=emotion,
            emotion_score=0.9,
            urgent=urgent,
            model_version="test",
        ),
    )


# --------------------------------------------------------------------------- NPS real


class TestClassifyScore:
    @pytest.mark.parametrize(
        ("score", "expected"),
        [
            (10, NpsClass.PROMOTER),
            (9, NpsClass.PROMOTER),
            (8, NpsClass.PASSIVE),
            (7, NpsClass.PASSIVE),
            (6, NpsClass.DETRACTOR),
            (0, NpsClass.DETRACTOR),
        ],
    )
    def test_standard_scale(self, score, expected):
        assert classify_score(score) is expected

    @pytest.mark.parametrize("score", [-1, 11, 7.5, True, "9"])
    def test_rejects_invalid(self, score):
        with pytest.raises(ValueError):
            classify_score(score)


class TestParseSurveyCsv:
    def test_valid(self):
        rows = parse_survey_csv(
            "id,text,nps\n1,Excelente servicio,9\n2,Muy mal todo,2\n",
            max_rows=10,
            max_text_length=200,
        )
        assert [(r.row.id, r.score) for r in rows] == [("1", 9), ("2", 2)]

    def test_accepts_bom_uppercase_and_decimal_integer(self):
        data = "﻿ID,TEXT,NPS\n1,Excelente servicio,9.0\n".encode()
        assert parse_survey_csv(data, max_rows=10, max_text_length=200)[0].score == 9

    @pytest.mark.parametrize(
        ("csv_text", "message"),
        [
            ("id,text\n1,Hola\n", "id, text y nps"),
            ("id,text,nps\n1,Hola,\n", "no tiene nota"),
            ("id,text,nps\n1,Hola,diez\n", "no es un número"),
            ("id,text,nps\n1,Hola,11\n", "entero de 0 a 10"),
            ("id,text,nps\n1,Hola,7.5\n", "entero de 0 a 10"),
        ],
    )
    def test_invalid(self, csv_text, message):
        with pytest.raises(CsvValidationError, match=message):
            parse_survey_csv(csv_text, max_rows=10, max_text_length=200)

    def test_reuses_batch_rules(self):
        with pytest.raises(CsvValidationError):
            parse_survey_csv("id,text,nps\n1,Hola,9\n1,Hola,9\n", max_rows=10, max_text_length=200)

    def test_demo_file_is_valid(self):
        rows = parse_survey_csv(DEMO_CSV.read_bytes(), max_rows=500, max_text_length=1000)
        assert len(rows) == 24

    def test_survey_id_is_opaque_and_deterministic(self):
        first = survey_analysis_id("ana@example.com")
        second = survey_analysis_id("ana@example.com")
        assert first == second
        assert first.startswith("nps-")
        assert "ana" not in first
        assert "@" not in first
        assert survey_analysis_id("otro@example.com") != first


class TestNpsScoreStore:
    def test_save_read_update_and_prune(self, tmp_path):
        path = tmp_path / "db.sqlite3"
        with NpsScoreStore(path) as store:
            store.save_many({"a": 9, "b": 3})
            store.save_many({"a": 10})
            assert store.all_scores() == {"a": 10, "b": 3}
            assert store.keep_only(["a"]) == 1
            assert store.all_scores() == {"a": 10}

    def test_rejects_invalid_score(self, tmp_path):
        with NpsScoreStore(tmp_path / "db.sqlite3") as store, pytest.raises(ValueError):
            store.save_many({"a": 12})

    def test_uses_injected_repository_connection(self):
        repository = AnalysisRepository(":memory:")
        try:
            store = NpsScoreStore(repository)
            store.save_many({"nps-1": 9})
            assert repository.all_nps_scores() == {"nps-1": 9}
            store.close()  # no debe cerrar el repositorio ajeno
            assert repository.all_nps_scores() == {"nps-1": 9}
        finally:
            repository.close()


class TestCompareSurvey:
    def test_finds_hidden_risks_and_silent_fans(self):
        history = [
            _stored("p", sentiment=Sentiment.POS, emotion=Emotion.JOY),
            _stored("risk", sentiment=Sentiment.NEG, emotion=Emotion.ANGER, text="Furioso"),
            _stored("fan", sentiment=Sentiment.POS, emotion=Emotion.JOY, text="Genial"),
            _stored("d", sentiment=Sentiment.NEG),
            _stored("no-score", sentiment=Sentiment.NEG),
        ]
        scores = {"p": 10, "risk": 9, "fan": 3, "d": 1}
        result = compare_survey(history, scores)
        assert result.total == 4
        assert result.real_index == 0  # 2 promotores, 2 detractores
        assert result.emotional_index == 0  # 2 promotores, 2 detractores
        assert result.agreement == 50.0
        assert result.matrix["promoter"]["detractor"] == 1
        assert [d.analysis_id for d in result.hidden_risks] == ["risk"]
        assert [d.analysis_id for d in result.silent_fans] == ["fan"]
        assert result.hidden_risk_total == 1
        assert result.gap == 0

    def test_empty(self):
        result = compare_survey([], {})
        assert not result.has_data
        assert result.agreement == 0.0

    def test_excerpt_is_truncated(self):
        long_text = "Furioso " * 40
        history = [_stored("x", sentiment=Sentiment.NEG, text=long_text)]
        discrepancy = compare_survey(history, {"x": 9}).hidden_risks[0]
        assert len(discrepancy.excerpt) <= 140
        assert discrepancy.excerpt.endswith("…")


# --------------------------------------------------------------------------- alertas


def _day(day: int, hour: int = 15) -> str:
    return f"2026-12-{day:02d}T{hour:02d}:00:00+00:00"


class TestDetectSpike:
    def _baseline(self):
        items = []
        for day in (7, 8, 9):
            items.append(_stored(f"p{day}a", sentiment=Sentiment.POS, created_at=_day(day)))
            items.append(_stored(f"p{day}b", sentiment=Sentiment.POS, created_at=_day(day)))
            items.append(_stored(f"p{day}c", sentiment=Sentiment.NEU, created_at=_day(day)))
            items.append(_stored(f"d{day}", sentiment=Sentiment.NEG, created_at=_day(day)))
        return items

    def test_detects_spike_and_picks_worst_case(self):
        spike_day = [
            _stored("s1", sentiment=Sentiment.NEG, created_at=_day(10)),
            _stored("s2", sentiment=Sentiment.NEG, created_at=_day(10), urgent=True),
            _stored("s3", sentiment=Sentiment.NEG, created_at=_day(10)),
            _stored("s4", sentiment=Sentiment.POS, created_at=_day(10)),
        ]
        alert = detect_spike(self._baseline() + spike_day, today=date(2026, 12, 10))
        assert alert is not None
        assert alert.detractors == 3
        assert alert.share == 75.0
        assert alert.baseline_share == 25.0
        assert alert.jump == 50.0
        assert alert.wilson_low > alert.baseline_share
        assert alert.escalate_id == "s2"
        assert alert.is_today
        assert alert.day_label == "10 dic"

    def test_no_spike_when_stable(self):
        stable = [
            _stored("s1", sentiment=Sentiment.NEG, created_at=_day(10)),
            _stored("s2", sentiment=Sentiment.POS, created_at=_day(10)),
            _stored("s3", sentiment=Sentiment.POS, created_at=_day(10)),
            _stored("s4", sentiment=Sentiment.POS, created_at=_day(10)),
        ]
        assert detect_spike(self._baseline() + stable) is None

    def test_needs_minimum_detractors(self):
        small = [
            _stored("s1", sentiment=Sentiment.NEG, created_at=_day(10)),
            _stored("s2", sentiment=Sentiment.NEG, created_at=_day(10)),
        ]
        assert detect_spike(self._baseline() + small) is None

    def test_needs_two_days(self):
        one_day = [_stored(f"x{i}", sentiment=Sentiment.NEG) for i in range(5)]
        assert detect_spike(one_day) is None


# --------------------------------------------------------------------------- periodo


class TestPeriod:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [("7", "7"), ("30", "30"), (" TODO ", "todo"), ("x", "todo"), (None, "todo")],
    )
    def test_resolve(self, value, expected):
        assert resolve_period(value) == expected

    def test_split_current_and_previous(self):
        now = datetime(2026, 12, 20, tzinfo=UTC)

        def at(days_ago: int) -> StoredAnalysis:
            created = (now - timedelta(days=days_ago)).isoformat()
            return _stored(f"a{days_ago}", sentiment=Sentiment.POS, created_at=created)

        history = [at(1), at(6), at(8), at(13), at(20)]
        current, previous = split_period(history, 7, now=now)
        assert [s.analysis.id for s in current] == ["a1", "a6"]
        assert [s.analysis.id for s in previous] == ["a8", "a13"]

    def test_all_history(self):
        history = [_stored("a", sentiment=Sentiment.POS)]
        assert split_period(history, None) == (history, [])


class TestWilson:
    def test_reference_values(self):
        from emoscope.insights.alerts import wilson_interval

        low, high = wilson_interval(3, 4)
        assert low == pytest.approx(30.06, abs=0.05)
        assert high == pytest.approx(95.44, abs=0.05)
        assert wilson_interval(0, 0) == (0.0, 0.0)

    @pytest.mark.parametrize("args", [(5, 4), (-1, 4), (True, 4)])
    def test_rejects_invalid(self, args):
        from emoscope.insights.alerts import wilson_interval

        with pytest.raises(ValueError):
            wilson_interval(*args)

    def test_small_noisy_day_does_not_alert(self):
        # Base 40% detractores; un día con 3 de 4 (75%) tiene Wilson inferior 30%: no alerta.
        base = []
        for day in (7, 8, 9):
            for i in range(5):
                sentiment = Sentiment.NEG if i < 2 else Sentiment.POS
                base.append(_stored(f"b{day}{i}", sentiment=sentiment, created_at=_day(day)))
        noisy = [
            _stored(
                f"n{i}", sentiment=Sentiment.NEG if i < 3 else Sentiment.POS, created_at=_day(10)
            )
            for i in range(4)
        ]
        assert detect_spike(base + noisy) is None
