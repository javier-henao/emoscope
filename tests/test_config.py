from __future__ import annotations

import pytest
from pydantic import ValidationError

from emoscope.config import Settings, clear_settings_cache, get_settings


class TestSettings:
    def test_defaults(self):
        settings = Settings(_env_file=None)
        assert settings.app_name == "EmoScope"
        assert settings.model_mode == "demo"
        assert settings.urgent_emotion_threshold == 0.70
        assert settings.urgent_sentiment_threshold == 0.70
        assert settings.max_batch_rows == 500

    def test_custom_values(self, tmp_path):
        settings = Settings(
            model_mode="transformers",
            database_path=str(tmp_path / "db.sqlite3"),
            max_text_length=300,
            max_batch_rows=10,
        )
        assert settings.model_mode == "transformers"
        assert settings.max_batch_rows == 10
        assert settings.max_text_length == 300

    def test_env_override(self, monkeypatch):
        monkeypatch.setenv("EMOSCOPE_MODEL_MODE", "transformers")
        monkeypatch.setenv("EMOSCOPE_MAX_BATCH_ROWS", "7")
        monkeypatch.setenv("EMOSCOPE_URGENT_EMOTION_THRESHOLD", "0.8")
        settings = Settings(_env_file=None)
        assert settings.model_mode == "transformers"
        assert settings.max_batch_rows == 7
        assert settings.urgent_emotion_threshold == 0.8

    @pytest.mark.parametrize("value", [-0.01, 1.01])
    def test_invalid_emotion_threshold(self, value):
        with pytest.raises(ValidationError):
            Settings(urgent_emotion_threshold=value)

    @pytest.mark.parametrize("value", [-0.01, 1.01])
    def test_invalid_sentiment_threshold(self, value):
        with pytest.raises(ValidationError):
            Settings(urgent_sentiment_threshold=value)

    @pytest.mark.parametrize("value", [0, -1, 10001])
    def test_invalid_max_text_length(self, value):
        with pytest.raises(ValidationError):
            Settings(max_text_length=value)

    @pytest.mark.parametrize("value", [0, -1, 5001])
    def test_invalid_max_batch_rows(self, value):
        with pytest.raises(ValidationError):
            Settings(max_batch_rows=value)

    @pytest.mark.parametrize("value", [0, -1, 3651])
    def test_invalid_retention(self, value):
        with pytest.raises(ValidationError):
            Settings(retention_days=value)

    def test_invalid_model_mode(self):
        with pytest.raises(ValidationError):
            Settings(model_mode="produccion")

    def test_empty_model_id(self):
        with pytest.raises(ValidationError):
            Settings(emotion_model_id="   ")

    def test_app_name_is_trimmed(self):
        assert Settings(app_name="  EmoScope  ").app_name == "EmoScope"

    def test_get_settings_is_cached(self, monkeypatch):
        clear_settings_cache()
        monkeypatch.setenv("EMOSCOPE_APP_NAME", "CacheTest")
        first = get_settings()
        second = get_settings()
        assert first is second
        assert first.app_name == "CacheTest"
        clear_settings_cache()

    def test_clear_settings_cache(self, monkeypatch):
        clear_settings_cache()
        monkeypatch.setenv("EMOSCOPE_APP_NAME", "Uno")
        assert get_settings().app_name == "Uno"
        clear_settings_cache()
        monkeypatch.setenv("EMOSCOPE_APP_NAME", "Dos")
        assert get_settings().app_name == "Dos"
        clear_settings_cache()
