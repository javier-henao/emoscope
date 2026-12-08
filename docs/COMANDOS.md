# Comandos de EmoScope

**Documento vivo.** Reúne todos los comandos para instalar, ejecutar, probar,
documentar y desplegar el proyecto. Debe actualizarse **en el mismo commit** en
que cambie un target del `Makefile`, un script, un endpoint, un extra de
dependencias o una variable de entorno.

`make commands` y `make audit` verifican que este documento cubra todos los
targets, scripts, extras y rutas OpenAPI. Si falta algo, la auditoría falla.

## 1. Requisitos

- Python **3.13+** (`.python-version`).
- [`uv`](https://docs.astral.sh/uv/) para entornos y dependencias.
- Git.
- Docker opcional para la imagen y Compose.
- MLflow se instala con el extra `experiments`.
- Streamlit se instala con el extra `frontend`.
- En macOS, GGA requiere Bash 5 (`brew install bash`) para leer `.gga`.

## 2. Instalación y entornos

```bash
uv sync                         # entorno base (demo, tests, API)
make install                    # alias de uv sync
make dev                        # uv sync + hooks de pre-commit
uv sync --extra ml              # Transformers + pesos de inferencia
uv sync --extra frontend        # Streamlit + httpx
uv sync --extra experiments     # MLflow + pandas
uv sync --all-extras            # todos los extras
```

El modo por defecto es `demo`: no descarga pesos. El modo real:

```bash
uv sync --extra ml
EMOSCOPE_MODEL_MODE=transformers make run
```

## 3. Comandos rápidos (`make`)

| Comando | Para qué |
|---|---|
| `make help` | Lista todos los targets. |
| `make commands` | Verifica que este documento cubra targets, scripts, extras y endpoints. |
| `make install` | Sincroniza el entorno. |
| `make dev` | Entorno + hooks de pre-commit. |
| `make pre-commit-install` | Instala los hooks locales. |
| `make pre-commit` | Ejecuta todos los hooks sobre el repositorio. |
| `make lint` | Ruff lint. |
| `make format` | Ruff format. |
| `make format-check` | Verifica formato sin escribir. |
| `make typecheck` | `ty check`. |
| `make test` | pytest. |
| `make test-cov` | pytest con cobertura. |
| `make check` | lint + formato + tipos + pruebas. |
| `make audit` | auditoría del estándar + contrato + pruebas + comandos. |
| `make contract` | Regenera `docs/openapi.json`. |
| `make run` | API FastAPI en `:8000`. |
| `make frontend` | Streamlit en `:8501`. |
| `make mlflow` | MLflow UI en `:5050`. |
| `make experiments` | Ejecuta los 3 runs y actualiza `docs/experiments/`. |
| `make guardian` | GGA sobre archivos staged. |
| `make guardian-install` | Instala el hook de GGA. |
| `make engram` | Diagnóstico de Engram. |
| `make pdf` | Regenera el PDF M2. |
| `make docx` | Regenera el Word M2 (depende de `uao-cover`). |
| `make uao-cover` | Regenera la portada UAO. |
| `make build` | Construye sdist + wheel. |
| `make clean` | Limpia cachés y artefactos locales. |

## 4. API

```bash
make run
# equivalente:
uv run uvicorn emoscope.api:app --reload --host 127.0.0.1 --port 8000
# alternativa:
uv run python -m emoscope
```

Rutas del contrato:

```bash
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/api/v1/health
curl -s http://127.0.0.1:8000/api/v1/experiments

curl -s http://127.0.0.1:8000/api/v1/predict \
  -H 'Content-Type: application/json' \
  -d '{"text":"Pésimo servicio, estoy enojado","id":"ticket-1"}'

curl -s http://127.0.0.1:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{"text":"Excelente atención"}'

curl -s http://127.0.0.1:8000/api/analyze \
  -H 'Content-Type: application/json' \
  -d '{"text":"Excelente atención"}'

curl -s -F 'file=@data/evaluation/comments_labeled.csv' \
  http://127.0.0.1:8000/api/v1/predict/batch

curl -s -F 'file=@data/evaluation/comments_labeled.csv' \
  http://127.0.0.1:8000/api/batch

curl -s http://127.0.0.1:8000/api/v1/stats
curl -s http://127.0.0.1:8000/api/stats
curl -s 'http://127.0.0.1:8000/api/v1/analyses?limit=10'
curl -s 'http://127.0.0.1:8000/api/analyses?limit=10'
```

Swagger: <http://127.0.0.1:8000/docs>. El contrato legible está en
[`CONTRATO_API.md`](./CONTRATO_API.md).

## 5. UI

```bash
make run       # UI Jinja incluida en http://127.0.0.1:8000/
make frontend  # Streamlit en http://127.0.0.1:8501
```

Streamlit consume `EMOSCOPE_API_URL` (por defecto `http://127.0.0.1:8000`):

```bash
EMOSCOPE_API_URL=http://127.0.0.1:8000 make frontend
```

## 6. Pruebas y calidad

```bash
make test
make test-cov
make check
make audit
make pre-commit
uv run pytest tests/test_contract.py -q
uv run pytest --collect-only
```

`make audit` ejecuta `scripts/audit_repo.py` y
`scripts/check_commands_doc.py`. `make commands` ejecuta solo el segundo. La suite usa
`filterwarnings = ["error"]`.

## 7. Contrato OpenAPI

```bash
make contract
# scripts/export_openapi.py escribe docs/openapi.json
uv run python scripts/export_openapi.py
```

Si cambia un endpoint, un campo o un código de error, actualiza
`docs/CONTRATO_API.md`, `docs/COMANDOS.md` y ejecuta `make contract`.
La CI verifica que el JSON esté sincronizado.

## 8. MLflow

Terminal 1:

```bash
make mlflow
# MLFLOW_DISABLE_AGENT_HINT=1 uv run --extra experiments mlflow server \
#   --backend-store-uri sqlite:///mlruns/mlflow.db \
#   --artifacts-destination ./mlruns/artifacts \
#   --host 127.0.0.1 --port 5050
```

Terminal 2:

```bash
make experiments
# MLFLOW_TRACKING_URI=http://127.0.0.1:5050 \
#   uv run --extra experiments python scripts/run_experiments.py
```

UI: <http://127.0.0.1:5050>. El experimento es `emoscope-urgency-v1`; los
resultados versionados están en [`experiments/`](./experiments) y la guía en
[`MLFLOW.md`](./MLFLOW.md). `mlruns/` es local y no se versiona.

Cargar el candidato:

```bash
MLFLOW_TRACKING_URI=http://127.0.0.1:5050 \
  uv run --extra experiments python -c \
  "import mlflow; m=mlflow.pyfunc.load_model('models:/emoscope-analyzer@candidate'); print(m.predict({'text':['Pésimo servicio']}))"
```

## 9. Documentos PDF y Word

```bash
make uao-cover   # portada institucional
make pdf         # PDF M2
make docx        # Word M2 (índice se actualiza en Word)
```

Scripts:

```bash
uv run python scripts/build_figures.py
uv run python scripts/build_uao_cover.py
uv run python scripts/build_m2_pdf.py
uv run python scripts/build_m2_docx.py
```

Salidas: `docs/M2_EmoScope_Documento_Tecnico.pdf` y `.docx`.

## 10. Docker

```bash
docker build -t emoscope:0.2.0 .
docker run --rm -p 8000:8000 emoscope:0.2.0
curl -s http://127.0.0.1:8000/health

docker compose up --build
docker compose logs -f emoscope
docker compose down
```

El Dockerfile usa usuario no-root, healthcheck y volumen `emoscope-data` para
SQLite. La imagen no incluye los extras `ml`, `frontend` ni `experiments`.

## 11. Herramientas de agente

```bash
# Spec Kit
specify --help
specify init . --force --non-interactive --integration opencode

# Engram
make engram
engram setup opencode
engram init emoscope
engram doctor

# Guardian Angel
make guardian
make guardian-install
GGA_PROVIDER=opencode gga run
gga config

# Gentle-AI
gentle-ai doctor
gentle-ai install   # interactivo; puede reconfigurar agentes

# Skills de diseño (global)
npx skills add pbakaus/impeccable@impeccable -g -a opencode -y
npx skills add educlopez/ui-craft@ui-craft -g -a opencode -y
```

Detalle en [`HERRAMIENTAS.md`](./HERRAMIENTAS.md).

## 12. Git

```bash
git status
git add -A
git commit -m "tipo: mensaje"
git log --oneline -5
```

Todavía **no hay remoto GitHub**; `git push` queda pendiente de autorización.
La rama principal es `main`.

## 13. Variables de entorno

| Variable | Default | Uso |
|---|---|---|
| `EMOSCOPE_APP_NAME` | `EmoScope` | Nombre visible. |
| `EMOSCOPE_ENVIRONMENT` | `development` | Entorno lógico. |
| `EMOSCOPE_MODEL_MODE` | `demo` | `demo` o `transformers`. |
| `EMOSCOPE_EMOTION_MODEL_ID` | `pysentimiento/robertuito-emotion-analysis` | Modelo de emoción. |
| `EMOSCOPE_SENTIMENT_MODEL_ID` | `pysentimiento/robertuito-sentiment-analysis` | Modelo de sentimiento. |
| `EMOSCOPE_MODEL_VERSION` | `demo-lexicon-0.1` | Versión reportada en modo demo. |
| `EMOSCOPE_URGENT_EMOTION_THRESHOLD` | `0.70` | Umbral de enojo. |
| `EMOSCOPE_URGENT_SENTIMENT_THRESHOLD` | `0.70` | Umbral de sentimiento negativo. |
| `EMOSCOPE_MAX_TEXT_LENGTH` | `2000` | Caracteres por comentario. |
| `EMOSCOPE_MAX_BATCH_ROWS` | `500` | Filas por CSV. |
| `EMOSCOPE_MAX_UPLOAD_BYTES` | `10485760` | Límite de upload (10 MB). |
| `EMOSCOPE_DATABASE_PATH` | `data/emoscope.sqlite3` | SQLite local. |
| `EMOSCOPE_REDACT_PII` | `true` | Enmascara correos/teléfonos/IDs. |
| `EMOSCOPE_RETENTION_DAYS` | `90` | Retención del historial. |
| `EMOSCOPE_API_URL` | `http://127.0.0.1:8000` | URL que usa Streamlit. |
| `MLFLOW_TRACKING_URI` | `http://127.0.0.1:5050` | Servidor MLflow. |
| `MLFLOW_DISABLE_AGENT_HINT` | `1` en targets | Silencia el hint de MLflow. |
| `GGA_PROVIDER` | `opencode` | Proveedor de Guardian Angel. |

## 14. Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `Address already in use` en `:8000` | `lsof -i :8000` y detén el proceso, o usa otro puerto. |
| `Address already in use` en `:5050` | Detén el MLflow anterior con `pkill -f "mlflow server"` o cambia `--port`. |
| `El modo transformers requiere uv sync --extra ml` | `uv sync --extra ml` y revisa la descarga de pesos. |
| `/health` degradado y `/predict` 503 | Revisa pesos/red; el servicio sigue vivo por diseño. |
| MLflow no responde | `make mlflow` en otra terminal y revisa `MLFLOW_TRACKING_URI`. |
| GGA no lee `.gga` | `brew install bash` y vuelve a ejecutar. |
| Streamlit no ve la API | `curl :8000/health` y revisa `EMOSCOPE_API_URL`. |
| Word no actualiza el índice | Abre el `.docx` y actualiza el campo TOC. |

## 15. Regla de mantenimiento

Antes de cerrar un cambio:

```bash
make check
make audit
make commands
make pre-commit
make guardian
```

Si agregaste un target, script, extra, endpoint o variable, actualiza este archivo
en el mismo commit. `make audit` falla si este documento no cubre todos los
targets, scripts, extras y rutas OpenAPI.
