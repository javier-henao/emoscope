from __future__ import annotations

import pytest

from emoscope.config import Settings
from emoscope.domain import Emotion, Sentiment
from emoscope.urgent import UrgencyDecision, decide_urgency


@pytest.mark.parametrize(
    ("emotion", "emotion_score", "sentiment", "sentiment_score", "urgent", "reason_fragment"),
    [
        (Emotion.ANGER, 0.90, Sentiment.NEG, 0.90, True, "Enojo y sentimiento negativo"),
        (Emotion.ANGER, 0.90, Sentiment.NEU, 0.10, True, "Enojo"),
        (Emotion.ANGER, 0.70, Sentiment.NEU, 0.10, True, "Enojo"),
        (Emotion.ANGER, 0.69, Sentiment.NEG, 0.95, True, "Sentimiento negativo"),
        (Emotion.ANGER, 0.69, Sentiment.NEG, 0.69, False, "Sin señal"),
        (Emotion.JOY, 0.99, Sentiment.POS, 0.99, False, "Sin señal"),
        (Emotion.SADNESS, 0.99, Sentiment.NEG, 0.99, True, "Sentimiento negativo"),
        (Emotion.FEAR, 0.99, Sentiment.NEG, 0.80, True, "Sentimiento negativo"),
        (Emotion.DISGUST, 0.99, Sentiment.NEU, 0.50, False, "Sin señal"),
        (Emotion.SURPRISE, 0.99, Sentiment.POS, 0.80, False, "Sin señal"),
        (Emotion.OTHERS, 0.99, Sentiment.NEG, 0.80, True, "Sentimiento negativo"),
        (Emotion.OTHERS, 0.99, Sentiment.NEU, 0.50, False, "Sin señal"),
        (Emotion.ANGER, 0.50, Sentiment.POS, 0.99, False, "Sin señal"),
        (Emotion.ANGER, 1.00, Sentiment.NEG, 1.00, True, "Enojo y sentimiento negativo"),
        (Emotion.ANGER, 0.00, Sentiment.NEG, 0.00, False, "Sin señal"),
    ],
)
def test_urgency_matrix(
    settings, emotion, emotion_score, sentiment, sentiment_score, urgent, reason_fragment
):
    decision = decide_urgency(
        emotion=emotion,
        emotion_score=emotion_score,
        sentiment=sentiment,
        sentiment_score=sentiment_score,
        settings=settings,
    )
    assert isinstance(decision, UrgencyDecision)
    assert decision.urgent is urgent
    assert reason_fragment in decision.reason


@pytest.mark.parametrize("score", [-0.01, 1.01, True, "0.8"])
def test_invalid_emotion_score(settings, score):
    with pytest.raises(ValueError):
        decide_urgency(
            emotion=Emotion.ANGER,
            emotion_score=score,
            sentiment=Sentiment.NEG,
            sentiment_score=0.8,
            settings=settings,
        )


@pytest.mark.parametrize("score", [-0.01, 1.01, True, "0.8"])
def test_invalid_sentiment_score(settings, score):
    with pytest.raises(ValueError):
        decide_urgency(
            emotion=Emotion.ANGER,
            emotion_score=0.8,
            sentiment=Sentiment.NEG,
            sentiment_score=score,
            settings=settings,
        )


def test_custom_thresholds():
    settings = Settings(
        urgent_emotion_threshold=0.50,
        urgent_sentiment_threshold=0.90,
    )
    assert decide_urgency(
        emotion=Emotion.ANGER,
        emotion_score=0.55,
        sentiment=Sentiment.NEU,
        sentiment_score=0.10,
        settings=settings,
    ).urgent
    assert not decide_urgency(
        emotion=Emotion.SADNESS,
        emotion_score=0.99,
        sentiment=Sentiment.NEG,
        sentiment_score=0.80,
        settings=settings,
    ).urgent


def test_unknown_emotion(settings):
    with pytest.raises(ValueError):
        decide_urgency(
            emotion="happy",
            emotion_score=0.9,
            sentiment=Sentiment.POS,
            sentiment_score=0.9,
            settings=settings,
        )


def test_unknown_sentiment(settings):
    with pytest.raises(ValueError):
        decide_urgency(
            emotion=Emotion.JOY,
            emotion_score=0.9,
            sentiment="POSITIVO",
            sentiment_score=0.9,
            settings=settings,
        )
