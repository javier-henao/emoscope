"""Cliente Streamlit de EmoScope.

La interfaz no importa el modelo: solo habla con el contrato HTTP de FastAPI.
Así se puede reiniciar la UI sin cargar pesos y el backend se prueba sin GUI.
"""

from __future__ import annotations

import html
import os
from typing import Any

import httpx
import streamlit as st

API_URL = os.getenv("EMOSCOPE_API_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = 20.0

st.set_page_config(
    page_title="EmoScope · mesa de triage",
    page_icon="◉",
    layout="wide",
    initial_sidebar_state="expanded",
)

CSS = """
<style>
:root {
  --paper: #f3eee4;
  --surface: #fbf7ef;
  --ink: #191512;
  --muted: #6c6258;
  --line: #d8cdbf;
  --brand: #6b1a2a;
  --accent: #b93a16;
  --soft: #e9dfd2;
}
.stApp { background: var(--paper); color: var(--ink); }
section[data-testid="stSidebar"] { background: #191512; }
section[data-testid="stSidebar"] * { color: #f3ebdf !important; }
h1, h2, h3 { font-family: "Iowan Old Style", "Palatino Linotype", Georgia, serif !important; letter-spacing: -0.025em; }
h1 { font-size: clamp(2.3rem, 5vw, 4.5rem) !important; line-height: 0.98 !important; max-width: 14ch; }
.es-kicker { color: var(--accent); font-size: .76rem; font-weight: 700; letter-spacing: .1em; margin-bottom: .5rem; }
.es-lead { color: var(--muted); font-size: 1.08rem; max-width: 58ch; }
.es-card { background: var(--surface); border-top: 3px solid var(--brand); padding: 1rem 1.1rem; margin: .5rem 0 1rem; }
.es-signal { background: var(--brand); color: #fff8ef; padding: 1.2rem; }
.es-signal strong { display: block; font-family: Georgia, serif; font-size: 2.8rem; line-height: .95; }
.es-signal span { font-size: .8rem; opacity: .85; }
.es-result { background: var(--surface); border-top: 3px solid var(--accent); padding: 1.1rem; }
.es-result h3 { margin: 0 0 .3rem; font-size: 1.4rem; }
.es-result .quote { font-family: Georgia, serif; font-size: 1.1rem; line-height: 1.4; }
.es-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .7rem; margin: .8rem 0; }
.es-grid div { border-top: 1px solid var(--line); padding-top: .35rem; }
.es-grid small { color: var(--muted); font-size: .7rem; display: block; }
.es-grid b { font-family: Georgia, serif; font-size: 1.15rem; }
.es-bar { height: .5rem; background: var(--soft); border: 1px solid var(--line); margin: .2rem 0 .7rem; }
.es-bar span { display: block; height: 100%; background: var(--accent); }
.es-note { color: var(--muted); font-size: .8rem; }
@media (max-width: 40rem) { .es-grid { grid-template-columns: 1fr; } }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def _error_message(exc: Exception) -> str:
    """Convierte errores HTTP/red en un mensaje para la persona."""
    if isinstance(exc, httpx.HTTPStatusError):
        try:
            payload = exc.response.json()
            if isinstance(payload, dict) and payload.get("detail"):
                return str(payload["detail"])
        except ValueError:
            pass
        return f"La API respondió {exc.response.status_code}."
    if isinstance(exc, httpx.RequestError):
        return "No puedo hablar con la API. Verifica que `make run` esté activo."
    return str(exc)


def api_get(path: str) -> Any:
    """GET JSON contra el contrato."""
    with httpx.Client(timeout=TIMEOUT) as client:
        response = client.get(f"{API_URL}{path}")
        response.raise_for_status()
        return response.json()


def api_predict(text: str, analysis_id: str | None = None) -> dict[str, Any]:
    """Envía una predicción individual."""
    payload: dict[str, Any] = {"text": text}
    if analysis_id:
        payload["id"] = analysis_id
    with httpx.Client(timeout=TIMEOUT) as client:
        response = client.post(f"{API_URL}/api/v1/predict", json=payload)
        response.raise_for_status()
        return response.json()


def api_batch(data: bytes, name: str) -> list[dict[str, Any]]:
    """Envía un lote CSV."""
    with httpx.Client(timeout=60.0) as client:
        response = client.post(
            f"{API_URL}/api/v1/predict/batch",
            files={"file": (name, data, "text/csv")},
        )
        response.raise_for_status()
        return response.json()


def api_history(limit: int = 8) -> list[dict[str, Any]]:
    """Recupera el historial reciente."""
    with httpx.Client(timeout=TIMEOUT) as client:
        response = client.get(f"{API_URL}/api/v1/analyses", params={"limit": limit})
        response.raise_for_status()
        return response.json()


def signal_card(total: int, urgent: int) -> None:
    """Dibuja el resumen de señal."""
    st.markdown(
        f"""
        <div class="es-signal">
          <div class="es-kicker" style="color:#ffd0bd;">Señal acumulada</div>
          <strong>{total}</strong><span>análisis registrados</span>
          <div style="height:.8rem"></div>
          <strong>{urgent}</strong><span>urgentes para revisar</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def result_card(result: dict[str, Any]) -> None:
    """Dibuja el resultado de una predicción."""
    priority = "Urgente" if result["urgent"] else "Normal"
    st.markdown(
        f"""
        <div class="es-result">
          <div class="es-kicker">Resultado</div>
          <p class="quote">“{html.escape(result["text"])}”</p>
          <div class="es-grid">
            <div><small>Sentimiento</small><b>{html.escape(result["sentiment_label"])}</b></div>
            <div><small>Emoción</small><b>{html.escape(result["emotion_label"])}</b></div>
            <div><small>Prioridad</small><b>{priority}</b></div>
          </div>
          <div>Sentimiento {result["sentiment_score"] * 100:.0f}%</div>
          <div class="es-bar"><span style="width:{result["sentiment_score"] * 100:.0f}%"></span></div>
          <div>Emoción {result["emotion_score"] * 100:.0f}%</div>
          <div class="es-bar"><span style="width:{result["emotion_score"] * 100:.0f}%"></span></div>
          <p class="es-note">{html.escape(result["urgency_reason"])}</p>
          <p class="es-note">Modelo: <code>{html.escape(result["model_version"])}</code></p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    """Punto de entrada de Streamlit."""
    try:
        health = api_get("/api/v1/health")
    except Exception as exc:
        health = None
        health_error = _error_message(exc)
    else:
        health_error = ""

    with st.sidebar:
        st.markdown("### EmoScope")
        st.caption("Mesa de triage para comentarios en español.")
        st.markdown(f"**API:** `{API_URL}`")
        if health:
            state = "en línea" if health["status"] == "ok" else "degradado"
            st.success(f"Servicio {state} · {health['model_mode']}")
        else:
            st.error("API no disponible")
            st.caption(health_error)
        st.markdown(f"[Abrir contrato /docs]({API_URL}/docs)")
        st.divider()
        st.caption("La UI solo consume HTTP. No carga pesos ni preprocesa texto.")

    if not health:
        st.error(health_error)
        st.stop()

    st.markdown(
        '<div class="es-kicker">Servicio de IA · comentarios en español</div>',
        unsafe_allow_html=True,
    )
    st.markdown("# Convierte comentarios en prioridades.")
    st.markdown(
        '<p class="es-lead">Sentimiento, emoción y una regla de urgencia explícita. '
        "La interfaz no sabe de modelos: habla con el contrato de FastAPI.</p>",
        unsafe_allow_html=True,
    )

    try:
        stats = api_get("/api/v1/stats")
    except Exception:
        stats = {"total": 0, "urgent": 0}

    left, right = st.columns([1.2, 0.8], gap="large")
    with left:
        with st.form("predict-form", clear_on_submit=False):
            text = st.text_area(
                "Comentario del cliente",
                height=170,
                max_chars=2000,
                placeholder="Ejemplo: Llevo 40 minutos en la fila y nadie atiende la caja.",
            )
            analysis_id = st.text_input("ID opcional", placeholder="ticket-1042")
            submitted = st.form_submit_button("Analizar comentario", use_container_width=True)
        if submitted:
            if not text.strip():
                st.error("Escribe un comentario antes de analizar.")
            else:
                try:
                    with st.spinner("Consultando la API…"):
                        st.session_state["result"] = api_predict(text, analysis_id or None)
                except Exception as exc:
                    st.error(_error_message(exc))

        with st.expander("Procesar un lote CSV"):
            upload = st.file_uploader("Archivo con columnas id,text", type=["csv"])
            if upload is not None and st.button("Procesar lote", use_container_width=True):
                try:
                    with st.spinner("Procesando lote…"):
                        batch = api_batch(upload.getvalue(), upload.name)
                    st.session_state["batch"] = batch
                    st.success(f"{len(batch)} comentarios procesados.")
                except Exception as exc:
                    st.error(_error_message(exc))

    with right:
        signal_card(stats.get("total", 0), stats.get("urgent", 0))
        if st.session_state.get("result"):
            result_card(st.session_state["result"])

    if st.session_state.get("batch"):
        st.subheader("Lote procesado")
        st.dataframe(
            [
                {
                    "ID": item["id"],
                    "Sentimiento": item["sentiment_label"],
                    "Emoción": item["emotion_label"],
                    "Urgente": "Sí" if item["urgent"] else "No",
                }
                for item in st.session_state["batch"]
            ],
            use_container_width=True,
            hide_index=True,
        )

    st.subheader("Últimos análisis")
    try:
        history = api_history()
    except Exception as exc:
        st.caption(_error_message(exc))
    else:
        if history:
            st.dataframe(
                [
                    {
                        "ID": item["id"],
                        "Comentario": item["text"],
                        "Sentimiento": item["sentiment_label"],
                        "Emoción": item["emotion_label"],
                        "Urgente": "Sí" if item["urgent"] else "No",
                    }
                    for item in history
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.caption("Todavía no hay análisis.")


if __name__ == "__main__":
    main()
