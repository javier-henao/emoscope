from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestTemplates:
    def test_base_has_language_and_viewport(self):
        text = (ROOT / "templates" / "base.html").read_text(encoding="utf-8")
        assert '<html lang="es">' in text
        assert 'name="viewport"' in text
        assert "width=device-width" in text

    def test_base_has_skip_link_and_color_scheme(self):
        text = (ROOT / "templates" / "base.html").read_text(encoding="utf-8")
        assert "Saltar al contenido" in text
        assert 'name="color-scheme"' in text

    def test_base_links_stylesheet(self):
        text = (ROOT / "templates" / "base.html").read_text(encoding="utf-8")
        assert "/static/app.css" in text

    def test_index_has_accessible_form(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert '<label for="text">' in text
        assert 'id="text"' in text
        assert 'name="text"' in text
        assert 'maxlength="2000"' in text

    def test_index_has_batch_form(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert 'enctype="multipart/form-data"' in text
        assert "id,text" in text
        assert 'type="file"' in text

    def test_index_shows_license(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert "Modelo y licencia" in text
        assert "license_notice" in text

    def test_index_has_result_and_batch_sections(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert "result" in text
        assert "Lote procesado" in text

    def test_css_is_mobile_first(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert "@media (min-width: 48em)" in text
        assert "clamp(" in text
        assert "overflow-x: clip" in text

    def test_css_has_focus_visible(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert ":focus-visible" in text

    def test_css_does_not_use_font_size_px(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert not re.search(r"font-size:\s*\d+px", text)

    def test_css_has_dark_mode(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert "prefers-color-scheme: dark" in text
