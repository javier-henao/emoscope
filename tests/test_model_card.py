from __future__ import annotations

from typing import cast

import pytest

from emoscope.model_card import (
    EMOTION_MODEL,
    MODEL_CARDS,
    MODEL_CARDS_BY_ID,
    SENTIMENT_MODEL,
    ModelCard,
    license_notice,
)


class TestModelCard:
    def test_emotion_identity(self):
        assert EMOTION_MODEL.model_id == "pysentimiento/robertuito-emotion-analysis"
        assert EMOTION_MODEL.task.startswith("Clasificación de emociones")
        assert EMOTION_MODEL.language == "es"

    def test_sentiment_identity(self):
        assert SENTIMENT_MODEL.model_id == "pysentimiento/robertuito-sentiment-analysis"
        assert "POS" in SENTIMENT_MODEL.task

    def test_metrics(self):
        assert EMOTION_MODEL.metrics["macro_f1"] == 0.560
        assert SENTIMENT_MODEL.metrics["macro_f1"] == 0.705

    def test_weights(self):
        assert EMOTION_MODEL.weights_mb == 435
        assert SENTIMENT_MODEL.weights_mb == 435
        assert sum(card.weights_mb for card in MODEL_CARDS) == 870

    def test_licenses_are_non_commercial(self):
        for card in MODEL_CARDS:
            assert card.commercial_use is False
            assert card.academic_only is True
            assert card.license_url.startswith("https://")

    def test_license_summary(self):
        assert "no comercial" in EMOTION_MODEL.license_summary.lower()

    def test_model_cards_index(self):
        assert set(MODEL_CARDS_BY_ID) == {card.model_id for card in MODEL_CARDS}

    def test_license_notice(self):
        notice = license_notice()
        assert "TASS" in notice
        assert "no comercial" in notice.lower()

    def test_to_dict(self):
        data = EMOTION_MODEL.to_dict()
        assert data["model_id"] == EMOTION_MODEL.model_id
        metrics = cast(dict[str, float], data["metrics"])
        assert metrics["macro_f1"] == 0.560
        assert len(data["limitations"]) >= 3

    @pytest.mark.parametrize("field", ["model_id", "task"])
    def test_empty_identity(self, field):
        kwargs = {
            "model_id": "x",
            "task": "t",
            "language": "es",
            "base_model": "b",
            "training_data": "d",
            "metrics": {"macro_f1": 0.5},
            "weights_mb": 1,
            "license_name": "no comercial",
            "license_url": "https://example.com",
            "commercial_use": False,
            "hardware": "CPU",
            "version": "v1",
            "limitations": ("x",),
        }
        kwargs[field] = "   "
        with pytest.raises(ValueError):
            ModelCard(**kwargs)

    def test_invalid_weights(self):
        with pytest.raises(ValueError):
            ModelCard(
                model_id="x",
                task="t",
                language="es",
                base_model="b",
                training_data="d",
                metrics={"macro_f1": 0.5},
                weights_mb=0,
                license_name="no comercial",
                license_url="https://example.com",
                commercial_use=False,
                hardware="CPU",
                version="v1",
                limitations=("x",),
            )

    def test_empty_metrics(self):
        with pytest.raises(ValueError):
            ModelCard(
                model_id="x",
                task="t",
                language="es",
                base_model="b",
                training_data="d",
                metrics={},
                weights_mb=1,
                license_name="no comercial",
                license_url="https://example.com",
                commercial_use=False,
                hardware="CPU",
                version="v1",
                limitations=("x",),
            )

    def test_metric_out_of_range(self):
        with pytest.raises(ValueError):
            ModelCard(
                model_id="x",
                task="t",
                language="es",
                base_model="b",
                training_data="d",
                metrics={"macro_f1": 1.5},
                weights_mb=1,
                license_name="no comercial",
                license_url="https://example.com",
                commercial_use=False,
                hardware="CPU",
                version="v1",
                limitations=("x",),
            )

    def test_invalid_license_url(self):
        with pytest.raises(ValueError):
            ModelCard(
                model_id="x",
                task="t",
                language="es",
                base_model="b",
                training_data="d",
                metrics={"macro_f1": 0.5},
                weights_mb=1,
                license_name="no comercial",
                license_url="ftp://example.com",
                commercial_use=False,
                hardware="CPU",
                version="v1",
                limitations=("x",),
            )

    def test_non_commercial_name_required(self):
        with pytest.raises(ValueError):
            ModelCard(
                model_id="x",
                task="t",
                language="es",
                base_model="b",
                training_data="d",
                metrics={"macro_f1": 0.5},
                weights_mb=1,
                license_name="MIT",
                license_url="https://example.com",
                commercial_use=False,
                hardware="CPU",
                version="v1",
                limitations=("x",),
            )
