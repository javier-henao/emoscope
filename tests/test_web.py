from __future__ import annotations

import re
from pathlib import Path

from emoscope.api.ui.common import chart_context
from emoscope.repository import RepositoryStats

ROOT = Path(__file__).resolve().parents[1]


def _template(name: str) -> str:
    return (ROOT / "templates" / name).read_text(encoding="utf-8")


class TestTemplates:
    def test_base_has_language_viewport_and_skip_link(self):
        text = _template("base.html")
        assert '<html lang="es">' in text
        assert 'name="viewport"' in text
        assert "width=device-width" in text
        assert "Saltar al contenido" in text
        assert 'name="color-scheme"' in text

    def test_base_skip_link_target_is_focusable(self):
        text = _template("base.html")
        assert 'href="#contenido"' in text
        assert 'id="contenido"' in text
        assert 'tabindex="-1"' in text

    def test_base_links_stylesheet_and_theme_script(self):
        text = _template("base.html")
        assert "/static/app.css" in text
        assert '<script src="/static/theme.js"></script>' in text
        assert "<script>" not in text

    def test_base_has_accessible_navigation_and_theme_selector(self):
        text = _template("base.html")
        assert 'aria-label="Navegación principal"' in text
        assert 'href="/historial"' in text
        assert 'href="/experimentos"' in text
        assert 'href="/modelo"' in text
        assert 'href="/docs"' in text
        assert ">API</a>" in text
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
        assert "dataset.theme" in script

    def test_dashboard_is_summary_only(self):
        text = _template("dashboard.html")
        assert "Qué revisar primero" in text
        assert "Urgentes pendientes" in text
        assert "Últimos analizados" in text
        assert "partials/charts.html" in text
        assert 'href="/analizar"' in text
        assert 'href="/historial?filtro=pendientes' in text
        assert 'name="text"' not in text

    def test_analyze_page_has_all_forms(self):
        text = _template("analyze.html")
        assert '<label for="text">' in text
        assert 'action="/analyze"' in text
        assert 'maxlength="2000"' in text
        assert 'enctype="multipart/form-data"' in text
        assert "id,text" in text
        assert 'action="/paste"' in text
        assert 'name="comments"' in text
        assert "Máximo 500" in text

    def test_history_has_filters_pagination_export_and_review(self):
        text = _template("history.html")
        assert 'aria-label="Filtrar historial"' in text
        assert 'href="/historial?filtro={{ key }}' in text
        assert "Pendientes" in text
        assert "Urgentes" in text
        assert "partials/pagination.html" in text
        assert 'action="/history/export.csv"' in text
        assert "Exportar filtro activo" in text
        assert "Exportar todo" in text
        assert "Aún no hay datos para exportar." in text
        assert 'href="/history/clear/confirm?scope=all"' in text
        assert "partials/analysis_item.html" in text
        assert "data-pending-urgent=" in text

    def test_analysis_item_has_review_and_detail_controls(self):
        text = _template("partials/analysis_item.html")
        assert 'action="/history/review"' in text
        assert 'name="analysis_id"' in text
        assert 'name="reviewed"' in text
        assert "Marcar revisado" in text
        assert "Deshacer revisado" in text
        assert "Ver detalle" in text
        assert "email_configured" in text
        assert "Responder" in text
        assert "data-reviewed=" in text
        assert 'value="{{ csrf_token }}"' in text

    def test_analysis_detail_has_review_and_email_actions(self):
        text = _template("analysis_detail.html")
        assert "Texto analizado" in text
        assert 'action="/history/review"' in text
        assert "Enviar informe interno" in text
        assert "Responder al cliente" in text
        assert "Envíos registrados" in text
        assert "email_configured" in text

    def test_email_compose_has_csrf_consent_and_warning(self):
        text = _template("email_compose.html")
        assert 'name="csrf_token"' in text
        assert 'name="send_id"' in text
        assert 'name="recipient"' in text
        assert 'name="consent"' in text
        assert "No se guarda esta dirección" in text
        assert "No se envían puntuaciones internas" in text
        assert "EMOSCOPE_RESEND_API_KEY" in text

    def test_experiments_and_model_pages(self):
        experiments = _template("experiments.html")
        model = _template("model.html")
        assert "Experimentos MLflow" in experiments
        assert "candidate" in experiments
        assert "Modelo y licencia" in model
        assert "No responde automáticamente" in model

    def test_tables_have_scoped_headers(self):
        detail = _template("analysis_detail.html")
        experiments = _template("experiments.html")
        model = _template("model.html")
        assert '<th scope="col">Fecha</th>' in detail
        assert '<th scope="col">Run</th>' in experiments
        assert '<th scope="col">Modelo</th>' in model

    def test_confirm_clear_uses_post_and_cancel(self):
        text = _template("confirm_clear.html")
        assert 'method="post"' in text
        assert 'action="/history/clear"' in text
        assert 'name="{{ csrf_field }}"' in text
        assert 'value="{{ csrf_token }}"' in text
        assert 'name="scope" value="all"' in text
        assert 'name="scope" value="reviewed"' in text
        assert "Cancelar" in text
        assert "exportar los revisados a CSV" in text
        assert "exportar todo el historial a CSV" in text
        assert "<script" not in text

    def test_partials_charts_and_pagination_are_accessible(self):
        charts = _template("partials/charts.html")
        pagination = _template("partials/pagination.html")
        flash = _template("partials/flash.html")
        assert "Distribución del historial" in charts
        assert "chart__donut" in charts
        assert "sentiment-bar" in charts
        assert "aria-label" in charts
        assert 'aria-label="Paginación del historial"' in pagination
        assert 'aria-current="page"' in pagination
        assert 'role="alert"' in flash
        assert 'role="status"' in flash

    def test_css_is_mobile_first(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert "@media (min-width: 48em)" in text
        assert "clamp(" in text
        assert "overflow-x: clip" in text

    def test_css_has_focus_visible_and_theme_tokens(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert ":focus-visible" in text
        assert "light-dark(" in text
        assert ':root[data-theme="dark"]' in text
        assert "color-scheme: light dark" in text
        assert "prefers-reduced-motion: reduce" in text

    def test_css_mobile_nav_wraps_without_hidden_overflow(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert "scrollbar-width: none" not in text
        assert ".topnav__tools { grid-column: 1 / -1; grid-row: 3; justify-self: end; }" in text

    def test_css_has_pagination_filters_and_detail_components(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert ".filter-link" in text
        assert ".pagination__current" in text
        assert ".history-toolbar" in text
        assert ".detail-grid" in text
        assert ".email-form" in text
        assert ".dashboard-grid" in text
        assert ".intake-grid" in text

    def test_css_does_not_use_font_size_px(self):
        text = (ROOT / "static" / "app.css").read_text(encoding="utf-8")
        assert not re.search(r"font-size:\s*\d+px", text)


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
