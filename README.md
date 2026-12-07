<div align="center">

# EmoScope

**El termómetro emocional de tus clientes.**

Clasifica sentimiento y emoción de comentarios en español y prioriza las quejas
que necesitan atención humana primero.

[![Python 3.13+](https://img.shields.io/badge/python-3.13%2B-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![uv](https://img.shields.io/badge/managed%20with-uv-de5fe9.svg)](https://github.com/astral-sh/uv)
[![Ruff](https://img.shields.io/badge/lint-Ruff-d7ff64.svg)](https://github.com/astral-sh/ruff)
[![Tests](https://img.shields.io/badge/tests-299-brightgreen.svg)](./tests)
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
- **Historial y estadísticas:** SQLite local y vista agregada por emoción y sentimiento.
- **Lote CSV:** hasta 500 filas con validación, mensajes claros y enmascarado de PII.

La interfaz es **mobile-first**, server-side con Jinja2, sin JavaScript obligatorio.
El sistema **prioriza, no responde ni sanciona**: la decisión final es humana.

> ⚠️ **Licencia de los modelos.** El código de este repositorio es MIT, pero los pesos
> de `pysentimiento/robertuito-*` se distribuyen para **uso académico, de investigación
> y no comercial** (entrenados con TASS 2020). No despliegues EmoScope en producción
> comercial sin autorización. Detalle en [`docs/MODEL_CARD.md`](./docs/MODEL_CARD.md).

## Estado

| Área | Estado |
|---|---|
| Repositorio estándar (`uv`, Ruff, ty, pre-commit, CI) | ✅ |
| Dominio, urgencia, privacidad, CSV, SQLite | ✅ |
| API JSON + UI mobile-first | ✅ |
| Suite de pruebas (200+ requeridas) | ✅ |
| Model Card, licencia, cronograma, backlog y Kanban | ✅ |
| Documento técnico M2 en PDF | ✅ |
| Docker / Compose | ✅ |
| Publicación en GitHub | ⏳ pendiente de autorización |

## Stack

| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.13 |
| Entorno y dependencias | [`uv`](https://docs.astral.sh/uv/) + `uv.lock` |
| Web | FastAPI + Jinja2 + Uvicorn |
| UI | HTML/CSS mobile-first, modo claro/oscuro |
| Inferencia | `pysentimiento`/RoBERTuito (extra `ml`) o léxico determinista `demo` |
| Persistencia | SQLite con repositorio intercambiable |
| Calidad | Ruff, ty, pytest, pre-commit, GitHub Actions |
| Contenedores | Docker multi-stage + docker-compose |

## Inicio rápido

Requisitos: Python 3.13+, [uv](https://docs.astral.sh/uv/getting-started/installation/) y Git.

```bash
git clone git@github.com:javier-henao/emoscope.git
cd emoscope

uv sync
make dev          # instala hooks de pre-commit
make run          # http://127.0.0.1:8000
```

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
docker compose up --build
# http://127.0.0.1:8000/health
```

El volumen `emoscope-data` conserva el historial SQLite entre reinicios.

## API

| Método | Ruta | Uso |
|---|---|---|
| `GET` | `/` | Formulario y tablero mobile-first |
| `POST` | `/analyze` | Analizar un comentario (HTML) |
| `POST` | `/batch` | Analizar CSV `id,text` (HTML) |
| `GET` | `/health` | Estado, modo y modelos |
| `POST` | `/api/analyze` | Análisis JSON |
| `POST` | `/api/batch` | Lote CSV JSON |
| `GET` | `/api/stats` | Totales por emoción/sentimiento |
| `GET` | `/api/analyses?limit=20` | Historial reciente (1-100) |

```bash
curl -s http://127.0.0.1:8000/api/analyze \
  -H 'Content-Type: application/json' \
  -d '{"text":"Pésimo servicio, llevo 40 minutos esperando"}'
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

## Calidad

```bash
make check     # Ruff + formato + ty + pytest
make test      # solo pruebas
make pdf       # regenera el documento técnico M2 en PDF
make docx      # regenera el documento técnico M2 en Word
make uao-cover # regenera la portada institucional UAO
make build     # sdist + wheel
```

- **299 pruebas** organizadas por módulo (dominio, configuración, Model Card,
  urgencia, privacidad, CSV, inferencia, repositorio, servicio, API, web y docs).
- `filterwarnings = ["error"]`: una advertencia rompe la suite.
- CI ejecuta pre-commit, `ty check` y `pytest` en cada push/PR.
- Datos de prueba sintéticos; nunca comentarios reales en Git.

## Estructura

```text
EmoScope/
├── src/emoscope/          # api, service, inference, urgent, privacy, csv, repository
├── templates/             # base.html + index.html (Jinja2)
├── static/app.css         # mobile-first, dark mode, focus-visible
├── tests/                 # 299 pruebas AAA
├── docs/                  # Model Card, cronograma, backlog, Kanban, PDF M2
├── scripts/               # generación de figuras y PDF
├── Dockerfile             # imagen no-root con healthcheck
├── docker-compose.yml     # app + volumen SQLite
├── CONSTITUTION.md        # verdad central del proyecto
└── Makefile               # install, run, check, pdf
```

## Documentación

| Documento | Contenido |
|---|---|
| [`docs/M2_EmoScope_Documento_Tecnico.pdf`](./docs/M2_EmoScope_Documento_Tecnico.pdf) | Entrega M2: 7 capítulos, Gantt/CPM, riesgos y referencias |
| [`docs/M2_EmoScope_Documento_Tecnico.docx`](./docs/M2_EmoScope_Documento_Tecnico.docx) | Misma entrega en Word, con portada institucional UAO, índice y estilos editables |
| [`docs/MODEL_CARD.md`](./docs/MODEL_CARD.md) | Modelos, métricas, licencia, sesgos y hardware |
| [`docs/CRONOGRAMA.md`](./docs/CRONOGRAMA.md) | Sprints, Gantt y ruta crítica |
| [`docs/BACKLOG_12_TICKETS.md`](./docs/BACKLOG_12_TICKETS.md) | 12 tickets, AC, Fibonacci/horas y trazabilidad |
| [`docs/KANBAN.csv`](./docs/KANBAN.csv) | Tablero importable |
| [`docs/BENCHMARK.md`](./docs/BENCHMARK.md) | Protocolo de latencia y lote |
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

Código bajo [MIT](./LICENSE). Los pesos de los modelos **no** son MIT: su uso es
académico, de investigación y no comercial. Ver [`docs/MODEL_CARD.md`](./docs/MODEL_CARD.md).
