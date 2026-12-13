"""Validación del proxy de recomendación contra una encuesta NPS (issue #8)."""

from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest

from emoscope.domain import Analysis, Emotion, Sentiment
from emoscope.inference import DemoAnalyzer, RawPrediction
from emoscope.insights.nps_survey import compare_survey, parse_survey_csv
from emoscope.insights.proxy_evaluation import paired_gap_interval
from emoscope.insights.survey_validation import SurveyWave, validate_survey
from emoscope.repository import StoredAnalysis

ROOT = Path(__file__).resolve().parents[1]
DEMO_SURVEY = ROOT / "static" / "ejemplos" / "encuesta_nps_demo.csv"
WAVE = SurveyWave("2026-Q4", date(2026, 11, 1), date(2026, 11, 30), "sintetica")


def _load_script():
    spec = importlib.util.spec_from_file_location(
        "validate_nps_survey", ROOT / "scripts" / "validate_nps_survey.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _FixedAnalyzer:
    model_version = "fixed"

    def __init__(self, mapping):
        self.mapping = mapping

    def load(self):
        pass

    def predict(self, text):
        sentiment, score, emotion = self.mapping[text]
        return RawPrediction(sentiment, score, emotion, 0.9, "fixed")


def _rows(csv_text):
    return parse_survey_csv(csv_text, max_rows=500, max_text_length=2000)


class TestPairedGapInterval:
    def test_identical_postures_have_zero_width(self):
        # Arrange
        labels = ["promoter", "passive", "detractor"]
        # Act
        gap, low, high = paired_gap_interval(labels, labels)
        # Assert
        assert (gap, low, high) == (0.0, 0.0, 0.0)

    def test_reference_value(self):
        # Arrange: d = [100, 100, 0, 0] -> media 50, sd 57,735, se 28,868
        real = ["promoter", "passive", "passive", "detractor"]
        proxy = ["passive", "detractor", "passive", "detractor"]
        # Act
        gap, low, high = paired_gap_interval(real, proxy)
        # Assert
        assert gap == pytest.approx(50.0)
        assert low == pytest.approx(50 - 1.96 * 28.8675, abs=0.01)
        assert high == pytest.approx(50 + 1.96 * 28.8675, abs=0.01)

    def test_gap_equals_index_difference(self):
        real = ["promoter"] * 6 + ["detractor"] * 4
        proxy = ["passive"] * 5 + ["detractor"] * 5
        gap, _, _ = paired_gap_interval(real, proxy)
        assert gap == pytest.approx((60 - 40) - (0 - 50))

    @pytest.mark.parametrize(("real", "proxy"), [(["promoter"], ["promoter"]), (["a"], [])])
    def test_rejects_invalid(self, real, proxy):
        with pytest.raises(ValueError):
            paired_gap_interval(real, proxy)


class TestSurveyWave:
    def test_rejects_inverted_dates(self):
        with pytest.raises(ValueError, match="posterior"):
            SurveyWave("ola", date(2026, 12, 2), date(2026, 12, 1), "real")

    @pytest.mark.parametrize(("name", "kind"), [(" ", "real"), ("ola", "oficial")])
    def test_rejects_bad_name_or_kind(self, name, kind):
        with pytest.raises(ValueError):
            SurveyWave(name, date(2026, 12, 1), date(2026, 12, 1), kind)


class TestValidateSurvey:
    def test_matrix_kappa_and_metadata(self):
        # Arrange
        rows = _rows("id,text,nps\n1,bueno,10\n2,malo,9\n3,neutro,8\n4,feo,2\n")
        analyzer = _FixedAnalyzer(
            {
                "bueno": ("POS", 0.9, "joy"),
                "malo": ("NEG", 0.9, "anger"),
                "neutro": ("NEU", 0.9, "others"),
                "feo": ("NEG", 0.9, "anger"),
            }
        )
        # Act
        result = validate_survey(rows, analyzer, WAVE, source_sha256="abc")
        # Assert
        assert result.confusion["promoter"] == {"promoter": 1, "passive": 0, "detractor": 1}
        assert result.confusion["passive"]["passive"] == 1
        assert result.confusion["detractor"]["detractor"] == 1
        assert result.accuracy == pytest.approx(0.75)
        assert result.real_index == 25 and result.proxy_index == -25
        assert result.gap == pytest.approx(50.0)
        assert result.gap_low < result.gap < result.gap_high
        assert result.small_sample
        data = result.to_dict()
        assert data["wave"] == {
            "name": "2026-Q4",
            "collected_from": "2026-11-01",
            "collected_to": "2026-11-30",
            "source_kind": "sintetica",
        }
        assert "no es NPS oficial" in data["label"]

    def test_needs_two_answers(self):
        rows = _rows("id,text,nps\n1,bueno,10\n")
        with pytest.raises(ValueError):
            validate_survey(
                rows, _FixedAnalyzer({"bueno": ("POS", 0.9, "joy")}), WAVE, source_sha256="x"
            )


class TestScript:
    def test_synthetic_demo_csv(self, tmp_path):
        # Arrange
        script = _load_script()
        args = ["--survey", str(DEMO_SURVEY), "--wave", "Demo 2026", "--collected-from",
                "2026-12-01", "--collected-to", "2026-12-01", "--source-kind", "sintetica",
                "--output-dir", str(tmp_path)]  # fmt: skip
        # Act
        assert script.main(args) == 0
        # Assert
        data = json.loads((tmp_path / "survey-demo-2026.json").read_text(encoding="utf-8"))
        assert data["n"] == 24
        assert data["wave"]["source_kind"] == "sintetica"
        report = (tmp_path / "survey-demo-2026.md").read_text(encoding="utf-8")
        assert "no es un NPS oficial" in report
        assert "sintética" in report
        assert "NPS-001" not in report and "Excelente atención" not in report

    def test_real_export_format(self, tmp_path):
        # Arrange: export típico de herramienta de encuestas (BOM, CRLF, nota "9,0",
        # columna extra). Textos inventados; no se versionan datos reales.
        survey = tmp_path / "export.csv"
        survey.write_bytes(
            "﻿id,text,nps,canal\r\n"
            'r1,Excelente servicio y muy feliz con la atención,"9,0",web\r\n'
            "r2,Pésimo servicio y mala atención,3,app\r\n"
            "r3,La factura llegó,7,web\r\n".encode()
        )
        script = _load_script()
        args = ["--survey", str(survey), "--wave", "2026-Q4", "--collected-from", "2026-10-01",
                "--collected-to", "2026-12-31", "--source-kind", "real",
                "--output-dir", str(tmp_path)]  # fmt: skip
        # Act
        assert script.main(args) == 0
        # Assert
        data = json.loads((tmp_path / "survey-2026-q4.json").read_text(encoding="utf-8"))
        assert data["n"] == 3
        assert data["real_distribution"] == {"promoter": 1, "passive": 1, "detractor": 1}
        assert len(data["source_sha256"]) == 64
        report = (tmp_path / "survey-2026-q4.md").read_text(encoding="utf-8")
        assert "Fuente: real" in report
        assert "r1" not in report and "Pésimo" not in report

    def test_wave_slug_rejects_empty(self):
        with pytest.raises(ValueError):
            _load_script().wave_slug("***")


class TestRadarComparison:
    def test_compare_survey_reports_kappa_and_interval(self):
        # Arrange
        analyzer = DemoAnalyzer()
        analyzer.load()
        rows = parse_survey_csv(DEMO_SURVEY.read_bytes(), max_rows=500, max_text_length=2000)
        history = []
        for r in rows:
            raw = analyzer.predict(r.row.text)
            analysis = Analysis(
                id=r.row.id,
                text=r.row.text,
                sentiment=raw.sentiment,
                sentiment_score=raw.sentiment_score,
                emotion=raw.emotion,
                emotion_score=raw.emotion_score,
                urgent=False,
            )
            history.append(StoredAnalysis(created_at="2026-12-01T00:00:00", analysis=analysis))
        # Act
        survey = compare_survey(history, {r.row.id: r.score for r in rows})
        # Assert
        assert survey.kappa is not None and -1 <= survey.kappa <= 1
        assert survey.gap_low is not None and survey.gap_high is not None
        assert survey.gap_low <= survey.gap <= survey.gap_high

    def test_single_answer_has_no_interval(self):
        analysis = Analysis(
            id="a", text="x", sentiment=Sentiment.POS, sentiment_score=0.9,
            emotion=Emotion.JOY, emotion_score=0.9, urgent=False,
        )  # fmt: skip
        survey = compare_survey(
            [StoredAnalysis(created_at="2026-12-01", analysis=analysis)], {"a": 10}
        )
        assert survey.kappa is not None
        assert survey.gap_low is None and survey.gap_high is None
