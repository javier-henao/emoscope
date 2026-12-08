"""API pública de EmoScope."""

from __future__ import annotations

import atexit

from emoscope.api.app import APP_VERSION, CONTRACT_VERSION, app, create_app

atexit.register(app.state.repository.close)

__all__ = ["APP_VERSION", "CONTRACT_VERSION", "app", "create_app"]
