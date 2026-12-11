from __future__ import annotations

import re
from pathlib import Path

from emoscope.api.routes import chart_context
from emoscope.repository import RepositoryStats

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

    def test_index_has_triage_title_and_counters(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert "Qué revisar primero" in text
        assert "stats.urgent" in text
        assert "stats.total" in text
        assert "Urgentes" in text
        assert "Analizados" in text

    def test_index_has_queue_filters(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert 'id="filter-todos"' in text
        assert 'id="filter-urgentes"' in text
        assert 'id="filter-negativos"' in text
        assert "Todos" in text
        assert "Urgentes" in text
        assert "Negativos" in text

    def test_index_queue_uses_real_history_sorted_by_urgency(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert "recent|sort(attribute='urgent', reverse=True)" in text
        assert "item.text" in text
        assert "item.urgency_reason" in text
        assert "item.sentiment_label" in text
        assert "item.emotion_label" in text
        assert "item.sentiment_percent" in text
        assert "item.emotion_percent" in text
        assert "data-urgent=" in text
        assert "data-sentiment=" in text

    def test_index_has_history_charts_with_text_legends(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert "Distribución del historial" in text
        assert "chart__donut" in text
        assert "sentiment-bar" in text
        assert "chart-legend" in text
        assert "Aún no hay datos" in text
        assert "Urgentes" in text
        assert "No urgentes" in text
        assert "segment.label" in text

    def test_index_charts_use_svg_and_css_not_libraries(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert "<svg" in text
        assert 'pathLength="100"' in text
        assert "sentiment-bar__segment" in text

    def test_templates_use_external_theme_script_only(self):
        index = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        base = (ROOT / "templates" / "base.html").read_text(encoding="utf-8")
        assert "<script>" not in index
        assert "<script>" not in base
        assert '<script src="/static/theme.js"></script>' in base

    def test_base_has_accessible_theme_selector(self):
        text = (ROOT / "templates" / "base.html").read_text(encoding="utf-8")
        assert 'for="theme-select"' in text
        assert 'id="theme-select"' in text
        assert 'aria-label="Tema de la interfaz"' in text
        assert '<option value="system">Sistema</option>' in text
        assert '<option value="light">Claro</option>' in text
        assert '<option value="dark">Oscuro</option>' in text

    def test_theme_script_persists_and_respects_system(self):
        script = (ROOT / "static" / "theme.js").read_text(encoding="utf-8")
        assert "emoscope-theme" in script
        assert "localStorage" in script
        assert "prefers-color-scheme: dark" in script
        assert "data" in script

    def test_css_bundles_atkinson_and_light_dark_tokens(self):
        css = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert "Atkinson Hyperlegible" in css
        assert "font-weight: 400" in css
        assert "font-weight: 700" in css
        assert "light-dark(" in css
        assert 'data-theme="dark"' in css
        assert "prefers-reduced-motion: reduce" in css

    def test_index_has_clear_history_action_by_the_queue(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert "Borrar todo" in text
        assert "Borrar revisados" in text
        assert 'href="/history/clear/confirm?scope=all"' in text
        assert 'href="/history/clear/confirm?scope=reviewed"' in text
        assert "queue-panel__actions" in text
        assert "queue-panel__danger" in text

    def test_confirm_clear_uses_post_and_cancel(self):
        text = (ROOT / "templates" / "confirm_clear.html").read_text(encoding="utf-8")
        assert 'method="post"' in text
        assert 'action="/history/clear"' in text
        assert 'name="{{ csrf_field }}"' in text
        assert 'value="{{ csrf_token }}"' in text
        assert 'name="scope" value="all"' in text
        assert 'name="scope" value="reviewed"' in text
        assert "Cancelar" in text
        assert "exportar los revisados a CSV" in text
        assert "exportar todo el historial a CSV" in text
        assert "Cancelar" in text
        assert "<script" not in text

    def test_index_has_batch_form(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert 'enctype="multipart/form-data"' in text
        assert "id,text" in text
        assert 'type="file"' in text

    def test_index_has_review_controls_and_pending_counter(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert 'action="/history/review"' in text
        assert 'name="analysis_id"' in text
        assert 'name="reviewed"' in text
        assert "Marcar revisado" in text
        assert "Deshacer revisado" in text
        assert 'id="filter-pendientes"' in text
        assert 'id="filter-revisados"' in text
        assert "Pendientes" in text
        assert "Revisados" in text
        assert "data-reviewed=" in text
        assert 'value="{{ csrf_token }}"' in text
        assert "pending_stats.urgent" in text
        assert "data-pending-urgent=" in text

    def test_index_has_export_control_and_empty_state(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert 'action="/history/export.csv"' in text
        assert 'id="export-form"' in text
        assert 'name="filename"' in text
        assert 'form="export-form"' in text
        assert 'name="scope" value="filter"' in text
        assert 'name="scope" value="all"' in text
        assert "Exportar filtro activo" in text
        assert "Exportar todo" in text
        assert "Se descargará" in text
        assert "Aún no hay datos para exportar." in text

    def test_index_has_paste_comments_form(self):
        text = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        assert "Pegar varios comentarios" in text
        assert 'action="/paste"' in text
        assert 'name="comments"' in text
        assert 'id="comments"' in text
        assert "Un comentario por línea" in text
        assert "Máximo 500" in text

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

    def test_css_has_css_only_queue_filters(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert "#filter-urgentes:checked ~ .queue" in text
        assert "#filter-negativos:checked ~ .queue" in text
        assert 'data-urgent="true"' in text
        assert 'data-sentiment="NEG"' in text
        assert "queue-filter-input" in text

    def test_css_has_export_hint_and_form_styles(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert "#filter-urgentes:checked ~ .export-hint" in text
        assert ".export-hint__value" in text
        assert ".export-form" in text
        assert ".export-form__actions" in text

    def test_css_has_two_column_workspace(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert ".workspace { grid-template-columns:" in text
        assert "minmax(0, 1.05fr)" in text

    def test_css_does_not_use_font_size_px(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert not re.search(r"font-size:\s*\d+px", text)

    def test_css_has_explicit_and_system_dark_mode(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert "light-dark(" in text
        assert ':root[data-theme="dark"]' in text
        assert "color-scheme: light dark" in text

    def test_css_has_reviewed_filters_and_styles(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert "#filter-pendientes:checked ~ .queue" in text
        assert "#filter-revisados:checked ~ .queue" in text
        assert 'data-reviewed="true"' in text
        assert 'data-reviewed="false"' in text
        assert ".badge--reviewed" in text
        assert ".queue__review" in text

    def test_css_has_chart_styles_and_responsive_grid(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert ".charts__grid" in text
        assert ".chart__donut" in text
        assert ".sentiment-bar" in text
        assert ".chart-swatch" in text
        assert ".charts__grid { grid-template-columns:" in text


class TestChartContext:
    def test_empty_history_has_no_data(self):
        stats = RepositoryStats(total=0, urgent=0, by_emotion={}, by_sentiment={})

        charts = chart_context(stats)

        assert charts["has_data"] is False
        assert charts["total"] == 0
        assert all(segment["count"] == 0 for segment in charts["sentiment"])

    def test_urgent_and_normal_percentages(self):
        stats = RepositoryStats(
            total=4,
            urgent=1,
            by_emotion={"anger": 1},
            by_sentiment={"POS": 3, "NEG": 1},
        )

        charts = chart_context(stats)

        assert charts["has_data"] is True
        assert charts["urgent"] == {"count": 1, "percent": 25.0}
        assert charts["normal"] == {"count": 3, "percent": 75.0}

    def test_sentiment_percentages_sum_exactly_one_hundred(self):
        stats = RepositoryStats(
            total=96,
            urgent=0,
            by_emotion={},
            by_sentiment={"POS": 28, "NEU": 40, "NEG": 28},
        )

        charts = chart_context(stats)
        percentages = [segment["percent"] for segment in charts["sentiment"]]

        assert percentages == [29.2, 41.6, 29.2]
        assert round(sum(percentages), 1) == 100.0

    def test_sentiment_order_labels_and_missing_keys(self):
        stats = RepositoryStats(total=2, urgent=0, by_emotion={}, by_sentiment={"NEG": 2})

        charts = chart_context(stats)

        assert [segment["key"] for segment in charts["sentiment"]] == ["POS", "NEU", "NEG"]
        assert [segment["label"] for segment in charts["sentiment"]] == [
            "Positivo",
            "Neutro",
            "Negativo",
        ]
        assert charts["sentiment"][0]["count"] == 0
        assert charts["sentiment"][2]["count"] == 2
        assert charts["sentiment"][2]["percent"] == 100.0
