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
cp .env.example .env            # configuración local; .env no se versiona
uv sync                         # entorno base (sin extras opcionales)
make install                    # uv sync --all-groups --extra frontend (dev + pruebas)
make dev                        # make install + hooks de pre-commit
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
| `make install` | Sincroniza el entorno con el extra `frontend` para pruebas y UI. |
| `make dev` | Entorno con `frontend` + hooks de pre-commit. |
| `make pre-commit-install` | Instala los hooks locales. |
| `make pre-commit` | Ejecuta todos los hooks sobre el repositorio. |
| `make lint` | Ruff lint. |
| `make format` | Ruff format. |
| `make format-check` | Verifica formato sin escribir. |
| `make typecheck` | `ty check`. |
| `make test` | pytest. |
| `make test-cov` | pytest con cobertura y umbral mínimo de 90 %. |
| `make check` | lint + formato + tipos + pruebas. |
| `make audit` | auditoría del estándar + contrato + pruebas + comandos. |
| `make contract` | Regenera `docs/openapi.json`. |
| `make email-check` | Diagnostica Resend y el dominio sin enviar correos. |
| `make run` | API FastAPI en `:8000`. |
| `make frontend` | Streamlit en `:8501`. |
| `make mlflow` | MLflow UI en `:5050`. |
| `make stack` | API + Streamlit + MLflow a la vez en `8000`, `8501` y `5050`. |
| `make pr-merge` | Squash merge de un PR y borra la rama (`PR=123`). |
| `make docker-check` | Construye la imagen, levanta el contenedor y verifica `/health`. |
| `make experiments` | Ejecuta los 3 runs y actualiza `docs/experiments/`. |
| `make guardian` | GGA sobre archivos staged. |
| `make guardian-install` | Instala el hook de GGA. |
| `make engram` | Diagnóstico de Engram. |
| `make pdf` | Regenera el PDF M2. |
| `make docx` | Regenera el Word M2 (depende de `uao-cover`). |
| `make uao-cover` | Regenera la portada UAO. |
| `make build` | Construye sdist + wheel. |
| `make clean` | Limpia cachés y artefactos locales. |

### Stack completo

```bash
make stack
```

Levanta los tres servicios en primer plano:

| Servicio | URL | Log |
|---|---|---|
| API + UI Jinja | `http://127.0.0.1:8000` | `.run/api.log` |
| Streamlit | `http://127.0.0.1:8501` | `.run/frontend.log` |
| MLflow | `http://127.0.0.1:5050` | `.run/mlflow.log` |

`make stack` comprueba que los puertos estén libres, espera a que la API
responda y detiene los tres procesos al pulsar **Ctrl+C**. Para cambiar puertos:

```bash
EMOSCOPE_API_PORT=8010 \
EMOSCOPE_FRONTEND_PORT=8510 \
EMOSCOPE_MLFLOW_PORT=5060 \
make stack
```

`make stack` pasa `EMOSCOPE_API_URL` y `MLFLOW_TRACKING_URI` a Streamlit para
que la navegación respete los puertos personalizados.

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

Solo se procesan comentarios en español: la validación vive en el servicio y se
aplica a web, API y CSV antes de la inferencia. El detector Lingua incluye todos
los idiomas y carga los modelos bajo demanda; se rechaza cuando otro idioma se
detecta con claridad y se aceptan préstamos frecuentes («el delivery llegó
tarde»). El rechazo usa el mismo error del contrato (`invalid_input`) y no se
guarda en historial ni estadísticas.

Swagger: <http://127.0.0.1:8000/docs>. El contrato legible está en
[`CONTRATO_API.md`](./CONTRATO_API.md). El borrado del historial (`POST
/history/clear`) y la marca de revisado (`POST /history/review`) son acciones de
la UI con token CSRF; no forman parte de la API v1.

## 5. UI

```bash
make run       # UI Jinja incluida en http://127.0.0.1:8000/
make frontend  # Streamlit en http://127.0.0.1:8501
```

Páginas de la UI:

| Ruta | Uso |
|---|---|
| `/` | Resumen, gráficos y accesos rápidos |
| `/analizar` | Comentario individual, CSV y pegado |
| `/historial?page=1&filtro=pendientes&orden=prioridad` | Cola paginada de 12 elementos |
| `/analisis/{id}` | Detalle y revisión |
| `/analisis/{id}/email` | Informe interno o respuesta al cliente |
| `/relacionamiento?periodo=30` | Radar de Relación: proxy de recomendación, segmentos, ciclo cerrado, alerta de pico y valor en riesgo |
| `/relacionamiento/encuesta` | POST: carga una encuesta `id,text,nps` y la cruza con el proxy de recomendación |
| `/static/ejemplos/encuesta_nps_demo.csv` | Encuesta sintética de ejemplo (24 filas) |
| `/experimentos` | Runs MLflow y candidato |
| `/modelo` | Model Card, licencia y límites |

La cola usa paginación real en SQLite: 12 elementos por página, filtros y orden
conservados en los enlaces. Analizar redirige al detalle; los lotes redirigen al
historial para no pintar cientos de filas.

Para borrar el historial, abre `http://127.0.0.1:8000/history/clear/confirm`,
confirma con el botón o cancela con el enlace. El formulario hace
`POST /history/clear` con token CSRF; si el token falta o no coincide responde
`403` sin borrar nada. No se eliminan archivos ni `data/evaluation/`.

Cada fila del historial tiene un botón **Marcar revisado** o **Deshacer
revisado**. Envía `POST /history/review` con `analysis_id`, `reviewed` y el mismo
token CSRF; la cookie también es `HttpOnly`/`SameSite=Strict`. La cola permite
filtrar por Pendientes y Revisados sin JavaScript, el contador de urgentes solo
cuenta pendientes y los registros antiguos quedan pendientes tras la migración
automática de SQLite. También puedes pegar varios comentarios con
`POST /paste`, uno por línea (máximo 500).

La cabecera incluye un selector **Tema** con `Sistema`, `Claro` y `Oscuro`.
`static/theme.js` aplica la preferencia antes del primer render, la guarda en
`localStorage` (`emoscope-theme`) y escucha `prefers-color-scheme` cuando el
modo es `Sistema`. La UI usa Atkinson Hyperlegible 400/700 con fuentes locales y
tokens CSS `light-dark()`.

Las respuestas de la UI y la API añaden CSP, `X-Content-Type-Options`,
`X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy` y
`Cache-Control: no-store`. Los formularios de UI validan `Origin`; las acciones
destructivas además exigen token CSRF. `/docs` omite la CSP porque Swagger UI
carga recursos de un CDN.

El botón **Exportar CSV** descarga `GET /history/export.csv` con todo el
historial (no solo los 50 visibles): columnas `id`, `fecha`, `texto`,
`sentimiento`, `emoción`, `urgente`, `motivo` y `revisado`. Usa UTF-8 con BOM y
CRLF para Excel, re-redacta la PII al exportar (también en registros antiguos),
prefija con `'` las celdas que empiezan por `=`, `+`, `-`, `@`, tabulador o
retorno y responde en streaming para no duplicar el historial en memoria. Sin
datos, la página muestra “Aún no hay datos para exportar.” y no ofrece el botón.

### Email con Resend

```bash
make email-check   # diagnóstico sin enviar correos
```

El envío se activa solo con `EMOSCOPE_EMAIL_ENABLED=true` y una API key válida.
La UI permite enviar un informe interno o una respuesta al cliente desde el
detalle. No se guarda el correo completo ni el cuerpo; solo metadatos
enmascarados. La guía, DNS y límites están en [`EMAIL.md`](./EMAIL.md).

Streamlit consume `EMOSCOPE_API_URL` (por defecto `http://127.0.0.1:8000`) y
`MLFLOW_TRACKING_URI` (por defecto `http://127.0.0.1:5050`). La barra lateral
enlaza a Inicio, Analizar, Historial, Experimentos y Modelo de la UI Jinja, y a
la UI de MLflow cuando la URL es `http(s)`:

```bash
EMOSCOPE_API_URL=http://127.0.0.1:8000 \
MLFLOW_TRACKING_URI=http://127.0.0.1:5050 \
make frontend
```

Si la API está caída o la conexión expira, muestra un aviso en español con la
URL afectada y el comando `make run`, sin traceback ni pantalla en blanco. Los
estados sin análisis o sin experimentos tienen mensajes explícitos. La UI sigue
consumiendo solo HTTP y `tests/test_frontend.py` lo verifica con `AppTest`.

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

`make test-cov` exige un mínimo de **90 %** de cobertura; si baja, el comando y
el job `Calidad` fallan. La cobertura actual es 95 %.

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

Benchmark del Radar de Relación (300, 1.000 y 5.000 análisis sintéticos en una
SQLite temporal; no toca `data/`):

```bash
uv run python scripts/benchmark_radar.py   # -> docs/experiments/radar-benchmark/
```

La página `/experimentos` enlaza a esa UI con **Abrir MLflow** y, cuando la
evidencia incluye `run_id` y `experiment_id`, con **Ver run** por fila. La URL
sale de `MLFLOW_TRACKING_URI`; si MLflow no está levantado, el enlace no
funcionará hasta ejecutar `make mlflow`.

Cargar el candidato:

```bash
MLFLOW_TRACKING_URI=http://127.0.0.1:5050 \
  uv run --extra experiments python -c \
  "import mlflow; m=mlflow.pyfunc.load_model('models:/emoscope-analyzer@candidate'); print(m.predict({'text':['Pésimo servicio']}))"
```

## 9. Documentos PDF y Word

```bash
make uao-cover    # portada institucional M2
make pdf          # PDF M2
make docx         # Word M2 (índice se actualiza en Word)
make informe-cover # portada UAO del informe final
make informe      # informe final Word con branding UAO
```

Scripts:

```bash
uv run python scripts/build_figures.py
uv run python scripts/build_uao_cover.py
uv run python scripts/build_m2_pdf.py
uv run python scripts/build_m2_docx.py
uv run python scripts/build_informe_cover.py
uv run python scripts/build_informe_docx.py
uv run python scripts/check_email.py
uv run python scripts/evaluate_nps_proxy.py   # kappa del proxy de recomendación -> docs/experiments/nps-proxy/
uv run python scripts/validate_nps_survey.py --survey data/encuesta.csv --wave 2026-Q4 \
  --collected-from 2026-10-01 --collected-to 2026-12-31 --source-kind real
  # proxy vs encuesta: brecha con IC 95 %, kappa y matriz -> docs/experiments/nps-proxy/survey-<ola>.md
```

Salidas: `docs/M2_EmoScope_Documento_Tecnico.pdf` y `.docx`; y
`docs/INFORME_FINAL_EMOSCOPE.docx` para el informe final del proyecto.

## 10. Docker

```bash
make docker-check

# Equivalente manual:
docker build -t emoscope:0.2.0 .
docker run --rm -p 8000:8000 emoscope:0.2.0
curl -s http://127.0.0.1:8000/health

docker compose up --build
docker compose logs -f emoscope
docker compose down
```

`make docker-check` construye `emoscope:local`, levanta el contenedor en el
puerto `8001`, espera `/health` y lo elimina siempre al terminar. Variables:
`EMOSCOPE_DOCKER_IMAGE`, `EMOSCOPE_DOCKER_CONTAINER` y `EMOSCOPE_DOCKER_PORT`.

### Despliegue en Droplet (Módulo 4)

El flujo completo está en [`../RUNBOOK.md`](../RUNBOOK.md):
`docker-compose.prod.yml` (API + Caddy con TLS), `Caddyfile` y
`scripts/deploy_remote.sh`. GitHub Actions publica la imagen en GHCR con el SHA
corto y despliega por SSH cuando la variable `DEPLOY_ENABLED` es `true`.

```bash
bash scripts/deploy_remote.sh deploy ghcr.io/javier-henao/emoscope:<sha-corto>
bash scripts/deploy_remote.sh rollback
```

Variables de producción: `DOMAIN` (por defecto `emoscope.javierhenao.com`),
`EMOSCOPE_IMAGE`, `EMOSCOPE_MODEL_MODE`, `EMOSCOPE_PORT` y
`EMOSCOPE_PUBLIC_BASE_URL`. Los secretos de GitHub son `DROPLET_HOST`,
`DROPLET_USER`, `DROPLET_SSH_KEY` y `GHCR_READ_TOKEN`; nunca se versionan.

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

## 12. Git y GitHub

Repositorio privado: <https://github.com/javier-henao/emoscope>.

```bash
git status
git switch main
git pull --prune

git switch -c feat/mi-cambio
git add -A
git commit -m "tipo: mensaje"
git push -u origin feat/mi-cambio

gh pr create --base main --fill
gh pr checks <número>
make pr-merge PR=<número>
```

`main` debe tratarse como protegida: PR, una aprobación y check **Calidad** son
obligatorios por equipo. El plan actual de GitHub no permite branch protection
técnica en repos privados; al pasar a Pro o hacerlo público, activarla. El
repositorio es **squash only** y borra la rama automáticamente al fusionar. La
guía completa está en [`TRABAJO_EN_EQUIPO.md`](./TRABAJO_EN_EQUIPO.md).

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
| `EMOSCOPE_REDACT_PII` | `true` | Enmascara correos, teléfonos, direcciones, cédulas y nombres. |
| `EMOSCOPE_RETENTION_DAYS` | `90` | Retención del historial. |
| `EMOSCOPE_EMAIL_ENABLED` | `false` | Activa el envío real por Resend. |
| `EMOSCOPE_RESEND_API_KEY` | vacío | API key de Resend; nunca se versiona. |
| `EMOSCOPE_EMAIL_FROM` | `EmoScope <no-reply@javierhenao.com>` | Remitente verificado. |
| `EMOSCOPE_EMAIL_REPLY_TO` | `soporte@javierhenao.com` | Dirección de respuesta. |
| `EMOSCOPE_EMAIL_HOURLY_LIMIT` | `20` | Envíos máximos por hora. |
| `EMOSCOPE_EMAIL_RETENTION_DAYS` | `30` | Retención de metadatos de email. |
| `EMOSCOPE_PUBLIC_BASE_URL` | `http://127.0.0.1:8000` | URL usada en enlaces de email. |
| `EMOSCOPE_API_URL` | `http://127.0.0.1:8000` | URL de API y UI Jinja que usa Streamlit. |
| `EMOSCOPE_API_PORT` | `8000` | Puerto de API/UI Jinja con `make stack`. |
| `EMOSCOPE_FRONTEND_PORT` | `8501` | Puerto de Streamlit con `make stack`. |
| `EMOSCOPE_MLFLOW_PORT` | `5050` | Puerto de MLflow con `make stack`. |
| `MLFLOW_TRACKING_URI` | `http://127.0.0.1:5050` | Servidor MLflow y enlace de Streamlit. |
| `MLFLOW_DISABLE_AGENT_HINT` | `1` en targets | Silencia el hint de MLflow. |
| `GGA_PROVIDER` | `opencode` | Proveedor de Guardian Angel. |

## 14. Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `Address already in use` en `:8000` | `lsof -i :8000` y detén el proceso, o usa otro puerto. |
| `Address already in use` en `:5050` | Detén el MLflow anterior con `pkill -f "mlflow server"` o cambia `--port`. |
| `make stack` avisa que un puerto está ocupado | Detén el servicio o usa `EMOSCOPE_API_PORT`, `EMOSCOPE_FRONTEND_PORT` o `EMOSCOPE_MLFLOW_PORT`. |
| `El modo transformers requiere uv sync --extra ml` | `uv sync --extra ml` y revisa la descarga de pesos. |
| `/health` degradado y `/predict` 503 | Revisa pesos/red; el servicio sigue vivo por diseño. |
| MLflow no responde | `make mlflow` en otra terminal y revisa `MLFLOW_TRACKING_URI`. |
| GGA no lee `.gga` | `brew install bash` y vuelve a ejecutar. |
| Streamlit no ve la API | `curl :8000/health` y revisa `EMOSCOPE_API_URL`. |
| Streamlit no abre MLflow | Revisa `MLFLOW_TRACKING_URI` y ejecuta `make mlflow`. |
| Word no actualiza el índice | Abre el `.docx` y actualiza el campo TOC. |
| Email no configurado o dominio no verificado | Revisa `.env` y ejecuta `make email-check`. |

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
