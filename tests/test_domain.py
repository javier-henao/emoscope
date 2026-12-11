from __future__ import annotations

import dataclasses

import pytest

from emoscope.domain import Analysis, Emotion, Sentiment, Urgency


class TestEnums:
    @pytest.mark.parametrize(
        ("emotion", "label"),
        [
            (Emotion.ANGER, "Enojo"),
            (Emotion.DISGUST, "Asco"),
            (Emotion.FEAR, "Miedo"),
            (Emotion.JOY, "Alegría"),
            (Emotion.SADNESS, "Tristeza"),
            (Emotion.SURPRISE, "Sorpresa"),
            (Emotion.OTHERS, "Otra / neutral"),
        ],
    )
    def test_emotion_labels(self, emotion, label):
        assert emotion.label_es == label

    @pytest.mark.parametrize(
        ("sentiment", "label"),
        [(Sentiment.POS, "Positivo"), (Sentiment.NEU, "Neutro"), (Sentiment.NEG, "Negativo")],
    )
    def test_sentiment_labels(self, sentiment, label):
        assert sentiment.label_es == label

    def test_urgency_values(self):
        assert Urgency.URGENT.value == "urgent"
        assert Urgency.NORMAL.value == "normal"


class TestAnalysis:
    def test_valid_analysis(self, analysis):
        assert analysis.id == "a-1"
        assert analysis.urgent is True
        assert analysis.sentiment is Sentiment.NEG
        assert analysis.emotion is Emotion.ANGER

    def test_to_dict_contains_contract(self, analysis):
        data = analysis.to_dict()
        assert data["sentiment"] == "NEG"
        assert data["emotion"] == "anger"
        assert data["urgent"] is True
        assert data["sentiment_score"] == pytest.approx(0.91)
        assert data["urgency"] == "urgent"

    def test_percentages(self, analysis):
        assert analysis.sentiment_percent == 91.0
        assert analysis.emotion_percent == 88.0

    def test_urgency_property(self, analysis):
        assert analysis.urgency is Urgency.URGENT

    def test_validates_empty_id(self):
        with pytest.raises(ValueError, match="id"):
            Analysis("", "texto", Sentiment.NEU, 0.5, Emotion.OTHERS, 0.5, False)

    def test_validates_whitespace_id(self):
        with pytest.raises(ValueError, match="id"):
            Analysis("   ", "texto", Sentiment.NEU, 0.5, Emotion.OTHERS, 0.5, False)

    def test_validates_empty_text(self):
        with pytest.raises(ValueError, match="texto"):
            Analysis("a", "   ", Sentiment.NEU, 0.5, Emotion.OTHERS, 0.5, False)

    def test_validates_urgent_bool(self):
        with pytest.raises(ValueError, match="urgent"):
            Analysis("a", "texto", Sentiment.NEU, 0.5, Emotion.OTHERS, 0.5, "sí")

    def test_validates_reviewed_bool(self):
        with pytest.raises(ValueError, match="reviewed"):
            Analysis(
                "a",
                "texto",
                Sentiment.NEU,
                0.5,
                Emotion.OTHERS,
                0.5,
                False,
                reviewed="sí",
            )

    @pytest.mark.parametrize("score", [-0.01, 1.01])
    def test_validates_sentiment_score_range(self, score):
        with pytest.raises(ValueError, match="sentiment_score"):
            Analysis("a", "texto", Sentiment.NEU, score, Emotion.OTHERS, 0.5, False)

    @pytest.mark.parametrize("score", [-0.01, 1.01])
    def test_validates_emotion_score_range(self, score):
        with pytest.raises(ValueError, match="emotion_score"):
            Analysis("a", "texto", Sentiment.NEU, 0.5, Emotion.OTHERS, score, False)

    def test_validates_score_type(self):
        with pytest.raises(ValueError, match="sentiment_score"):
            Analysis("a", "texto", Sentiment.NEU, True, Emotion.OTHERS, 0.5, False)

    def test_coerces_enum_strings(self):
        analysis = Analysis("a", "texto", "NEG", 0.7, "anger", 0.8, True)
        assert analysis.sentiment is Sentiment.NEG
        assert analysis.emotion is Emotion.ANGER

    def test_invalid_enum_string(self):
        with pytest.raises(ValueError):
            Analysis("a", "texto", "ALEGRE", 0.7, Emotion.OTHERS, 0.5, False)

    def test_is_frozen(self, analysis):
        with pytest.raises(dataclasses.FrozenInstanceError):
            analysis.urgent = False

    def test_equality(self, analysis):
        same = dataclasses.replace(analysis)
        assert same == analysis

    def test_defaults(self):
        analysis = Analysis("a", "texto", Sentiment.NEU, 0.5, Emotion.OTHERS, 0.5, False)
        assert analysis.urgency_reason == ""
        assert analysis.model_version == ""
        assert analysis.reviewed is False
