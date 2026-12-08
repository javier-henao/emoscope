from __future__ import annotations

import pytest

from emoscope.domain import Emotion, Sentiment
from emoscope.inference import (
    AnalyzerUnavailable,
    DemoAnalyzer,
    RawPrediction,
    TransformersAnalyzer,
    get_analyzer,
)


@pytest.mark.parametrize(
    ("text", "emotion"),
    [
        ("Excelente atención, gracias por responder", Emotion.JOY),
        ("Estoy muy feliz con el servicio", Emotion.JOY),
        ("Estoy enojado, pésimo servicio", Emotion.ANGER),
        ("Estoy triste y decepcionado", Emotion.SADNESS),
        ("Tengo miedo y estoy preocupado", Emotion.FEAR),
        ("Qué sorpresa, no esperaba esto", Emotion.SURPRISE),
        ("Me da asco este lugar", Emotion.DISGUST),
        ("El paquete llegó hoy", Emotion.OTHERS),
    ],
)
def test_demo_emotion(text, emotion):
    prediction = DemoAnalyzer().predict(text)
    assert prediction.emotion is emotion


@pytest.mark.parametrize(
    ("text", "sentiment"),
    [
        ("Excelente atención, gracias", Sentiment.POS),
        ("Estoy feliz y encantado", Sentiment.POS),
        ("Pésimo servicio, estoy enojado", Sentiment.NEG),
        ("No me gustó, no funciona", Sentiment.NEG),
        ("El paquete llegó hoy", Sentiment.NEU),
    ],
)
def test_demo_sentiment(text, sentiment):
    prediction = DemoAnalyzer().predict(text)
    assert prediction.sentiment is sentiment


def test_demo_scores_are_ranges():
    prediction = DemoAnalyzer().predict("Excelente atención")
    assert 0.0 <= prediction.sentiment_score <= 1.0
    assert 0.0 <= prediction.emotion_score <= 1.0


def test_demo_version():
    assert DemoAnalyzer().predict("Hola").model_version == "demo-lexicon-0.1"


@pytest.mark.parametrize("text", ["", "   ", None, 123])
def test_demo_rejects_invalid_text(text):
    with pytest.raises(ValueError):
        DemoAnalyzer().predict(text)


def test_demo_is_deterministic():
    analyzer = DemoAnalyzer()
    first = analyzer.predict("Estoy enojado")
    second = analyzer.predict("Estoy enojado")
    assert first == second


def test_get_analyzer_demo(settings):
    assert isinstance(get_analyzer(settings), DemoAnalyzer)


def test_get_analyzer_transformers_missing(monkeypatch, settings):
    settings = settings.model_copy(update={"model_mode": "transformers"})
    monkeypatch.setattr("emoscope.inference.importlib.util.find_spec", lambda name: None)
    with pytest.raises(AnalyzerUnavailable, match="extra ml"):
        get_analyzer(settings)


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("POS", Sentiment.POS),
        ("positive", Sentiment.POS),
        ("NEU", Sentiment.NEU),
        ("neutral", Sentiment.NEU),
        ("NEG", Sentiment.NEG),
        ("negative", Sentiment.NEG),
        ("LABEL_0", Sentiment.NEG),
        ("LABEL_1", Sentiment.NEU),
        ("LABEL_2", Sentiment.POS),
        ("otro", Sentiment.NEU),
    ],
)
def test_map_sentiment(label, expected):
    assert TransformersAnalyzer._map_sentiment(label) is expected


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("anger", Emotion.ANGER),
        ("disgust", Emotion.DISGUST),
        ("fear", Emotion.FEAR),
        ("joy", Emotion.JOY),
        ("sadness", Emotion.SADNESS),
        ("surprise", Emotion.SURPRISE),
        ("others", Emotion.OTHERS),
        ("neutral", Emotion.OTHERS),
        ("otro", Emotion.OTHERS),
    ],
)
def test_map_emotion(label, expected):
    assert TransformersAnalyzer._map_emotion(label) is expected


def test_transformers_predict_with_fake_pipelines(settings):
    analyzer = TransformersAnalyzer(settings)
    analyzer._emotion_pipeline = lambda text: [{"label": "joy", "score": 0.91}]
    analyzer._sentiment_pipeline = lambda text: [{"label": "POS", "score": 0.87}]
    prediction = analyzer.predict("Excelente")
    assert prediction.emotion is Emotion.JOY
    assert prediction.emotion_score == 0.91
    assert prediction.sentiment is Sentiment.POS
    assert prediction.sentiment_score == 0.87
    assert prediction.model_version.startswith("hf:")


def test_transformers_predict_empty(settings):
    analyzer = TransformersAnalyzer(settings)
    with pytest.raises(ValueError):
        analyzer.predict("  ")


def test_first_empty_list():
    with pytest.raises(AnalyzerUnavailable):
        TransformersAnalyzer._first([])


def test_first_single_dict():
    assert TransformersAnalyzer._first({"label": "POS", "score": 1.0})["label"] == "POS"


@pytest.mark.parametrize("score", [-0.1, 1.1, True, "0.5"])
def test_raw_prediction_invalid_score(score):
    with pytest.raises(ValueError):
        RawPrediction(Sentiment.POS, score, Emotion.JOY, 0.5, "v")


def test_raw_prediction_coerces_strings():
    prediction = RawPrediction("POS", 0.5, "joy", 0.5, "v")
    assert prediction.sentiment is Sentiment.POS
    assert prediction.emotion is Emotion.JOY


def test_get_analyzer_transformers_present(monkeypatch, settings):
    settings = settings.model_copy(update={"model_mode": "transformers"})
    monkeypatch.setattr("emoscope.inference.importlib.util.find_spec", lambda name: object())
    assert isinstance(get_analyzer(settings), TransformersAnalyzer)


def test_transformers_predict_unloaded_raises(settings):
    analyzer = TransformersAnalyzer(settings)
    with pytest.raises(AnalyzerUnavailable, match="no está cargado"):
        analyzer.predict("Hola")


def test_transformers_load_wraps_pipeline_error(monkeypatch, settings):
    import sys
    import types

    fake = types.ModuleType("transformers")

    def boom(*args, **kwargs):
        raise OSError("sin red")

    fake.pipeline = boom
    monkeypatch.setitem(sys.modules, "transformers", fake)
    monkeypatch.setattr("emoscope.inference.importlib.util.find_spec", lambda name: object())
    analyzer = TransformersAnalyzer(settings)
    with pytest.raises(AnalyzerUnavailable, match="No se pudieron cargar"):
        analyzer.load()


def test_transformers_predict_wraps_inference_error(settings):
    analyzer = TransformersAnalyzer(settings)

    def boom(text):
        raise OSError("runtime")

    analyzer._emotion_pipeline = boom
    analyzer._sentiment_pipeline = boom
    with pytest.raises(AnalyzerUnavailable, match="Fallo de inferencia"):
        analyzer.predict("Hola")
