from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from emoscope.api import create_app
from emoscope.config import Settings
from emoscope.domain import Analysis, Emotion, Sentiment
from emoscope.inference import DemoAnalyzer
from emoscope.repository import AnalysisRepository
from emoscope.service import EmoScopeService


@pytest.fixture
def settings(tmp_path):
    return Settings(
        model_mode="demo",
        database_path=str(tmp_path / "emoscope-test.sqlite3"),
        max_text_length=200,
        max_batch_rows=5,
        urgent_emotion_threshold=0.70,
        urgent_sentiment_threshold=0.70,
        email_enabled=False,
        resend_api_key="",
    )


@pytest.fixture
def analyzer():
    return DemoAnalyzer()


@pytest.fixture
def repository(settings):
    repo = AnalysisRepository(settings.database_path)
    yield repo
    repo.close()


@pytest.fixture
def service(settings, analyzer, repository):
    return EmoScopeService(
        analyzer=analyzer,
        repository=repository,
        settings=settings,
    )


@pytest.fixture
def client(settings, analyzer, repository):
    app = create_app(settings=settings, analyzer=analyzer, repository=repository)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def analysis():
    return Analysis(
        id="a-1",
        text="El servicio fue pésimo y nadie respondió.",
        sentiment=Sentiment.NEG,
        sentiment_score=0.91,
        emotion=Emotion.ANGER,
        emotion_score=0.88,
        urgent=True,
        urgency_reason="Enojo y sentimiento negativo con alta confianza.",
        model_version="demo-lexicon-0.1",
    )


@pytest.fixture
def sample_csv():
    return (
        "id,text\n"
        '1,"Excelente atención, gracias por responder."\n'
        "2,Llevo 40 minutos en la fila y nadie atiende la caja.\n"
    ).encode()
