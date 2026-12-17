# Resumen ejecutivo

EmoScope es una aplicación web académica y no comercial que convierte comentarios
de clientes en español en una señal operativa: sentimiento, emoción, urgencia
explicable e historial priorizado. El agente de servicio al cliente revisa
primero las quejas urgentes y el jefe de experiencia consulta patrones y un
Radar de Relación como proxy de recomendación. El sistema **prioriza, no responde
ni decide por la persona**.

El proyecto integra dos modelos preentrenados de Hugging Face
(`pysentimiento/robertuito-emotion-analysis` y
`pysentimiento/robertuito-sentiment-analysis`) con un modo `demo` determinista
para pruebas y para el Droplet de 2 GB. La API se construyó con FastAPI y
Pydantic, la UI principal con Jinja2 server-side y mobile-first, y existe un
cliente Streamlit opcional que solo consume HTTP. La persistencia usa SQLite,
los experimentos se registran en MLflow y el despliegue se automatiza con
Docker, GitHub Actions, GHCR, un Droplet de DigitalOcean y Caddy con HTTPS.

**Estado al corte (2026-12-16):**

- Repositorio: `https://github.com/javier-henao/emoscope` (privado).
- Rama `main` en `4948e58` (al corte de este informe; ver `git log -1`).
- Servicio público: `https://emoscope.javierhenao.com`.
- Swagger público: `https://emoscope.javierhenao.com/docs`.
- Pruebas: **746** en verde, cobertura **94,85 %**, umbral 90 %.
- CI/CD: `Calidad`, `Docker` y `Deploy` en verde; imagen publicada en GHCR con
  tag de SHA corto y desplegada en el Droplet.
- MLflow: 3 runs (`baseline-070`, `sensible-055`, `conservadora-085`) y versión 1
  de `emoscope-analyzer` con alias `candidate` y `Production` académico.
- Rollback probado y documentado en `RUNBOOK.md`.

# 1. Ficha del proyecto

| Campo | Detalle |
|---|---|
| Nombre | EmoScope: el termómetro emocional de tus clientes |
| Curso | Desarrollo de Proyectos de Inteligencia Artificial · UAO 2026-6B |
| Profesor | Jan Polanco Velasco |
| Equipo | Daniela Olave Alarcón · Jorge Enrique Gutiérrez Ramírez · Javier Henao Hernández |
| Roles Scrum | Javier: Product Owner / Tech Lead · Daniela: Scrum Master / UX · Jorge: ML / Data |
| Repositorio | `https://github.com/javier-henao/emoscope` (privado) |
| Servicio público | `https://emoscope.javierhenao.com` |
| Licencia del código | MIT |
| Licencia de los pesos | Académica / no comercial (pysentimiento / TASS 2020) |
| Uso previsto | Académico, educativo e investigación; revisión humana obligatoria |

## 1.1 Problema, usuarios y decisión

Las empresas reciben comentarios por múltiples canales (PQRS, encuestas, redes
sociales y correo). Leerlos todos es lento y las quejas urgentes compiten con
comentarios de baja prioridad.

- **Problema:** el agente no sabe qué comentario revisar primero.
- **Decisión que mejora:** priorizar el comentario más urgente para revisión humana.
- **Usuario principal:** agente de servicio al cliente.
- **Usuario secundario:** jefe de experiencia / relacionamiento.
- **Propuesta:** clasificar sentimiento y emoción, aplicar una regla de urgencia
  explícita y conservar un historial revisable y auditable.

La línea base de negocio del M2 (1.200 comentarios/mes, 3 minutos por triage,
36 horas de primera respuesta) es una hipótesis de trabajo hasta contar con una
muestra real etiquetada; por eso el informe declara las métricas no verificadas.

## 1.2 Alcance y fuera de alcance

| In (MVP) | Nice (si alcanza) | Out (explícito) |
|---|---|---|
| Analizar comentario y CSV | Exportar resultados CSV | Entrenar desde cero o fine-tuning en M2 |
| Sentimiento y emoción | Comparar modelos | Generación de texto o LLM generativo |
| Regla de urgencia y motivo | Tendencias semanales | Integración en vivo con redes sociales |
| Historial SQLite y estadísticas | Alertas por correo/Slack | Multiusuario, login y multi-tenant |
| UI mobile-first accesible | Tema claro/oscuro/sistema | App móvil nativa |
| Docker, CI y 200+ pruebas | Panel de calibración | Producción comercial con licencia TASS |
| Model Card, licencia y límites | Pequeña muestra real | Idiomas distintos al español |

La autenticación y la alta disponibilidad no están en el MVP; se documentan como
decisión de alcance y requisito antes de cualquier despliegue comercial.

![Cronograma y Gantt](./figures/gantt.png)

**Figura 18. Cronograma de sprints, Gantt y ruta crítica del proyecto.**

# 2. Servicios y tecnologías usados

## 2.1 Aplicación y runtime

| Servicio / tecnología | Uso en el proyecto | Evidencia |
|---|---|---|
| Python 3.13 | Lenguaje y runtime | `pyproject.toml`, Dockerfile |
| uv | Entorno, dependencias, lock y ejecución | `uv.lock`, `make dev` |
| FastAPI + Uvicorn | API JSON v1 + UI Jinja + servidor ASGI | `src/emoscope/api/` |
| Pydantic v2 / pydantic-settings | Contrato validado y configuración por entorno | `contracts.py`, `config.py` |
| Jinja2 | UI server-side mobile-first | `templates/` |
| SQLite | Historial, entregas de email y puntajes NPS | `repository.py`, volumen Docker |
| Lingua Language Detector | Detección de idioma español | `language.py` |
| Resend | Email transaccional manual | `emailer.py`, `docs/EMAIL.md` |
| Streamlit | Cliente opcional que solo consume HTTP | `frontend/streamlit_app.py` |
| httpx / python-multipart / email-validator | Cliente HTTP, uploads y validaciones | `frontend/`, `api/`, `config.py` |

## 2.2 IA, datos y experimentación

| Servicio / tecnología | Uso | Evidencia |
|---|---|---|
| Hugging Face / pysentimiento | Modelos preentrenados de sentimiento y emoción | `inference.py`, `model_card.py` |
| RoBERTuito | Modelo base español para clasificación de texto | `docs/MODEL_CARD.md` |
| DemoAnalyzer | Léxico determinista para CI, demo y Droplet de 2 GB | `inference.py` |
| MLflow 3.18.x | Tracking de 3 runs, artefactos, matriz y Model Registry | `docs/MLFLOW.md`, `mlruns/` local |
| pandas / matplotlib | Comparación de runs, subgrupos y matrices | `scripts/run_experiments.py` |
| pypdf / python-docx / reportlab | Generación de entregables PDF/Word | `scripts/build_m2_*.py` |
| TASS 2020 / EmoEvent | Datos originales de entrenamiento de los modelos (no versionados) | Model Card y licencia |

## 2.3 Infraestructura y operación

| Servicio / tecnología | Uso | Configuración |
|---|---|---|
| DigitalOcean Droplet | Servidor Ubuntu 24.04 LTS, 2 GB RAM, 1 vCPU, 50 GB SSD | `161.35.227.75`, ~USD 12/mes |
| Docker Engine 29.10.2 | Contenedor de la API y de Caddy | `Dockerfile` |
| Docker Compose v5.8.1 | Orquestación API + Caddy + volumen SQLite | `docker-compose.prod.yml` |
| Caddy 2 | Proxy inverso y HTTPS automático | `Caddyfile` |
| Let's Encrypt | Certificado TLS de `emoscope.javierhenao.com` | Emitido y renovado por Caddy |
| Cloudflare DNS | Registro A `emoscope → 161.35.227.75` (DNS only) | Verificado con `dig` |
| SSH con llave ed25519 | Acceso al Droplet y deploy desde GitHub Actions | `~/.ssh/emoscope_deploy` |
| UFW | Firewall: solo 22, 80 y 443 | `ufw status` |
| GitHub | Repositorio, issues, PRs, releases y CODEOWNERS | `github.com/javier-henao/emoscope` |
| GitHub Actions | CI/CD: Calidad, Docker y Deploy | `.github/workflows/ci.yml` |
| GitHub Container Registry | Imagen privada `ghcr.io/javier-henao/emoscope:<sha>` | Job Docker |
| GitHub Secrets y Variables | `DROPLET_*`, `DEPLOY_ENABLED`, `GHCR_READ_TOKEN` opcional | Settings del repositorio |

## 2.4 Calidad, desarrollo y herramientas de agentes

| Herramienta | Uso |
|---|---|
| pytest + pytest-cov | 746 pruebas AAA; cobertura 94,85 %; umbral 90 % |
| Ruff | Lint y formato (`line-length=100`) |
| ty | Verificación de tipos |
| pre-commit | Higiene, Ruff y `uv-lock` |
| Git + GitHub CLI | Ramas, PRs, revisión, squash merge y deploy |
| Spec Kit | Especificaciones `specs/001` y `specs/002` |
| Engram | Memoria persistente entre sesiones |
| Guardian Angel (GGA) | Revisión de archivos staged; reglas en `AGENTS.md` |
| OpenCode | Entorno de desarrollo asistido |
| Context7 / MDN / Firecrawl / GitHub MCP | Consulta de documentación actual y referencias de seguridad |
| Skills de diseño | `jan-project-standard`, `frontend-design`, `ui-ux-pro-max`; `impeccable` y `ui-craft` instaladas como apoyo de diseño |

**No se usaron en el producto:** LLM generativo, API de OpenAI/Gemini, gRPC,
Railway (solo evaluado como alternativa; la entrega usa Droplet), Hex, bases NoSQL
ni otro proveedor de email distinto a Resend.

# 3. Explicación del repositorio

## 3.1 Estructura

```text
EmoScope/
├── README.md, CONSTITUTION.md, AGENTS.md, CONTRIBUTING.md
├── MODEL_CARD.md, RUNBOOK.md
├── Caddyfile, docker-compose.yml, docker-compose.prod.yml, Dockerfile
├── Makefile, pyproject.toml, uv.lock
├── src/emoscope/
│   ├── domain.py, service.py, inference.py, urgent.py, privacy.py
│   ├── csv_ingest.py, language.py, repository.py, history_export.py
│   ├── emailer.py, evaluation.py, mlflow_model.py, model_card.py
│   ├── insights/         # Radar, NPS, proxy y validación de encuesta
│   └── api/              # contracts, routes, errors, app y ui/
├── frontend/streamlit_app.py
├── templates/, static/
├── tests/                # 746 pruebas AAA
├── scripts/              # auditoría, OpenAPI, experiments, PDF/Word, deploy
├── docs/                 # M2, Model Card, MLflow, auditoría, contrato, figuras
├── specs/                # Spec Kit 001 y 002
├── data/evaluation/      # muestra sintética etiquetada (60 filas)
├── .github/workflows/    # CI/CD y labels
└── .specify/             # constitución y plantillas de Spec Kit
```

## 3.2 Módulos clave

| Archivo | Responsabilidad |
|---|---|
| `api/contracts.py` | Modelos Pydantic que son la fuente del OpenAPI |
| `api/app.py` | `create_app`, `lifespan`, seguridad, CORS y composición |
| `api/routes.py` | Endpoints JSON v1 y alias legados |
| `api/errors.py` | Traducción de errores a HTTP (`422`, `413`, `503`) |
| `service.py` | Orquesta análisis, urgencia, PII y persistencia |
| `inference.py` | `TextAnalyzer`, `DemoAnalyzer` y `TransformersAnalyzer` |
| `urgent.py` | Regla de urgencia explícita y motivo |
| `privacy.py` | Enmascarado de correos, teléfonos, nombres, direcciones y cédulas |
| `repository.py` | SQLite, paginación, filtros, estadísticas, entregas y NPS |
| `insights/` | Radar, segmentos, Fisher/Wilson, encuesta y evaluación del proxy |
| `frontend/streamlit_app.py` | Cliente HTTP opcional sin imports del modelo |
| `scripts/run_experiments.py` | 3 runs MLflow, comparación, candidato y registro |
| `scripts/deploy_remote.sh` | Deploy SSH, health check y rollback automático |
| `.github/workflows/ci.yml` | Pipeline de calidad, Docker, GHCR y deploy |

## 3.3 Arquitectura y flujo

![Pipeline de EmoScope](./figures/pipeline.png)

**Figura 1. Pipeline general de EmoScope.**

```mermaid
flowchart LR
    U[Usuario] -->|HTTPS| C[Caddy 443/80]
    C -->|HTTP interno 8000| A[FastAPI + Jinja]
    A --> S[EmoScopeService]
    S --> I[TextAnalyzer]
    S --> R[Regla de urgencia]
    S --> P[Enmascarado PII]
    S --> D[(SQLite)]
    A --> RA[Radar de Relación]
    RA --> D
    A --> E[Resend]
    ST[Streamlit local] -->|HTTP| A
```

El flujo de una análisis es:

1. El usuario envía el texto por `/analizar` o `/api/v1/predict`.
2. El servicio valida texto, longitud e idioma español.
3. El analizador devuelve sentimiento, emoción y scores.
4. `decide_urgency()` aplica los umbrales y genera el motivo.
5. `redact_pii()` enmascara el texto antes de persistir.
6. El repositorio guarda el análisis en SQLite.
7. La API devuelve JSON o redirige al detalle; la UI nunca importa el modelo.

![Dashboard público de EmoScope](./figures/informe/home.jpg)

**Figura 2. Dashboard público: cola priorizada, métricas, distribución y últimos análisis.**

# 4. Hugging Face: explicación del código

## 4.1 Modelos elegidos

EmoScope integra dos modelos preentrenados de Hugging Face publicados por
`pysentimiento`:

- **Sentimiento:** `pysentimiento/robertuito-sentiment-analysis` → `POS`, `NEU`, `NEG`.
- **Emoción:** `pysentimiento/robertuito-emotion-analysis` → `anger`, `disgust`, `fear`, `joy`, `sadness`, `surprise`, `others`.

**Por qué RoBERTuito:** está preentrenado en español, especialmente en texto
informal de redes sociales; funciona en CPU; es un modelo de clasificación
pequeño frente a alternativas generativas; y se adapta a la tarea sin
entrenamiento desde cero. Los pesos son de uso académico/investigación y no
comercial (TASS 2020), decisión documentada en `MODEL_CARD.md`.

## 4.2 Diagrama del flujo de inferencia

![Flujo de inferencia con Hugging Face](./figures/informe/hf_flow.jpg)

**Figura 3. Flujo de carga y uso de Hugging Face: carga única, predicción y servicio.**

## 4.3 Contrato del analizador

`src/emoscope/inference.py` define dos implementaciones del protocolo
`TextAnalyzer`:

```python
class TextAnalyzer(Protocol):
    model_version: str

    def load(self) -> None: ...

    def predict(self, text: str) -> RawPrediction: ...
```

- `DemoAnalyzer`: léxico determinista `demo-lexicon-0.1`, sin pesos ni red.
- `TransformersAnalyzer`: carga los dos pipelines de Hugging Face y usa CPU
  (`device=-1`).

La fábrica `get_analyzer(settings)` decide según `model_mode`:

```python
def get_analyzer(settings: Settings) -> TextAnalyzer:
    if settings.model_mode == "demo":
        return DemoAnalyzer()
    if importlib.util.find_spec("transformers") is None:
        raise AnalyzerUnavailable("El modo transformers requiere `uv sync --extra ml`.")
    return TransformersAnalyzer(settings)
```

Los identificadores de modelo y el modo se configuran por entorno:

```text
EMOSCOPE_MODEL_MODE=demo|transformers
EMOSCOPE_EMOTION_MODEL_ID=pysentimiento/robertuito-emotion-analysis
EMOSCOPE_SENTIMENT_MODEL_ID=pysentimiento/robertuito-sentiment-analysis
```

## 4.4 Carga de los pipelines en TransformersAnalyzer

El código real de carga es:

```python
def _load(self) -> None:
    if importlib.util.find_spec("transformers") is None:
        raise AnalyzerUnavailable("Instala el extra de inferencia con `uv sync --extra ml`.")
    try:
        from transformers import pipeline

        self._emotion_pipeline = pipeline(
            "text-classification",
            model=self.settings.emotion_model_id,
            tokenizer=self.settings.emotion_model_id,
            device=-1,
        )
        self._sentiment_pipeline = pipeline(
            "text-classification",
            model=self.settings.sentiment_model_id,
            tokenizer=self.settings.sentiment_model_id,
            device=-1,
        )
    except AnalyzerUnavailable:
        raise
    except Exception as exc:
        raise AnalyzerUnavailable(f"No se pudieron cargar los modelos: {exc}") from exc
```

Puntos clave para la explicación:

1. `pipeline("text-classification", ...)` descarga y cachea el modelo y su
   tokenizer desde Hugging Face la primera vez; luego los reutiliza.
2. `device=-1` fuerza ejecución en CPU, coherente con el hardware objetivo
   (2 vCPU / 4 GB RAM).
3. `load()` debe llamarse primero; `predict()` comprueba que los pipelines
   existan y lanza `AnalyzerUnavailable` si no.
4. Los errores de red/pesos se convierten en `AnalyzerUnavailable`, que la API
   traduce a `/health` en `degraded` y a HTTP `503` en `/predict`.

## 4.5 Carga única en el lifespan de FastAPI

El modelo **no se carga dentro de predict()**. `create_app()` registra un
`lifespan` que llama `analyzer.load()` una sola vez al arrancar:

```python
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    app.state.model_loaded = False
    app.state.model_error = None
    loader = getattr(analyzer, "load", None)
    try:
        if callable(loader):
            loader()
        app.state.model_loaded = True
    except Exception as exc:
        app.state.model_error = str(exc)
    yield
    if owns_repository:
        repository.close()
```

**Por qué es importante:** evita descargar/cargar los modelos en cada petición,
reduce latencia y memoria, permite que `/health` informe si el modelo está
disponible y evita tumbar el proceso si los pesos fallan. Las pruebas
`TestLifespan.test_model_loads_once` y
`test_model_unavailable_is_degraded_and_503` verifican ambos comportamientos.

## 4.6 Predicción, mapeo y validación de scores

`predict()` ejecuta los dos pipelines ya cargados y mapea etiquetas:

```python
emotion_raw = self._first(emotion_pipeline(text))
sentiment_raw = self._first(sentiment_pipeline(text))
return RawPrediction(
    sentiment=self._map_sentiment(sentiment_raw["label"]),
    sentiment_score=float(sentiment_raw["score"]),
    emotion=self._map_emotion(emotion_raw["label"]),
    emotion_score=float(emotion_raw["score"]),
    model_version=self.model_version,
)
```

- `_map_sentiment` acepta `POS/POSITIVE`, `NEU/NEUTRAL`, `NEG/NEGATIVE` y
  etiquetas `LABEL_0/1/2`.
- `_map_emotion` acepta las seis emociones Ekman, `others` y `neutral`.
- `RawPrediction.__post_init__` valida que ambos scores sean numéricos y estén
  en `[0, 1]`; `PredictionResponse` repite la restricción en Pydantic.
- `model_version` se reporta como `hf:<emotion_model_id>+<sentiment_model_id>`
  en modo real y `demo-lexicon-0.1` en modo demo.

## 4.7 Modo demo vs. modo transformers

| Aspecto | Modo demo | Modo transformers |
|---|---|---|
| Clase | `DemoAnalyzer` | `TransformersAnalyzer` |
| Dependencias | Ninguna extra | `uv sync --extra ml` (`pysentimiento`, `torch`, `transformers`) |
| Pesos | No descarga | ~870 MB la primera vez |
| RAM | Baja | ~2 GB para los dos modelos |
| Resultado | Determinista por léxico | Predicción de RoBERTuito en CPU |
| Uso | Pruebas, CI, demo y Droplet 2 GB | Demo local / servidor con más RAM |
| `/health` | `models: ["demo-lexicon-0.1"]` | Lista los dos modelos configurados |

Se realizó una prueba local con `transformers 5.27.0` y `torch 2.15.0`: los dos
pipelines cargaron pesos y clasificaron correctamente “El servicio fue
excelente, muchas gracias.” como `POS/joy` y “La atención fue pésima y nadie
responde.” como `NEG/anger`. El Droplet público usa modo demo por límite de RAM
del plan de 2 GB; está declarado en `/health`, Model Card y RUNBOOK.

## 4.8 Licencia, límites y buenas prácticas

- Los pesos de `pysentimiento`/RoBERTuito y TASS 2020 son de uso académico,
  investigación y no comercial; el código es MIT.
- El modelo fue entrenado con tuits, no con reseñas de clientes; puede fallar
  con sarcasmo, ironía y lenguaje corporativo.
- El modelo no explica sus decisiones; el sistema muestra el score y el motivo
  de urgencia, no una explicación causal.
- No se descargan pesos en cada request; no se versionan pesos en Git; las
  variables de entorno permiten cambiar de modelo sin tocar el código.

# 5. Funcionalidades del producto

## 5.1 Análisis individual, lote y pegado

![Formulario de análisis](./figures/informe/analizar.jpg)

**Figura 4. Formulario de análisis individual con accesos a lote CSV y pegado.**

- `POST /analizar` y `POST /api/v1/predict`: análisis individual.
- `POST /batch` y `POST /api/v1/predict/batch`: CSV `id,text`, hasta 500 filas
  y 10 MB.
- `POST /paste`: comentarios pegados, uno por línea, con ID automático.
- Validaciones: texto vacío, longitud máxima, idioma español, duplicados, CSV
  vacío, columnas faltantes, bytes NUL y límites de tamaño.
- PII enmascarada antes de guardar; la UI muestra la versión enmascarada.

![Detalle de análisis](./figures/informe/detalle.jpg)

**Figura 5. Detalle de un análisis urgente con sentimiento, emoción, prioridad y motivo.**

## 5.2 Historial, revisión y exportación

![Historial](./figures/informe/historial.jpg)

**Figura 6. Historial paginado con filtros, revisión y exportación CSV.**

- Paginación real de 12 elementos; filtros por urgentes, pendientes, revisados
  y sentimiento; orden por recientes o prioridad.
- Marcar/desmarcar revisado con POST y CSRF.
- Exportación CSV completa con BOM UTF-8 y neutralización de fórmulas.
- Borrado de revisados o de todo el historial con confirmación y token CSRF.

## 5.3 Regla de urgencia

`src/emoscope/urgent.py` aplica una regla explícita:

- `emotion == anger` y `emotion_score >= urgent_emotion_threshold`, **o**
- `sentiment == NEG` y `sentiment_score >= urgent_sentiment_threshold`.

Devuelve un motivo legible y auditable. Los valores por defecto son
`0,70/0,70`; el experimento `sensible-055` usó `0,55/0,55`. El candidato tiene
recall urgente 0,824 y precisión 0,824; no alcanza el objetivo 0,85.

## 5.4 Privacidad y seguridad

- Enmascarado de correos, teléfonos, nombres con marcadores (`soy`, `me llamo`,
  `mi nombre es`), direcciones con palabras clave y cédulas de 6–15 dígitos.
- Cabeceras CSP, `X-Content-Type-Options`, `X-Frame-Options`,
  `Referrer-Policy`, `Permissions-Policy` y `Cache-Control: no-store`.
- Validación de `Origin` en formularios y CSRF en acciones destructivas.
- `.env` ignorado; `.env.example` solo placeholders; `tests/test_secrets.py`
  verifica que no se filtren secretos.
- El email guarda solo metadatos enmascarados; nunca el correo crudo ni el cuerpo.

## 5.5 Radar de Relación y proxy NPS

![Radar de Relación](./figures/informe/relacionamiento.jpg)

**Figura 7. Radar de Relación: proxy de recomendación, lectura ejecutiva, segmentos, ciclo cerrado y tendencia.**

- El Radar es un **proxy de recomendación**, no un NPS oficial.
- Segmentos: críticos, en riesgo, satisfechos silenciosos y embajadores.
- Causas con prueba exacta de Fisher (n ≥ 10); alerta de pico con intervalo de
  Wilson; simulador de valor en riesgo; vista imprimible.
- Carga de encuesta `id,text,nps` y reporte de brecha pareada con IC 95 %,
  kappa de Cohen y matriz de confusión.
- Validación real pendiente: la única ola versionada es sintética (`n=24`,
  kappa 0,473 < 0,60); el proxy se presenta como orientativo.
- Benchmark de rendimiento: 5.000 análisis pasan de ~3.903 ms a ~252 ms tras
  optimizar `fisher_greater` con `lgamma` y recurrencia.

## 5.6 MLflow y experimentos

![Experimentos en la UI](./figures/informe/experimentos.jpg)

**Figura 8. Página de experimentos: comparación de los tres runs y candidato.**

![Comparación de runs MLflow](./experiments/comparison.png)

**Figura 9. Comparación gráfica de runs: urgencia y latencia.**

| Run | Umbral | Recall urgente | Precisión urgente | F1 urgente | F1 sentimiento | F1 emoción |
|---|---|---:|---:|---:|---:|---:|
| baseline-070 | 0,70 | 0,294 | 1,000 | 0,455 | 0,950 | 0,911 |
| sensible-055 | 0,55 | 0,824 | 0,824 | 0,824 | 0,950 | 0,911 |
| conservadora-085 | 0,85 | 0,000 | 0,000 | 0,000 | 0,950 | 0,911 |

**Candidato:** `sensible-055`; versión 1 de `emoscope-analyzer` registrada con
alias `candidate` y `Production`. El alias `Production` es solo para el
despliegue académico en modo demo y está etiquetado como
`validation=no-alcanza-recall` y `deployment=academic-demo`. No es una promoción
comercial validada: el recall 0,824 no alcanza el objetivo 0,85.

![MLflow local](./figures/informe/mlflow.jpg)

**Figura 10. MLflow local con los tres runs del experimento emoscope-urgency-v1.**

Subgrupos del candidato: canal `app` y clientes nuevos tienen recall 0,667 frente
a 1,000 en `web`/recurrentes; el promedio global esconde esa brecha.

**Matriz de confusión de sentimiento:**

![Matriz de confusión sentimiento](./experiments/sensible-055/confusion_sentiment.png)

**Figura 11. Matriz de confusión de sentimiento del candidato.**

**Matriz de confusión de emoción:**

![Matriz de confusión emoción](./experiments/sensible-055/confusion_emotion.png)

**Figura 12. Matriz de confusión de emoción del candidato.**

## 5.7 Email, modelo y API

![Email manual](./figures/informe/email.jpg)

**Figura 13. Formulario de email manual: informe interno o respuesta al cliente.**

- Resend se activa en el Droplet mediante variables de entorno en
  `/opt/emoscope/.env` (permisos 600); nunca en Git.
- El envío es manual, con consentimiento, CSRF, validación de `Origin`, rate
  limit por hora e idempotencia; no se guarda el correo crudo ni el cuerpo.

![Modelo y licencia](./figures/informe/modelo.jpg)

**Figura 14. Página de modelo y licencia: límites y uso académico.**

![Swagger público](./figures/informe/docs.jpg)

**Figura 15. Swagger público en /docs con el contrato OpenAPI v1.**

![Health público](./figures/informe/health.jpg)

**Figura 16. /health público en modo demo.**

## 5.8 Streamlit y accesibilidad

![Streamlit local](./figures/informe/streamlit.jpg)

**Figura 17. Cliente Streamlit opcional: consume la API por HTTP y no importa el modelo.**

- `frontend/streamlit_app.py` consume exclusivamente `/api/v1/*`, enlaza a la UI
  Jinja, Swagger, MLflow y muestra mensajes de error claros si la API cae.
- `tests/test_frontend.py` usa `AppTest` y verifica con AST que no importa
  `emoscope`, `torch`, `transformers` ni `pysentimiento`.
- La UI Jinja es mobile-first (320/375/768/1440), sin JavaScript obligatorio,
  con skip link, foco visible, contraste, `prefers-reduced-motion`, tema
  claro/oscuro/sistema y navegación principal con enlace API → `/docs`.

# 6. Skills y herramientas de agente usadas

| Skill / herramienta | Aplicación en el proyecto | Evidencia |
|---|---|---|
| `jan-project-standard` | Estandarización del repositorio: uv, Ruff, ty, pre-commit, CI, PR template, labels, CONSTITUTION | `docs/AUDITORIA.md` §1, `tests/test_docs.py` |
| `frontend-design` + `ui-ux-pro-max` | Diseño mobile-first, jerarquía visual, contraste, foco, teclado y accesibilidad | `docs/AUDITORIA.md` §3, `static/app.css`, `templates/` |
| `impeccable` + `ui-craft` | Skills globales de diseño instaladas para apoyo visual | `docs/COMANDOS.md` §11 |
| Spec Kit | Especificaciones formales, plan y tareas | `specs/001-api-contract-frontend/`, `specs/002-radar-relacion/` |
| Engram | Memoria persistente de decisiones entre sesiones | `.engram/config.json`, `docs/HERRAMIENTAS.md` |
| Guardian Angel (GGA) | Revisión AI de archivos staged; reglas de `AGENTS.md` | `.gga`, `docs/HERRAMIENTAS.md` |
| OpenCode | Agente de desarrollo y ejecución de comandos | flujo de trabajo del equipo |
| Context7 / MDN / Firecrawl / GitHub MCP | Documentación actual, referencias OWASP, CSS y solo lectura del repo | `docs/MCP.md` |
| `docs` / `pdf` / `docx` | Apoyo a documentación y generación de entregables | `docs/`, `scripts/build_m2_*.py`, este informe |

También se aplicaron competencias técnicas del equipo: TDD y pruebas AAA,
diseño de API y contrato, seguridad web, MLOps con MLflow, estadística para
Radar (Fisher/Wilson/kappa), UX accesible, Docker, CI/CD y operación en nube.

# 7. Pruebas unitarias y calidad

## 7.1 Resumen

| Indicador | Valor |
|---|---|
| Pruebas recolectadas | **746** |
| Archivos de prueba | 27 |
| Cobertura | **94,85 %** |
| Umbral de cobertura | 90 % |
| Lint y formato | Ruff |
| Tipado | ty |
| Higiene | pre-commit + `uv-lock` |
| Integración continua | GitHub Actions `Calidad`, `Docker`, `Deploy` |

La evidencia se registra en `docs/AUDITORIA.md`, `make test-cov` y los runs de
CI; los comandos se incluyen en el anexo A.

## 7.2 Cobertura por módulo de pruebas

| Módulo / archivo | Qué verifica |
|---|---|
| `test_api.py` | Rutas HTML/API, historial, paginación, exportación, email, views |
| `test_contract.py` | Contrato OpenAPI, Pydantic, errores 422/413/503 y lifespan |
| `test_domain.py` | Enums, validación de scores, `Analysis` |
| `test_config.py` | Settings, validaciones y entorno |
| `test_csv_ingest.py` | CSV, duplicados, UTF-8, límites, pegado |
| `test_privacy.py` | Enmascarado de PII y límites |
| `test_language.py` | Detección de español y rechazo de otros idiomas |
| `test_urgent.py` | Regla de urgencia y motivos |
| `test_inference.py` | Demo, Transformers, scores y `AnalyzerUnavailable` |
| `test_repository.py` | SQLite, paginación, retención, NPS y entregas |
| `test_service.py` | Orquestación análisis → urgencia → PII → persistencia |
| `test_email.py` | Resend, consentimiento, rate limit e idempotencia |
| `test_evaluation.py` | Métricas, subgrupos y latencia sin sklearn |
| `test_insights.py`, `test_insights_pro.py` | Radar, segmentos, Fisher, Wilson, valor en riesgo |
| `test_proxy_evaluation.py`, `test_survey_validation.py` | Proxy NPS, kappa, IC pareado, matriz |
| `test_radar_performance.py` | Equivalencia de Fisher y rendimiento del Radar |
| `test_frontend.py` | Streamlit con `AppTest`, solo HTTP, estados y errores |
| `test_relationship_page.py` | Página Radar, matriz y accesibilidad |
| `test_web.py` | Plantillas, navegación, tema, tablas y accesibilidad |
| `test_history_export.py` | Exportación CSV segura |
| `test_docs.py`, `test_model_card.py` | Documentos, licencia, Model Card, CI y entregables |
| `test_secrets.py` | Ausencia de secretos en el repositorio |
| `test_smoke.py` | Humo de extremo a extremo |

## 7.3 Ejemplos de pruebas AAA

**Rango de scores (evita valores fuera de [0, 1]):**

```python
@pytest.mark.parametrize("score", [-0.1, 1.1, True, "0.5"])
def test_raw_prediction_invalid_score(score):
    # Arrange: score inválido
    # Act + Assert: el constructor rechaza antes de llegar a la API
    with pytest.raises(ValueError):
        RawPrediction(Sentiment.POS, score, Emotion.JOY, 0.5, "v")
```

**Entrada vacía en el contrato:**

```python
def test_predict_rejects_whitespace_with_422(self, client):
    response = client.post("/api/v1/predict", json={"text": "   "})
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_input"
    assert "vacío" in response.json()["detail"]
```

**Carga única del modelo:**

```python
def test_model_loads_once(self, settings, repository):
    analyzer = CountingAnalyzer()
    with _client(settings, analyzer, repository) as client:
        client.post("/api/v1/predict", json={"text": "Uno"})
        client.post("/api/v1/predict", json={"text": "Dos"})
    assert analyzer.load_count == 1
```

## 7.4 Evidencia de calidad

- `make check`: Ruff, formato, ty y 746 pruebas.
- `make test-cov`: cobertura 94,85 % (umbral 90 %).
- `make audit`: estructura, contrato OpenAPI y 200+ pruebas.
- `make commands`: `docs/COMANDOS.md` sincronizado con targets, scripts, extras
  y endpoints.
- `make pre-commit`: higiene, Ruff, formato y `uv-lock`.
- CI: `Calidad` → `Docker` (build, smoke `/health`, verificación de
  `/experimentos`, `docker-check`, compose de producción) → `Deploy` (GHCR +
  SSH + health público).

# 8. Despliegue y operación

## 8.1 Arquitectura de despliegue

- **Droplet:** DigitalOcean, Ubuntu 24.04 LTS, 2 GB RAM.
- **DNS:** Cloudflare, registro A `emoscope → 161.35.227.75` (DNS only).
- **HTTPS:** Caddy 2 con Let's Encrypt; puertos 80/443; API en `127.0.0.1:8000`.
- **Imagen:** `ghcr.io/javier-henao/emoscope:<sha-corto>` (GHCR privado).
- **Compose de producción:** `docker-compose.prod.yml` con servicios `emoscope`
  y `caddy`, volumen `emoscope-data` para SQLite y `restart: unless-stopped`.
- **Seguridad:** SSH con llave ed25519 dedicada, `PasswordAuthentication no`,
  `PermitRootLogin prohibit-password`, UFW solo 22/80/443.
- **Secretos:** `DROPLET_HOST`, `DROPLET_USER`, `DROPLET_SSH_KEY` en GitHub
  Secrets; `DEPLOY_ENABLED=true`; `GHCR_READ_TOKEN` opcional (se usa
  `GITHUB_TOKEN` con `packages: read` si falta); credenciales de Resend en
  `/opt/emoscope/.env` (600).

## 8.2 Pipeline CI/CD

1. **Calidad:** `uv sync --locked --all-groups --extra frontend`;
   `pre-commit`; `ty check`; `pytest --cov --cov-fail-under=90`; contrato
   OpenAPI; comandos documentados.
2. **Docker:** depende de Calidad; `docker build`; smoke `/health`; verificación
   de `/api/v1/experiments` y `/experimentos`; `make docker-check`; validación
   de `docker-compose.prod.yml config -q`; publicación en GHCR con tag de SHA
   corto (no `latest`).
3. **Deploy:** depende de Docker y de `DEPLOY_ENABLED=true`; copia compose,
   `Caddyfile` y `deploy_remote.sh` por SCP; login temporal en GHCR; ejecuta
   `deploy_remote.sh deploy ghcr.io/javier-henao/emoscope:<sha>`; verifica la
   URL pública `/health`.

## 8.3 Operación y rollback

- Logs: `docker compose --env-file .env -f docker-compose.prod.yml logs -f emoscope`.
- Estado: `docker compose ... ps` y healthcheck cada 30 s.
- Rollback automático si el health check local falla durante el deploy;
  rollback manual probado con `bash deploy_remote.sh rollback`.
- Evidencia registrada en `RUNBOOK.md` §11: se ejecutó rollback de `083a718` a
  `2befbf4` con `/health` OK y se restauró la versión nueva mediante
  `workflow_dispatch`.

## 8.4 Estado actual del servicio

- `https://emoscope.javierhenao.com/health` → `200 OK`, `status: ok`.
- `https://emoscope.javierhenao.com/experimentos` → muestra los 3 runs.
- Email configurado con Resend en el Droplet; el formulario aparece en
  `/analisis/{id}/email`.
- `MODEL_CARD.md` y `RUNBOOK.md` están en la raíz del repositorio.
- `main` tiene `Calidad`, `Docker` y `Deploy` en verde.

# 9. Modelo, ética y licencia

- Código: MIT; autores Daniela Olave, Jorge Gutiérrez y Javier Henao.
- Pesos de `pysentimiento`/RoBERTuito/TASS: académicos, de investigación y **no comerciales**; no se usa en producción comercial.
- El modelo real se entrenó con tuits en español, no con reseñas de clientes.
- Evaluación local: 60 comentarios sintéticos; candidato `sensible-055` con
  recall urgente 0,824 < 0,85; subgrupos `app` y clientes nuevos con 0,667.
- El proxy NPS no es NPS oficial; la ola demo es sintética (n=24, kappa 0,473 <
  0,60); se requiere ola real y muestra real anonimizada.
- Límites del enmascarado: nombres sin marcador, alias, direcciones sin palabra
  clave y documentos alfanuméricos pueden escaparse; se documentan en
  `privacy.py` y Model Card.
- No se usan datos reales en el repositorio ni se versionan pesos.

# 10. Conclusiones y trabajo futuro

**Logros:**

- MVP funcional de extremo a extremo con API, UI accesible, Streamlit opcional,
  SQLite, exportación, email, Radar y MLflow.
- Integración real y demostrada de Hugging Face/RoBERTuito con modo demo
  determinista y carga única en el lifespan.
- Calidad verificable: 746 pruebas, 94,85 % de cobertura, CI/CD en verde.
- Despliegue público reproducible con Docker, Caddy, GHCR, Droplet y rollback
  probado.
- Documentación extensa: M2, Model Card, contrato, auditoría, RUNBOOK y guía de
  repaso.

**Trabajo futuro:**

1. Benchmark real de Transformers (`scripts/benchmark.py` y latencia p95/lote 500).
2. Muestra real anonimizada de 200–300 comentarios con doble anotación y kappa.
3. Ola real de encuesta NPS y validación del proxy.
4. Re-ejecutar MLflow con modelo real y decidir promoción según umbrales.
5. Autenticación, multiusuario, PostgreSQL, monitoreo de deriva y backups.
6. Despliegue con HTTPS y observabilidad avanzada si se lleva a producción.

# 11. Anexos

## Anexo A. Comandos de reproducción

```bash
make dev          # uv sync --all-groups --extra frontend + hooks
make check        # Ruff, formato, ty y 746 pruebas
make test-cov     # cobertura con umbral 90 %
make audit        # estructura, contrato, 200+ pruebas y comandos
make commands     # docs/COMANDOS sincronizado
make pre-commit   # higiene, Ruff y uv-lock
make stack        # API 8000 + Streamlit 8501 + MLflow 5050
make docker-check # build + smoke test /health en puerto 8001
make experiments  # 3 runs y Model Registry (requiere MLflow activo)
make pdf          # regenera M2 PDF
make docx         # regenera M2 Word
make informe      # genera este informe Word con branding UAO
```

## Anexo B. Variables de entorno principales

| Variable | Default | Uso |
|---|---|---|
| `EMOSCOPE_MODEL_MODE` | `demo` | `demo` o `transformers` |
| `EMOSCOPE_EMOTION_MODEL_ID` | `pysentimiento/robertuito-emotion-analysis` | Modelo de emoción |
| `EMOSCOPE_SENTIMENT_MODEL_ID` | `pysentimiento/robertuito-sentiment-analysis` | Modelo de sentimiento |
| `EMOSCOPE_URGENT_EMOTION_THRESHOLD` | `0.70` | Umbral de enojo |
| `EMOSCOPE_URGENT_SENTIMENT_THRESHOLD` | `0.70` | Umbral de sentimiento negativo |
| `EMOSCOPE_MAX_TEXT_LENGTH` | `2000` | Caracteres por comentario |
| `EMOSCOPE_MAX_BATCH_ROWS` | `500` | Filas por CSV |
| `EMOSCOPE_MAX_UPLOAD_BYTES` | `10485760` | Límite de subida |
| `EMOSCOPE_DATABASE_PATH` | `data/emoscope.sqlite3` | SQLite local |
| `EMOSCOPE_RETENTION_DAYS` | `90` | Retención del historial |
| `EMOSCOPE_PUBLIC_BASE_URL` | `http://127.0.0.1:8000` | URL para enlaces |
| `EMOSCOPE_EMAIL_ENABLED` | `false` | Activa Resend |
| `EMOSCOPE_RESEND_API_KEY` | vacío | API key local/Droplet; nunca en Git |
| `DOMAIN` | `emoscope.javierhenao.com` | Dominio de Caddy en producción |
| `EMOSCOPE_IMAGE` | `ghcr.io/javier-henao/emoscope:<sha>` | Imagen de producción |
| `DROPLET_HOST` | secreto | IP del Droplet |
| `DROPLET_USER` | `root` | Usuario SSH de deploy |
| `DROPLET_SSH_KEY` | secreto | Llave privada de deploy |
| `DEPLOY_ENABLED` | variable | Habilita el job Deploy |

## Anexo C. Endpoints principales

| Método | Ruta | Uso |
|---|---|---|
| POST | `/api/v1/predict` | Predicción individual JSON |
| POST | `/api/v1/predict/batch` | Lote CSV `id,text` |
| GET | `/api/v1/health` y `/health` | Salud y estado del modelo |
| GET | `/api/v1/stats` | Totales por emoción/sentimiento |
| GET | `/api/v1/analyses?limit=20` | Historial reciente JSON |
| GET | `/api/v1/experiments` | Evidencia de runs MLflow |
| GET | `/docs` | Swagger UI |
| GET | `/` | Dashboard UI Jinja |
| GET | `/analizar` | Formulario de análisis |
| GET | `/historial` | Historial paginado |
| GET | `/analisis/{id}` | Detalle |
| GET | `/analisis/{id}/email` | Formulario de email |
| GET | `/relacionamiento` | Radar de Relación |
| GET | `/experimentos` | Página de experimentos |
| GET | `/modelo` | Modelo y licencia |
| GET | `/history/export.csv` | Exportación CSV |

## Anexo D. Preguntas frecuentes de sustentación

| Pregunta | Respuesta breve |
|---|---|
| ¿Por qué modo demo en la URL pública? | Droplet de 2 GB; demo es determinista y liviano; RoBERTuito está disponible con `--extra ml` y probado localmente; está declarado en `/health`, Model Card y RUNBOOK. |
| ¿Por qué `uv.lock` fija dependencias? | Versiones exactas y hashes; Docker usa `uv sync --frozen --no-dev --no-cache`; CI usa `uv sync --locked`; pre-commit ejecuta `uv-lock`. |
| ¿Por qué el modelo se carga en `lifespan`? | Una sola carga al arrancar, sin descargar ni recargar en cada petición; `/health` puede reportar `degraded` y `/predict` 503. |
| ¿Cómo responde la API ante vacío? | Pydantic rechaza `""` con 422; espacios se rechazan en servicio con 422 (v1) o 400 (legacy); CSV vacío 422/400 UI; nunca 500. |
| ¿Por qué no usaron un LLM? | La tarea es clasificación explicable y auditable; un LLM añade coste, latencia, alucinación y dificultad de evaluación. |
| ¿Cuál es el límite del candidato? | Recall urgente 0,824 < 0,85; muestra sintética de 60; subgrupos `app`/nuevos con 0,667; no es promoción comercial validada. |
| ¿El Radar es NPS oficial? | No; es un proxy de recomendación. La ola demo sintética tiene kappa 0,473 < 0,60; la ola real está pendiente. |
| ¿Cómo se protegen los secretos? | GitHub Secrets, `.env` del Droplet 600 y `.gitignore`; pruebas de secretos; token GHCR opcional; nunca en imagen/repo. |
| ¿Cómo se hace rollback? | `deploy_remote.sh deploy` guarda `.previous_image`; si falla `/health` restaura la anterior; `rollback` manual probado y registrado en RUNBOOK §11. |
| ¿Qué pasa si falla una prueba? | `Docker` depende de `Calidad` y `Deploy` de `Docker`; no se publica imagen ni se cambia la URL. |

## Anexo E. Lista de capturas incluidas

1. `figures/informe/home.jpg` — dashboard público.
2. `figures/informe/analizar.jpg` — formulario de análisis.
3. `figures/informe/detalle.jpg` — detalle de análisis urgente.
4. `figures/informe/historial.jpg` — historial paginado.
5. `figures/informe/relacionamiento.jpg` — Radar de Relación.
6. `figures/informe/experimentos.jpg` — página de experimentos.
7. `figures/informe/modelo.jpg` — modelo y licencia.
8. `figures/informe/email.jpg` — formulario de email.
9. `figures/informe/docs.jpg` — Swagger público.
10. `figures/informe/health.jpg` — `/health` público.
11. `figures/informe/mlflow.jpg` — MLflow local con 3 runs.
12. `figures/informe/streamlit.jpg` — Streamlit local.
13. `figures/informe/hf_flow.jpg` — flujo de inferencia Hugging Face.
14. `figures/pipeline.png` — pipeline general.
15. `figures/gantt.png` — cronograma y Gantt.
16. `experiments/comparison.png` — comparación de runs.
17. `experiments/sensible-055/confusion_sentiment.png` — matriz de sentimiento.
18. `experiments/sensible-055/confusion_emotion.png` — matriz de emoción.
