<div align="center">

# EmoScope

**El termómetro emocional de tus clientes.**

Clasifica sentimiento y emoción de comentarios en español y prioriza las quejas
que necesitan atención humana primero.

[![Python 3.13+](https://img.shields.io/badge/python-3.13%2B-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![uv](https://img.shields.io/badge/managed%20with-uv-de5fe9.svg)](https://github.com/astral-sh/uv)
[![Ruff](https://img.shields.io/badge/lint-Ruff-d7ff64.svg)](https://github.com/astral-sh/ruff)
[![Tests](https://img.shields.io/badge/tests-746-brightgreen.svg)](./tests)
[![License: MIT](https://img.shields.io/badge/code%20license-MIT-yellow.svg)](./LICENSE)
[![Model use: academic](https://img.shields.io/badge/model%20use-academic%20%2F%20non--commercial-A63A17.svg)](./docs/MODEL_CARD.md)

</div>

---

## Qué hace

EmoScope recibe un comentario de cliente y devuelve:

- **Sentimiento:** `POS`, `NEU` o `NEG`, con su probabilidad.
- **Emoción:** enojo, asco, miedo, alegría, tristeza, sorpresa u «otra».
- **Urgencia:** regla explícita que marca quejas de enojo o sentimiento negativo
  con alta confianza para revisarlas primero, junto con el motivo.
- **Historial y estadísticas:** SQLite local, revisión pendiente/revisada con filtros,
  contador de urgentes pendientes, vista agregada por emoción y sentimiento y
  borrado total confirmado desde la UI (POST + token CSRF).
- **Exportación CSV:** todo el historial, solo con texto enmascarado, UTF-8 con BOM
  para Excel y celdas neutralizadas contra fórmulas (`=`, `+`, `-`, `@`, tabulador
  o retorno).
- **Lotes:** CSV `id,text` o comentarios pegados (uno por línea), hasta 500 por lote,
  con validación, mensajes claros y enmascarado de PII (correos, teléfonos,
  nombres, direcciones y cédulas).
- **Tema claro, oscuro o del sistema:** selector accesible en la cabecera,
  persistencia entre sesiones en `localStorage` y respaldo en
  `prefers-color-scheme`, sin destello al cargar.
- **Paginación real:** el historial se navega de 12 en 12 con filtros y orden
  persistentes; analizar redirige al detalle y los lotes al historial.
- **Radar de Relación (`/relacionamiento`):** capa estratégica para el jefe de
  experiencia: **proxy de recomendación** estimado desde el texto (promotores,
  pasivos y detractores), cuatro segmentos con su jugada de relacionamiento,
  ciclo cerrado de detractores, palabras que generan dolor o lealtad, tendencia
  diaria, simulador de valor en riesgo y vista para imprimir. Incluye filtro de
  periodo (7/30/90 días contra la ventana anterior), alerta de pico de
  detractores con escalamiento por informe interno y carga de encuestas NPS
  (`id,text,nps`) para comparar la nota real con el proxy y detectar riesgo
  oculto (buena nota, palabras de detractor). El proxy no es un NPS oficial y su
  intervalo es referencial. La encuesta usa la tabla lateral `nps_scores`; no
  modifica `analyses`.
- **Email transaccional con Resend:** informe interno o respuesta al cliente,
  siempre manual, con consentimiento, CSRF, rate limit e idempotencia. No se
  guarda el correo crudo ni el cuerpo; solo metadatos enmascarados.

La interfaz es **mobile-first**, server-side con Jinja2 y tipografía Atkinson
Hyperlegible; analizar y revisar no exige JavaScript, y el selector de tema usa
un único script local. Las páginas están separadas: inicio, analizar, historial,
detalle, email, experimentos y modelo. El sistema **prioriza, no responde ni
sanciona**: la decisión final es humana.

Las respuestas incluyen CSP, `X-Frame-Options`, `Referrer-Policy` y
`Cache-Control: no-store` en HTML/API; los formularios de UI validan `Origin` y
las acciones destructivas usan token CSRF.

> ⚠️ **Licencia de los modelos.** El código de este repositorio es MIT, pero los pesos
> de `pysentimiento/robertuito-*` se distribuyen para **uso académico, de investigación
> y no comercial** (entrenados con TASS 2020). No despliegues EmoScope en producción
> comercial sin autorización. Detalle en [`docs/MODEL_CARD.md`](./docs/MODEL_CARD.md).

## Estado

| Área | Estado |
|---|---|
| Repositorio estándar (`uv`, Ruff, ty, pre-commit, CI) | ✅ |
| Dominio, urgencia, privacidad, CSV, SQLite | ✅ |
| Contrato OpenAPI v1 + API JSON | ✅ |
| UI mobile-first (Jinja) + cliente Streamlit | ✅ |
| Suite de pruebas (200+ requeridas) | ✅ |
| Auditoría (`make audit`) y Spec Kit | ✅ |
| MLflow: 3 runs, comparación y Model Registry | ✅ |
| Model Card, licencia, cronograma, backlog y Kanban | ✅ |
| Documento técnico M2 en PDF | ✅ |
| Docker / Compose | ✅ |
| Publicación en GitHub | ✅ repositorio privado con PRs y CI |

## Stack

| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.13 |
| Entorno y dependencias | [`uv`](https://docs.astral.sh/uv/) + `uv.lock` |
| Web | FastAPI + Jinja2 + Uvicorn (contrato v1) |
| UI | HTML/CSS mobile-first + Streamlit opcional (extra `frontend`) |
| Inferencia | `pysentimiento`/RoBERTuito (extra `ml`) o léxico determinista `demo` |
| Persistencia | SQLite con repositorio intercambiable |
| Calidad | Ruff, ty, pytest, pre-commit, GitHub Actions |
| Experimentación | MLflow 3.x (extra `experiments`) |
| Contenedores | Docker multi-stage + docker-compose |

## Inicio rápido

Requisitos: Python 3.13+, [uv](https://docs.astral.sh/uv/getting-started/installation/) y Git.

Repositorio privado: <https://github.com/javier-henao/emoscope>.

```bash
gh repo clone javier-henao/emoscope
cd emoscope

make dev          # uv sync --all-groups --extra frontend + hooks de pre-commit
make run          # API en http://127.0.0.1:8000
```

Para levantar **API, Streamlit y MLflow a la vez**:

```bash
make stack
# API:       http://127.0.0.1:8000
# Streamlit: http://127.0.0.1:8501
# MLflow:    http://127.0.0.1:5050
```

El comando comprueba los puertos, muestra los logs en `.run/` y detiene los tres
servicios con `Ctrl+C`. También puedes levantarlos por separado:

```bash
uv sync --extra frontend
make frontend     # Streamlit en http://127.0.0.1:8501
```

Streamlit comparte la navegación del producto: Inicio, Analizar, Historial,
Experimentos y Modelo apuntan a la UI Jinja de la API, y **Abrir MLflow** usa
`MLFLOW_TRACKING_URI`. La URL base sale de `EMOSCOPE_API_URL`. Si la API está
caída o hay timeout, muestra un aviso en español con el comando `make run`, sin
traceback ni pantalla en blanco; los estados sin análisis y sin experimentos
tienen mensajes explícitos. La UI solo consume HTTP.

El modo por defecto es `demo`: no descarga pesos, es determinista y sirve para
pruebas, CI y demos sin consumir RAM. Para usar los modelos reales:

```bash
uv sync --extra ml
EMOSCOPE_MODEL_MODE=transformers make run
```

La primera ejecución descarga ~870 MB de pesos y requiere ~2 GB de RAM. Los
modelos se cargan una sola vez por proceso; no se entrenan ni se ajustan.

### Docker

```bash
make docker-check   # build + run + smoke test de /health

docker compose up --build
# http://127.0.0.1:8000/health
```

`make docker-check` usa el puerto `8001` para no chocar con la API local y
elimina el contenedor al terminar. El volumen `emoscope-data` conserva el
historial SQLite entre reinicios.

### Email

El envío con Resend está desactivado por defecto. Para habilitarlo:

```bash
cp .env.example .env
# Edita .env y coloca EMOSCOPE_RESEND_API_KEY y EMOSCOPE_EMAIL_ENABLED=true
make email-check   # verifica cuenta y dominio sin enviar correos
make run
```

El dominio `javierhenao.com` debe estar verificado en Resend. La API key va
**solo en `.env`**, nunca en `.env.example`; `tests/test_secrets.py` lo verifica.
Guía completa en [`docs/EMAIL.md`](./docs/EMAIL.md).

## API

La fuente es [`docs/CONTRATO_API.md`](./docs/CONTRATO_API.md) y
[`docs/openapi.json`](./docs/openapi.json). Swagger está en `/docs`.

| Método | Ruta | Uso |
|---|---|---|
| `GET` | `/` | Resumen, métricas y accesos rápidos |
| `GET` | `/analizar` | Formularios de comentario, CSV y pegado |
| `GET` | `/historial` | Historial paginado con filtros |
| `GET` | `/analisis/{id}` | Detalle del análisis y revisión |
| `GET` | `/analisis/{id}/email` | Informe interno o respuesta al cliente |
| `GET` | `/experimentos` | Runs MLflow y candidato |
| `GET` | `/modelo` | Model Card, licencia y límites |
| `POST` | `/analyze` | Analizar un comentario (HTML, redirige al detalle) |
| `POST` | `/batch` | Analizar CSV `id,text` (HTML, redirige al historial) |
| `POST` | `/paste` | Analizar comentarios pegados, uno por línea (HTML) |
| `GET` | `/history/export.csv` | Descargar todo el historial en CSV (BOM UTF-8, sin fórmulas) |
| `GET` | `/history/clear/confirm` | Confirmar borrado del historial (HTML) |
| `POST` | `/history/clear` | Borrar todo el historial con token CSRF (HTML) |
| `POST` | `/history/review` | Marcar/desmarcar un análisis como revisado (HTML, CSRF) |
| `POST` | `/api/v1/predict` | Predicción individual (contrato v1) |
| `POST` | `/predict` | Alias de predicción |
| `POST` | `/api/v1/predict/batch` | Lote CSV (contrato v1) |
| `GET` | `/api/v1/health` | Estado, versión y modelo cargado |
| `GET` | `/api/v1/stats` | Totales por emoción/sentimiento |
| `GET` | `/api/v1/analyses?limit=20` | Historial reciente (1-100) |
| `GET` | `/api/v1/experiments` | Evidencia de runs MLflow |
| `GET` | `/docs` | Swagger UI |
| — | `/api/analyze`, `/api/batch`, `/health`, `/api/stats`, `/api/analyses` | Alias legados (deprecados) |

```bash
curl -s http://127.0.0.1:8000/api/v1/predict \
  -H 'Content-Type: application/json' \
  -d '{"text":"Pésimo servicio, llevo 40 minutos esperando","id":"ticket-1"}'
```

```json
{
  "id": "…",
  "sentiment": "NEG",
  "emotion": "anger",
  "urgent": true,
  "urgency_reason": "Enojo y sentimiento negativo con alta confianza.",
  "model_version": "demo-lexicon-0.1"
}
```

## Experimentos MLflow

```bash
make mlflow       # UI en http://127.0.0.1:5050
make experiments  # 3 runs + Model Registry
```

El experimento `emoscope-urgency-v1` compara tres umbrales sobre una muestra
sintética de 60 comentarios. El candidato `sensible-055` queda en el alias
`candidate` con recall urgente 0,824; **no se promueve a producción** porque no
alcanza el objetivo 0,85. La página `/experimentos` incluye **Abrir MLflow** y
**Ver run** para volver a la evidencia original en `MLFLOW_TRACKING_URI`.
Detalle y limitaciones en [`docs/MLFLOW.md`](./docs/MLFLOW.md).

## Calidad

```bash
make check     # Ruff + formato + ty + pytest
make audit     # estructura + contrato + 200+ pruebas
make contract  # regenera docs/openapi.json
make email-check # diagnóstico de Resend sin enviar
make mlflow    # MLflow UI en http://127.0.0.1:5050
make experiments # 3 runs comparables + Model Registry
make test      # solo pruebas
make test-cov  # pruebas con cobertura y umbral del 90 %
make frontend  # Streamlit en 8501
make pdf       # regenera el documento técnico M2 en PDF
make docx      # regenera el documento técnico M2 en Word
make uao-cover # regenera la portada institucional UAO
make build     # sdist + wheel
```

- **746 pruebas** organizadas por módulo (dominio, configuración, Model Card,
  urgencia, privacidad, CSV, inferencia, repositorio, servicio, API, contrato, web y docs).
- `filterwarnings = ["error"]`: una advertencia rompe la suite.
- CI ejecuta pre-commit, `ty check` y `pytest` en cada push/PR.
- Datos de prueba sintéticos; nunca comentarios reales en Git.

## Estructura

```text
EmoScope/
├── src/emoscope/          # dominio, service, emailer, api/ (contrato y UI)
├── frontend/              # Streamlit que consume solo HTTP
├── templates/             # páginas separadas + parciales de UI
├── static/                # CSS, tema claro/oscuro, Atkinson y fuentes locales
├── tests/                 # 746 pruebas AAA
├── specs/                 # especificación Spec Kit de la feature
├── docs/                  # Model Card, cronograma, contrato, auditoría, MLflow, PDF/Word M2
├── data/evaluation/       # muestra sintética etiquetada (60 filas)
├── docs/experiments/      # comparación de runs, matrices y candidato
├── scripts/               # figuras, OpenAPI, auditoría y documentos
├── .gga                   # reglas de Guardian Angel
├── .engram/               # identidad local del proyecto para Engram
├── Dockerfile             # imagen no-root con healthcheck
├── docker-compose.yml     # app + volumen SQLite
├── CONSTITUTION.md        # verdad central del proyecto
└── Makefile               # install, run, check, audit, contract, pdf
```

## Documentación

| Documento | Contenido |
|---|---|
| [`docs/M2_EmoScope_Documento_Tecnico.pdf`](./docs/M2_EmoScope_Documento_Tecnico.pdf) | Entrega M2: 7 capítulos, Gantt/CPM, riesgos y referencias |
| [`docs/M2_EmoScope_Documento_Tecnico.docx`](./docs/M2_EmoScope_Documento_Tecnico.docx) | Misma entrega en Word, con portada institucional UAO, índice y estilos editables |
| [`docs/MODEL_CARD.md`](./docs/MODEL_CARD.md) | Modelos, métricas, licencia, sesgos y hardware |
| [`docs/MLFLOW.md`](./docs/MLFLOW.md) | Instalación, 3 runs, subgrupos y Model Registry |
| [`docs/experiments/comparison.md`](./docs/experiments/comparison.md) | Comparación y candidato justificado |
| [`docs/CRONOGRAMA.md`](./docs/CRONOGRAMA.md) | Sprints, Gantt y ruta crítica |
| [`docs/BACKLOG_12_TICKETS.md`](./docs/BACKLOG_12_TICKETS.md) | 12 tickets, AC, Fibonacci/horas y trazabilidad |
| [`docs/KANBAN.csv`](./docs/KANBAN.csv) | Tablero importable |
| [`docs/BENCHMARK.md`](./docs/BENCHMARK.md) | Protocolo de latencia y lote |
| [`RUNBOOK.md`](./RUNBOOK.md) | Despliegue en Droplet, CI/CD, logs, health check y rollback |
| [`MODEL_CARD.md`](./MODEL_CARD.md) | Model Card en la raíz (copia canónica de `docs/MODEL_CARD.md`) |
| [`docs/COMANDOS.md`](./docs/COMANDOS.md) | Comandos vivos para todo el proyecto |
| [`docs/EMAIL.md`](./docs/EMAIL.md) | Resend, DNS, privacidad y diagnóstico de email |
| [`docs/TRABAJO_EN_EQUIPO.md`](./docs/TRABAJO_EN_EQUIPO.md) | Acceso, ramas, PRs, revisión y nuevas implementaciones |
| [`docs/REPASO_SUSTENTACION.md`](./docs/REPASO_SUSTENTACION.md) | Guía de repaso: arquitectura, servicios, demo, preguntas y respuestas |
| [`docs/INFORME_FINAL_EMOSCOPE.docx`](./docs/INFORME_FINAL_EMOSCOPE.docx) | Informe final en Word con branding UAO, capturas y anexos |
| [`docs/CONTRATO_API.md`](./docs/CONTRATO_API.md) | Contrato HTTP v1, errores y ejemplos |
| [`docs/openapi.json`](./docs/openapi.json) | Esquema OpenAPI generado |
| [`docs/AUDITORIA.md`](./docs/AUDITORIA.md) | Auditoría del estándar, contrato y UI |
| [`docs/AUDITORIA_FORENSE.md`](./docs/AUDITORIA_FORENSE.md) | Seguridad, trazabilidad, evidencia y correcciones |
| [`docs/MCP.md`](./docs/MCP.md) | MCP usados y política de solo lectura |
| [`docs/HERRAMIENTAS.md`](./docs/HERRAMIENTAS.md) | Engram, Spec Kit, GGA y Gentle-AI |
| [`specs/001-api-contract-frontend/spec.md`](./specs/001-api-contract-frontend/spec.md) | Especificación de la interfaz y el contrato |
| [`specs/002-radar-relacion/spec.md`](./specs/002-radar-relacion/spec.md) | Especificación del Radar de Relación |
| [`docs/experiments/nps-proxy/`](./docs/experiments/nps-proxy/) | Evidencia y límites del proxy de recomendación |
| [`CONSTITUTION.md`](./CONSTITUTION.md) | Decisiones, convenciones y gobernanza |

El Word y el PDF usan la **portada institucional UAO** (logo, paleta vino/rojo y crema)
y el cuerpo en Arial 11 pt con interlineado 1,5 y referencias APA 7.

## Equipo

| Rol Scrum | Persona | Responsabilidad |
|---|---|---|
| Product Owner / Tech Lead | Javier Henao | Alcance, arquitectura, API, CI, PDF |
| Scrum Master / UX | Daniela Olave | Proceso, UI mobile-first, Kanban, documento |
| ML / Data | Jorge Gutiérrez | Model Card, inferencia, urgencia, benchmark |

Curso: *Desarrollo de Proyectos de Inteligencia Artificial* · Módulo 2 · UAO, 2026.

## Licencia

Código bajo [MIT](./LICENSE) © 2026 **Daniela Olave Alarcón**, **Jorge Enrique Gutiérrez Ramírez** y **Javier Henao Hernández**. Los pesos de los modelos **no** son MIT: su uso es académico, de investigación y no comercial. Ver [`docs/MODEL_CARD.md`](./docs/MODEL_CARD.md).
