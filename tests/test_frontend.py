"""Pruebas del cliente Streamlit: navegación, errores, estados vacíos y límites.

La UI se ejecuta con ``streamlit.testing.v1.AppTest`` y un ``httpx.Client``
simulado. No se levanta la API ni se importa el modelo.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
APP = FRONTEND / "streamlit_app.py"

Handler = Callable[..., Any]

HEALTH = {
    "status": "ok",
    "app": "EmoScope",
    "version": "0.2.0",
    "contract_version": "v1",
    "model_mode": "demo",
    "model_loaded": True,
    "models": [],
    "commercial_use": False,
}
EMPTY_STATS = {"total": 0, "urgent": 0, "by_emotion": {}, "by_sentiment": {}}
EMPTY_EXPERIMENTS = {"runs": [], "candidate": None}


class FakeResponse:
    """Respuesta HTTP mínima que imita la interfaz de httpx."""

    def __init__(self, payload: Any = None, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        return None

    def json(self) -> Any:
        return self._payload


def _install_client(monkeypatch: pytest.MonkeyPatch, handler: Handler) -> None:
    """Sustituye httpx.Client por una versión controlada por la prueba."""

    class _Client:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> _Client:
            return self

        def __exit__(self, *args: Any) -> bool:
            return False

        def get(self, url: str, params: Any = None) -> FakeResponse:
            return handler("GET", url, params=params)

        def post(self, url: str, json: Any = None, files: Any = None) -> FakeResponse:
            return handler("POST", url, json=json, files=files)

    monkeypatch.setattr(httpx, "Client", _Client)


def _success(method: str, url: str, **kwargs: Any) -> FakeResponse:
    if url.endswith("/api/v1/health"):
        return FakeResponse(HEALTH)
    if url.endswith("/api/v1/stats"):
        return FakeResponse(EMPTY_STATS)
    if url.endswith("/api/v1/analyses"):
        return FakeResponse([])
    if url.endswith("/api/v1/experiments"):
        return FakeResponse(EMPTY_EXPERIMENTS)
    raise AssertionError(f"URL inesperada: {url}")


def _with_data(method: str, url: str, **kwargs: Any) -> FakeResponse:
    if url.endswith("/api/v1/health"):
        return FakeResponse(HEALTH)
    if url.endswith("/api/v1/stats"):
        return FakeResponse({"total": 2, "urgent": 1, "by_emotion": {}, "by_sentiment": {}})
    if url.endswith("/api/v1/analyses"):
        return FakeResponse(
            [
                {
                    "id": "ticket-1",
                    "text": "Comentario sintético",
                    "sentiment_label": "NEG",
                    "emotion_label": "anger",
                    "urgent": True,
                }
            ]
        )
    if url.endswith("/api/v1/experiments"):
        run = {
            "run": "sensible-055",
            "emotion_threshold": 0.55,
            "sentiment_threshold": 0.55,
            "urgent_recall": 0.8235,
            "urgent_precision": 0.8235,
            "urgent_f1": 0.8235,
            "sentiment_macro_f1": 0.9497,
            "emotion_macro_f1": 0.9107,
            "latency_p95_ms": 0.012,
            "run_id": "run-1",
        }
        candidate = {
            "run_name": "sensible-055",
            "run_id": "run-1",
            "thresholds": {"emotion": 0.55, "sentiment": 0.55},
            "metrics": {"urgent_recall": 0.8235, "urgent_precision": 0.8235},
            "meets_urgent_recall": False,
            "justification": "Candidato documentado.",
            "model_version": "2",
        }
        return FakeResponse({"runs": [run], "candidate": candidate})
    raise AssertionError(f"URL inesperada: {url}")


def _failure(exc: Exception) -> Handler:
    def handler(method: str, url: str, **kwargs: Any) -> FakeResponse:
        raise exc

    return handler


def _run_app() -> AppTest:
    return AppTest.from_file(str(APP), default_timeout=30).run()


@pytest.fixture(autouse=True)
def _frontend_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EMOSCOPE_API_URL", "http://api.test")
    monkeypatch.setenv("MLFLOW_TRACKING_URI", "http://mlflow.test")


def test_frontend_only_consumes_http() -> None:
    forbidden = {"emoscope", "torch", "transformers", "pysentimiento"}
    findings: list[str] = []
    for path in FRONTEND.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] in forbidden:
                        findings.append(f"{path.relative_to(ROOT)}: import {alias.name}")
            elif (
                isinstance(node, ast.ImportFrom)
                and node.module
                and node.module.split(".")[0] in forbidden
            ):
                findings.append(f"{path.relative_to(ROOT)}: from {node.module}")

    assert not findings, findings


def test_navigation_links_to_jinja_ui_and_mlflow(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_client(monkeypatch, _success)

    at = _run_app()

    assert not at.exception
    sidebar = "\n".join(str(item.value) for item in at.sidebar.markdown)
    for suffix in ("/", "/analizar", "/historial", "/experimentos", "/modelo", "/docs"):
        assert f"http://api.test{suffix}" in sidebar
    assert any(button.url == "http://mlflow.test" for button in at.link_button)


def test_invalid_mlflow_url_is_not_linked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MLFLOW_TRACKING_URI", "javascript:alert(1)")
    _install_client(monkeypatch, _success)

    at = _run_app()

    assert not at.exception
    assert not any("javascript:" in (button.url or "") for button in at.link_button)
    captions = "\n".join(str(item.value) for item in at.caption)
    assert "MLFLOW_TRACKING_URI" in captions


def test_api_down_shows_actionable_message(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_client(monkeypatch, _failure(httpx.ConnectError("sin conexión")))

    at = _run_app()

    assert not at.exception
    messages = "\n".join(str(item.value) for item in [*at.error, *at.info])
    assert "No se pudo conectar con la API" in messages
    assert "http://api.test" in messages
    assert "make run" in messages
    assert "Traceback" not in messages


def test_timeout_shows_specific_message(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_client(monkeypatch, _failure(httpx.ReadTimeout("demasiado lento")))

    at = _run_app()

    assert not at.exception
    messages = "\n".join(str(item.value) for item in [*at.error, *at.info])
    assert "no respondió a tiempo" in messages
    assert "http://api.test" in messages
    assert "make run" in messages


def test_empty_states_are_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_client(monkeypatch, _success)

    at = _run_app()

    assert not at.exception
    infos = "\n".join(str(item.value) for item in at.info)
    assert "Todavía no hay análisis" in infos
    assert "Todavía no hay experimentos" in infos


def test_success_renders_history_and_candidate(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_client(monkeypatch, _with_data)

    at = _run_app()

    assert not at.exception
    markdown = "\n".join(str(item.value) for item in at.markdown)
    assert "sensible-055" in markdown
    assert "Candidato" in markdown
    assert len(at.dataframe) >= 1
