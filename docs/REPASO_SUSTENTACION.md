# EmoScope — Documento de repaso para la sustentación

**Fecha:** 2026-12-14  
**Repositorio:** <https://github.com/javier-henao/emoscope> (privado)  
**Rama principal:** `main` (verificar último commit con `git log -1 --oneline`; al corte inicial `bfec790`)  
**Servicio público:** <https://emoscope.javierhenao.com>  
**API pública (Swagger):** <https://emoscope.javierhenao.com/docs>  
**Equipo:** Daniela Olave Alarcón, Jorge Enrique Gutiérrez Ramírez, Javier Henao Hernández  
**Curso:** Desarrollo de Proyectos de Inteligencia Artificial · Módulo 4 · UAO 2026-6B

> **Nota sobre las imágenes:** este documento usa rutas relativas a `docs/`
> (`./figures/...`, `./experiments/...`). Cuando el archivo se copie a
> `docs/REPASO_SUSTENTACION.md`, las imágenes se renderizan directamente en
> GitHub o en un visor Markdown. También incluye diagramas Mermaid que se
> renderizan en GitHub.

---

## 0. Cómo usar este documento

- **Sección 1:** pitch de 60 segundos y resumen ejecutivo.
- **Secciones 2–4:** problema, repositorio y todos los servicios usados.
- **Sección 5:** arquitectura, flujos y diagramas.
- **Sección 6:** estado verificado del despliegue y evidencias.
- **Sección 7:** explicación funcional de cada componente.
- **Sección 8:** guion de la demo de 10 minutos.
- **Sección 9:** respuestas a las preguntas del banco de defensa y preguntas frecuentes.
- **Sección 10:** explicación detallada del Módulo 4 (Docker, CI/CD, Droplet, HTTPS, rollback).
- **Secciones 11–15:** modelo, ética, licencia, reproducibilidad local, glosario, checklist y anexos.

---

## 1. Resumen ejecutivo y pitch de 60 segundos

**Pitch:**

> EmoScope es una plataforma web que convierte comentarios de clientes en español
> en una señal operativa: sentimiento, emoción, urgencia explicable e historial
> priorizado. El agente de servicio al cliente ve primero las quejas urgentes y
> el jefe de experiencia consulta patrones y un Radar de Relación como proxy de
> recomendación. Usa modelos preentrenados de `pysentimiento`/RoBERTuito, no
> entrena desde cero, protege la PII y deja la decisión final a una persona.
> Está desplegada en `https://emoscope.javierhenao.com`, con CI/CD en GitHub
> Actions, imagen en GHCR, Droplet con Docker/Caddy y un `RUNBOOK.md` con
> rollback probado.

**Lo que ya está demostrado:**

- MVP funcional de extremo a extremo: API JSON, UI Jinja mobile-first, cliente
  Streamlit opcional, SQLite, exportación CSV, email manual con Resend y Radar
  de Relación.
- **746 pruebas** en verde y **94,85 %** de cobertura (umbral 90 %).
- CI/CD en verde: jobs `Calidad`, `Docker` y `Deploy`.
- URL pública con HTTPS y `/health` en verde.
- Rollback real probado entre dos imágenes de GHCR.
- MLflow con 3 runs comparables y versión 1 registrada con alias `candidate` y
  `Production` (académico/de demo, no promoción comercial validada).
- Documentación M2, Model Card, contrato OpenAPI, auditoría, RUNBOOK y guías de
  equipo.

---

## 2. Problema, usuarios y propuesta de valor

| Elemento | Definición |
|---|---|
| Problema | Las empresas reciben comentarios en varios canales; leerlos todos es lento y las quejas urgentes compiten con comentarios de baja prioridad. |
| Decisión que mejora | **Qué comentario revisar primero**. |
| Usuario principal | Agente de servicio al cliente. |
| Usuario secundario | Jefe de experiencia / responsable de relacionamiento. |
| Usuario técnico | Equipo que mantiene el pipeline, las pruebas y la trazabilidad. |
| Propuesta | Priorizar comentarios en español con sentimiento, emoción y regla de urgencia explicable; no responder automáticamente ni sancionar. |
| Fuera de alcance M2 | Entrenamiento desde cero, fine-tuning, LLM generativo, multiusuario/login, integraciones en vivo, producción comercial. |

La línea base de negocio (1.200 comentarios/mes, 3 min por triage, 36 h de
primera respuesta) es una **hipótesis de trabajo** hasta tener datos reales; por
eso el M2 exige muestra real anonimizada y etiquetado con dos anotadores.

---

## 3. Qué incluye el repositorio

### 3.1 Estructura de alto nivel

```text
EmoScope/
├── README.md                    # Producto, inicio rápido, API, estado y docs
├── CONSTITUTION.md              # Verdad central: decisiones, arquitectura y gobernanza
├── AGENTS.md                    # Reglas para asistentes LLM/agentes
├── CONTRIBUTING.md              # Flujo de contribución y entorno
├── MODEL_CARD.md                # Model Card en la raíz (checklist Módulo 4)
├── RUNBOOK.md                   # Despliegue, operación, logs y rollback
├── Caddyfile                    # Proxy inverso HTTPS para producción
├── docker-compose.yml           # Compose de desarrollo (SQLite local)
├── docker-compose.prod.yml      # Compose de producción: API + Caddy
├── Dockerfile                   # Imagen multi-stage, no-root y healthcheck
├── Makefile                     # Comandos vivos del proyecto
├── pyproject.toml               # Dependencias, extras, Ruff, ty, pytest y cobertura
├── uv.lock                      # Versiones exactas y hashes de dependencias
├── src/emoscope/                # Código de la aplicación
│   ├── config.py                # Settings con pydantic-settings
│   ├── domain.py                # Entidades y enums (Analysis, Sentiment, Emotion)
│   ├── service.py               # Caso de uso: analizar, privacidad, persistir
│   ├── inference.py             # DemoAnalyzer y TransformersAnalyzer
│   ├── urgent.py                # Regla de urgencia explicable
│   ├── privacy.py               # Enmascarado de PII
│   ├── csv_ingest.py            # Validación de CSV y comentarios pegados
│   ├── language.py              # Detección de idioma español con Lingua
│   ├── repository.py            # SQLite, paginación, filtros, NPS y entregas
│   ├── history_export.py        # Exportación CSV segura
│   ├── emailer.py               # Resend, rate limit, idempotencia
│   ├── evaluation.py            # Métricas, subgrupos y latencia sin sklearn
│   ├── mlflow_model.py          # Modelo pyfunc registrable
│   ├── model_card.py            # Fichas de modelos y licencia
│   ├── insights/                # Radar de Relación, NPS, proxy y estadística
│   └── api/
│       ├── contracts.py         # Contrato Pydantic/OpenAPI v1
│       ├── routes.py            # Endpoints JSON v1 y alias legados
│       ├── errors.py            # Códigos y traducción a HTTP
│       ├── app.py               # Composición, lifespan, seguridad
│       └── ui/                  # UI Jinja server-side y Radar
├── frontend/streamlit_app.py    # Cliente Streamlit que solo consume HTTP
├── templates/                   # Páginas HTML: inicio, analizar, historial, detalle, email, experimentos, modelo, Radar
├── static/                      # CSS, fuentes locales, tema.js, relationship.js, ejemplos
├── tests/                       # 746 pruebas AAA
├── scripts/                     # Auditoría, contrato, experimentos, benchmark Radar, PDF/Word, deploy
├── docs/                        # M2, Model Card, MLflow, auditoría, contrato, comandas, figuras
│   ├── experiments/             # Evidencia MLflow, matrices, proxy NPS y benchmark Radar
│   ├── figures/                 # Pipeline, Gantt, portada y banner UAO
│   └── openapi.json             # Contrato OpenAPI generado
├── specs/                       # Especificaciones Spec Kit 001 y 002
├── data/evaluation/             # Muestra sintética etiquetada (60 filas)
├── .github/workflows/           # CI/CD y sincronización de labels
└── .specify/                    # Constitución y plantillas de Spec Kit
```

### 3.2 Archivos que más se preguntan

| Archivo | Qué explica |
|---|---|
| `src/emoscope/api/contracts.py` | Fuente del contrato público: `PredictRequest`, `PredictionResponse`, `HealthResponse`, etc. |
| `src/emoscope/api/app.py` | `create_app`, middleware de seguridad, `lifespan` y carga única del modelo. |
| `src/emoscope/inference.py` | `DemoAnalyzer` determinista y `TransformersAnalyzer` con pipelines de Hugging Face. |
| `src/emoscope/service.py` | Flujo análisis → urgencia → privacidad → persistencia. |
| `src/emoscope/urgent.py` | Regla de urgencia con motivo auditable. |
| `src/emoscope/privacy.py` | Enmascarado de correos, teléfonos, nombres, direcciones y cédulas. |
| `src/emoscope/insights/relationship.py` | Radar de Relación: segmentos, Fisher, Wilson, tendencias, riesgo. |
| `src/emoscope/insights/survey_validation.py` | Validación de encuesta NPS: brecha pareada, IC, kappa, matriz. |
| `scripts/run_experiments.py` | 3 runs MLflow, comparación, candidato y registro. |
| `scripts/deploy_remote.sh` | Deploy por SSH con health check y rollback automático. |
| `Dockerfile` | Imagen multi-stage, sin root, sin dev, sin caché de uv. |
| `.github/workflows/ci.yml` | Calidad, Docker, publicación GHCR y deploy por SSH. |
| `RUNBOOK.md` | Procedimiento operativo completo. |
| `docs/MODEL_CARD.md` | Modelos, licencia, métricas, sesgos y límites. |

### 3.3 Diagrama de pipeline

![Pipeline de EmoScope](./figures/pipeline.png)

### 3.4 Cronograma y ruta crítica

![Cronograma y Gantt](./figures/gantt.png)

---

## 4. Todos los servicios y tecnologías usados

### 4.1 Aplicación y runtime

| Servicio / tecnología | Uso | Evidencia |
|---|---|---|
| **Python 3.13** | Lenguaje y runtime (`requires-python >=3.13`) | `pyproject.toml`, `.python-version` |
| **uv** | Gestión de entornos, dependencias, lock y ejecución | `uv.lock`, `make dev`, Dockerfile |
| **FastAPI** | API JSON v1 y montaje de UI Jinja | `src/emoscope/api/` |
| **Uvicorn** | Servidor ASGI | `make run`, Dockerfile |
| **Pydantic v2 / pydantic-settings** | Validación de contrato y configuración por entorno | `contracts.py`, `config.py` |
| **Jinja2** | UI server-side mobile-first | `templates/` |
| **SQLite** | Persistencia local de análisis, entregas y NPS | `repository.py`, volumen Docker |
| **Lingua Language Detector** | Detección de idioma español | `language.py` |
| **Resend** | Envío manual de informes/respuestas por email | `emailer.py`, `docs/EMAIL.md` |
| **Streamlit** | Cliente opcional que solo consume HTTP | `frontend/streamlit_app.py` |
| **httpx** | Cliente HTTP de Streamlit y pruebas | `frontend/streamlit_app.py`, `tests/` |
| **python-multipart** | Subida de archivos CSV | `routes.py` |
| **email-validator** | Validación de direcciones de email | `config.py` |

### 4.2 IA, datos y experimentación

| Servicio / tecnología | Uso | Evidencia |
|---|---|---|
| **Hugging Face / pysentimiento** | Pesos preentrenados `robertuito-emotion-analysis` y `robertuito-sentiment-analysis` | `inference.py`, `model_card.py` |
| **RoBERTuito** | Modelo base español para sentimiento y emoción | `docs/MODEL_CARD.md` |
| **DemoAnalyzer (léxico local)** | Modo determinista para demo, pruebas y CI sin descargar pesos | `inference.py` |
| **MLflow 3.18.x** | Tracking local, 3 runs, artefactos, métricas y Model Registry | `docs/MLFLOW.md`, `mlruns/` local |
| **pandas** | Procesamiento de tabla de comparación y predicciones | `scripts/run_experiments.py` |
| **matplotlib** | Gráficas de comparación y matrices de confusión | `docs/experiments/` |
| **pypdf / python-docx / reportlab** | Generación y verificación de M2 en PDF/Word | `scripts/build_m2_*.py` |
| **TASS 2020 / EmoEvent** | Datos de entrenamiento originales de los modelos (no versionados) | Model Card y licencia |

### 4.3 Infraestructura, despliegue y operación

| Servicio / tecnología | Uso | Evidencia / configuración |
|---|---|---|
| **DigitalOcean Droplet** | Servidor Ubuntu 24.04 LTS, 2 GB RAM, 1 vCPU, 50 GB SSD | `161.35.227.75`, ~USD 12/mes; destruir al terminar |
| **Docker Engine 29.10.2** | Contenedor de la API y de Caddy | `Dockerfile`, `docker-compose.prod.yml` |
| **Docker Compose v5.8.1** | Orquestación de API + Caddy + volumen SQLite | `docker-compose.yml`, `docker-compose.prod.yml` |
| **Caddy 2** | Proxy inverso y HTTPS automático | `Caddyfile`, contenedor `caddy` |
| **Let's Encrypt** | Certificado TLS para `emoscope.javierhenao.com` | Emitido automáticamente por Caddy |
| **Cloudflare DNS** | Registro A `emoscope → 161.35.227.75` (DNS only) | `dig emoscope.javierhenao.com` |
| **SSH con llave ed25519** | Acceso al Droplet y deploy desde GitHub Actions | `~/.ssh/emoscope_deploy`, secreto `DROPLET_SSH_KEY` |
| **UFW** | Firewall: solo 22, 80 y 443 | `ufw status` |
| **GitHub** | Repositorio privado, issues, PRs, releases, labels y CODEOWNERS | <https://github.com/javier-henao/emoscope> |
| **GitHub Actions** | CI/CD: `Calidad`, `Docker`, `Deploy` | `.github/workflows/ci.yml` |
| **GitHub Container Registry (GHCR)** | Imagen privada versionada por SHA `ghcr.io/javier-henao/emoscope:<sha>` | Job `Docker`, publicación solo en `main` |
| **GitHub Secrets y Variables** | `DROPLET_HOST`, `DROPLET_USER`, `DROPLET_SSH_KEY`, `DEPLOY_ENABLED=true`; `GHCR_READ_TOKEN` opcional | Settings del repo; nunca en Git |

### 4.4 Calidad, desarrollo y herramientas de agentes

| Herramienta | Uso |
|---|---|
| **pytest + pytest-cov** | 746 pruebas AAA, cobertura 94,85 %, umbral 90 % |
| **Ruff** | Lint y formato (`line-length=100`, comillas dobles) |
| **ty** | Verificación de tipos |
| **pre-commit** | Higiene, Ruff y `uv-lock` |
| **GitHub CLI (`gh`)** | Issues, PRs, runs, secretos, variables y publicación |
| **Spec Kit** | Especificaciones `specs/001` y `specs/002` |
| **Engram** | Memoria persistente del proyecto entre sesiones |
| **Guardian Angel (GGA)** | Revisión de archivos staged; `AGENTS.md` como reglas |
| **OpenCode** | Agente y entorno de desarrollo |
| **Context7** | Documentación actual de librerías (FastAPI, Lingua, Resend, etc.) |
| **MDN** | Consultas de CSS/Web (`color-scheme`, `light-dark`, `localStorage`) |
| **Firecrawl / OWASP** | Referencias de CSP, cabeceras HTTP y CSRF |
| **GitHub MCP** | Consultas de solo lectura al repositorio |

**No se usaron en el producto:** LLM generativo/API de OpenAI/Gemini, gRPC/Protobuf, Railway (solo se evaluó como alternativa; la entrega usa Droplet), Hex, bases NoSQL, servicio de email distinto a Resend.

### 4.5 Servicios en la URL pública vs. locales

| Servicio | Dónde corre | URL / acceso |
|---|---|---|
| API + UI Jinja + Swagger | Droplet, contenedor `emoscope` | `https://emoscope.javierhenao.com/`, `/health`, `/docs` |
| Proxy HTTPS | Droplet, contenedor `caddy` | Puertos 80/443 |
| SQLite persistente | Volumen Docker `emoscope-prod_emoscope-data` | `/app/data/emoscope.sqlite3` |
| Email | Droplet, llamada saliente a Resend | `EMOSCOPE_EMAIL_ENABLED=true` en `.env` del Droplet |
| MLflow | Local (no público) | `http://127.0.0.1:5050` con `make stack` |
| Streamlit | Local (opcional) | `http://127.0.0.1:8501` |
| GHCR | GitHub Packages privado | `ghcr.io/javier-henao/emoscope:bfec790` |

---

## 5. Arquitectura y flujos

### 5.1 Arquitectura lógica

```mermaid
flowchart LR
    U[Cliente / navegador] -->|HTTPS| C[Caddy 443/80]
    C -->|HTTP interno 8000| A[FastAPI + Jinja]
    A --> S[EmoScopeService]
    S --> I[TextAnalyzer\nDemo o Transformers]
    S --> R[Regla de urgencia]
    S --> P[Enmascarado PII]
    S --> D[(SQLite\nvolumen Docker)]
    A --> RA[Radar de Relación]
    RA --> D
    A --> E[Resend email]
    ST[Streamlit local] -->|HTTP| A
    M[MLflow local] --- DOC[docs/experiments]
    DOC --> A
```

### 5.2 Flujo de una análisis

```mermaid
sequenceDiagram
    participant U as Usuario
    participant API as FastAPI/Jinja
    participant S as EmoScopeService
    participant I as Analyzer
    participant P as Privacy
    participant DB as SQLite
    U->>API: POST /analyze o /api/v1/predict
    API->>S: analyze_text(text)
    S->>S: valida texto, longitud e idioma
    S->>I: predict(text)
    I-->>S: sentimiento, emoción, scores
    S->>S: decide_urgency()
    S->>P: redact_pii(text)
    S->>DB: guarda Analysis enmascarado
    DB-->>S: análisis persistido
    S-->>API: PredictionResponse
    API-->>U: JSON o redirección al detalle
```

### 5.3 Pipeline CI/CD y despliegue

```mermaid
flowchart LR
    dev[Push/PR a main] --> q[Calidad\npre-commit · ty · pytest · cobertura · OpenAPI · comandos]
    q --> d[Docker\nbuild · smoke /health · /experimentos · compose config]
    d -->|push main o workflow_dispatch| g[Publicar imagen\nghcr.io/javier-henao/emoscope:sha]
    d -->|DEPLOY_ENABLED=true| dep[Deploy SSH\ncopia compose/Caddy/script]
    g --> dep
    dep --> drop[Droplet /opt/emoscope\ndocker compose pull/up]
    drop --> health{curl /health local y público}
    health -->|OK| live[URL pública con Caddy + TLS]
    health -->|falla| rb[Rollback a .previous_image]
```

### 5.4 Flujo de rollback

```mermaid
flowchart TD
    A[Deploy nueva imagen] --> B[Guardar imagen actual en .previous_image]
    B --> C[docker compose pull + up -d]
    C --> D{/health local OK?}
    D -->|sí| E[.current_image = nueva\nDeploy OK]
    D -->|no| F[Restaurar .previous_image\ncompose up -d]
    F --> G{/health OK?}
    G -->|sí| H[Rollback OK\nexit 1 para avisar del incidente]
    G -->|no| I[Intervención manual + logs]
```

### 5.5 Evidencia de experimentos

![Comparación de runs MLflow](./experiments/comparison.png)

**Matriz de confusión del candidato (sentimiento):**

![Matriz de confusión sentimiento](./experiments/sensible-055/confusion_sentiment.png)

**Matriz de confusión del candidato (emoción):**

![Matriz de confusión emoción](./experiments/sensible-055/confusion_emotion.png)

---

## 6. Estado verificado del despliegue y evidencias

**Al corte (2026-12-14):**

| Elemento | Estado |
|---|---|
| `main` | `bfec790` |
| URL pública | `https://emoscope.javierhenao.com` |
| `/health` público | `200 OK`; `status: ok`, `model_mode: demo`, `models: ["demo-lexicon-0.1"]` |
| `/docs` (Swagger) | `200 OK` |
| `/experimentos` | Muestra los 3 runs (`baseline-070`, `sensible-055`, `conservadora-085`) |
| `/api/v1/experiments` | Devuelve los 3 runs y el candidato |
| Imagen desplegada | `ghcr.io/javier-henao/emoscope:bfec790` |
| Imagen anterior | `ghcr.io/javier-henao/emoscope:083a718` |
| CI/CD `main` | `Calidad`, `Docker`, `Deploy` en verde |
| Pruebas | **746** en verde |
| Cobertura | **94,85 %** (umbral 90 %) |
| MLflow local | 3 runs, versión 1 de `emoscope-analyzer`, alias `candidate` y `Production` académico |
| Email | Configurado con Resend en el Droplet; formulario visible en `/analisis/{id}/email` |
| Rollback | Probado entre `083a718` y `2befbf4`, restaurado y documentado en `RUNBOOK.md` §11 |
| Issue #4 | Cerrado |
| PRs abiertos | Ninguno |
| Droplet | Ubuntu 24.04, 2 GB, Docker 29.10.2, Compose v5.8.1, UFW 22/80/443, SSH solo llave |

**Checklist Módulo 4 adaptado a EmoScope:**

- [x] Imagen publicada por CI en GHCR con tag de SHA corto (no `latest`).
- [x] URL pública con HTTPS y `/health` en verde.
- [x] Pipeline CI/CD en verde sobre `main`.
- [x] `RUNBOOK.md` en la raíz con deploy, rollback probado, logs y health check.
- [x] `MODEL_CARD.md` en la raíz.
- [x] MLflow con 3 runs y modelo con alias `Production` académico documentado.
- [x] Cero credenciales o pesos `.h5` en Git.
- [x] ≥ 10 pruebas pasando con `make check` (746).
- [x] Streamlit consume la API por HTTP; la UI Jinja no importa el modelo.
- [x] Servicio autónomo con `restart: unless-stopped` y healthcheck.

---

## 7. Funcionalidades explicadas

### 7.1 Análisis y contrato API

- `POST /api/v1/predict` y alias `/predict`: `PredictRequest{text (1..2000), id (<=64)}`.
- `POST /api/v1/predict/batch`: CSV `id,text`, máximo 500 filas, 10 MB, UTF-8/BOM,
  detección de duplicados y filas inválidas.
- `GET /api/v1/health` y `/health`: estado, versión, contrato, modo, modelo activo.
- `GET /api/v1/stats`: totales por emoción/sentimiento.
- `GET /api/v1/analyses?limit=1..100`: historial reciente JSON.
- `GET /api/v1/experiments`: evidencia versionada de MLflow para UI.
- Alias legados (`/api/analyze`, `/api/batch`, `/api/stats`, `/api/analyses`)
  conservados con `deprecated=True`; `/api/analyze` mantiene HTTP 400 en
  validación de servicio.
- Errores: 422/400 entrada inválida, 413 tamaño, 503 modelo no disponible, 500
  fallo no controlado (sin traza al cliente). `X-Request-ID` en todas las
  respuestas.

### 7.2 Modelos e inferencia

- **Modo `demo` (por defecto):** `DemoAnalyzer` con léxico determinista
  `demo-lexicon-0.1`; ideal para CI, pruebas y Droplet de 2 GB.
- **Modo `transformers`:** `TransformersAnalyzer` carga dos pipelines de
  Hugging Face en `lifespan`:
  - `pysentimiento/robertuito-sentiment-analysis`
  - `pysentimiento/robertuito-emotion-analysis`
- El modelo se carga una sola vez; si falla, `/health` queda `degraded` y
  `/predict` responde 503.
- Se probó localmente con `transformers 5.27.0` y `torch 2.15.0`: cargó ambos
  pipelines y clasificó frases positivas (`POS/joy`) y negativas (`NEG/anger`).
- El servicio público corre en modo demo por límite de RAM del Droplet de 2 GB y
  para evitar descargar ~870 MB de pesos; está declarado en `/health`, Model
  Card y RUNBOOK.

### 7.3 Regla de urgencia

Implementada en `src/emoscope/urgent.py`:

- Urgente si `emotion == anger` y `emotion_score >= urgente_emotion_threshold`
  **o** si `sentiment == NEG` y `sentiment_score >= urgente_sentiment_threshold`.
- Devuelve motivo legible: “Enojo y sentimiento negativo…”, “Enojo detectado…”,
  “Sentimiento negativo…” o “Sin señal de urgencia…”.
- Valores por defecto: `0,70/0,70`. El experimento `sensible-055` usó
  `0,55/0,55`.
- En el candidato actual, recall urgente = 0,824 y precisión = 0,824; no alcanza
  el objetivo de recall 0,85, por eso no se presenta como modelo validado para
  producción.

### 7.4 Privacidad y seguridad

- `privacy.py` enmascara correos, teléfonos colombianos, nombres con marcadores
  (`soy`, `me llamo`, `mi nombre es`), direcciones con palabras clave y cédulas
  de 6–15 dígitos.
- El texto se enmascara **antes** de guardar y se exporta ya enmascarado.
- Cabeceras: CSP, `X-Content-Type-Options`, `X-Frame-Options`,
  `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store`.
- Validación de `Origin` en formularios y token CSRF en acciones destructivas.
- `.env` está ignorado; `.env.example` solo tiene placeholders;
  `tests/test_secrets.py` verifica que no se filtren secretos.
- El email guarda solo metadatos enmascarados; nunca el correo crudo ni el
  cuerpo.

### 7.5 Historial, CSV y revisión

- SQLite con tablas `analyses`, `email_deliveries` y `nps_scores`.
- Historial paginado de 12 en 12, filtros por urgentes/pendientes/revisados y
  sentimiento, orden por recientes/prioridad.
- Exportación CSV con BOM UTF-8 y neutralización de fórmulas (`=`, `+`, `-`,
  `@`, tabulador, retorno).
- Marcar/desmarcar revisado; borrar revisados o todo con confirmación POST +
  CSRF.

### 7.6 Radar de Relación

- **Proxy de recomendación** (promotor, pasivo, detractor) calculado desde el
  texto; **no es NPS oficial**.
- Segmentos accionables, ciclo cerrado de detractores, causas con prueba exacta
  de Fisher (n ≥ 10), alerta de pico con intervalo de Wilson, tendencia por
  periodo, simulador de valor en riesgo y vista imprimible.
- Carga de encuesta `id,text,nps` para comparar nota real vs proxy: brecha con
  IC 95 % de diferencias pareadas, kappa de Cohen y matriz de confusión.
- Optimización de rendimiento: `fisher_greater` con `lgamma` y recurrencia;
  5.000 análisis pasan de ~3.903 ms a ~252 ms. SQL/cache queda como trabajo
  futuro.
- Validación real pendiente: la ola `demo` es sintética (`n=24`, kappa 0,473 <
  0,60); no se presenta como validada.

### 7.7 MLflow

- Experimento `emoscope-urgency-v1` con 3 runs sobre 60 comentarios sintéticos:
  - `baseline-070`: umbral 0,70 → recall urgente 0,294, precisión 1,000.
  - `sensible-055`: umbral 0,55 → recall 0,824, precisión 0,824, F1 0,824.
  - `conservadora-085`: umbral 0,85 → recall 0,000.
- Candidato `sensible-055`; versión 1 de `emoscope-analyzer` registrada con
  alias `candidate` y `Production` (solo despliegue académico/demo) y tags
  `validation=no-alcanza-recall`, `deployment=academic-demo`.
- Subgrupos: canal `app` y clientes nuevos tienen recall 0,667 frente a 1,000 en
  `web`/recurrentes.

### 7.8 Email

- Resend desactivado por defecto en desarrollo; activado en el Droplet con
  variables en `/opt/emoscope/.env` (permisos 600; nunca en Git).
- Envío manual desde `/analisis/{id}/email`: informe interno o respuesta al
  cliente.
- Consentimiento, CSRF, `Origin`, rate limit por hora, idempotencia por
  `send_id`, remitente verificado y metadatos enmascarados.

### 7.9 UI Jinja y Streamlit

- Jinja server-side, mobile-first 320/375/768/1440, sin JavaScript obligatorio;
  único script local `theme.js` para tema claro/oscuro/sistema.
- La navegación principal incluye **Inicio, Analizar, Historial, Relación,
  Experimentos, Modelo y API**; el enlace API abre Swagger en `/docs`. El footer
  conserva “Contrato HTTP” → `/docs`.
- Accesibilidad: skip link, foco visible, contraste, `prefers-reduced-motion`,
  tablas con `scope`, matriz del Radar con texto para lector de pantalla.
- Streamlit opcional solo consume HTTP (`EMOSCOPE_API_URL`), muestra navegación
  a Inicio, Analizar, Historial, Experimentos, Modelo, API/Swagger y MLflow;
  prueba con `AppTest` y verificación AST de que no importa `emoscope`, `torch`,
  `transformers` ni `pysentimiento`.

---

## 8. Demo en vivo en 10 minutos

> Regla de la clase: sin PowerPoint, sin terminal para la demo, datos ciegos,
> servicio autónomo (sin SSH para reiniciar).

### 8.1 Antes de entrar

```bash
# En la laptop, solo para preparar:
cd /Users/javierhenao/Desktop/EmoScope
make stack          # API 8000, Streamlit 8501, MLflow 5050
```

- Abrir pestañas:
  1. `https://emoscope.javierhenao.com/health`
  2. `https://emoscope.javierhenao.com/`
  3. `https://emoscope.javierhenao.com/analizar`
  4. `https://emoscope.javierhenao.com/relacionamiento`
  5. `https://emoscope.javierhenao.com/experimentos`
  6. `https://emoscope.javierhenao.com/modelo`
  7. `https://emoscope.javierhenao.com/docs` (también accesible desde el enlace **API** de la navegación principal)
  8. `http://127.0.0.1:5050` (MLflow local)
  9. `http://127.0.0.1:8501` (Streamlit local)
- Tener listo un comentario nuevo **no usado en desarrollo** (dato ciego), por
  ejemplo:
  - `"El técnico llegó antes de lo prometido y resolvió el problema, muchas gracias."`
  - `"Llevo tres días sin respuesta y mi pedido sigue incompleto; nadie atiende."`
- Tener listo para resiliencia: texto vacío/solo espacios y un CSV vacío.

### 8.2 Guion sugerido (10 min)

| Min | Bloque | Qué hacer / decir |
|---:|---|---|
| 0:00–0:50 | Salud | Abrir `/health`: `status: ok`, `model_mode: demo`, versión, contrato. Explicar que Caddy + healthcheck mantienen el servicio. |
| 0:50–2:00 | Problema y valor | Problema, usuario y decisión: qué comentario revisar primero; no es chatbot. |
| 2:00–4:00 | Ingesta e inferencia | Pegar el comentario ciego en `/analizar`; mostrar sentimiento, emoción, urgente/no urgente y motivo. Explicar la regla de urgencia. |
| 4:00–5:20 | Historial y privacidad | Abrir historial; mostrar paginación/filtros, revisión, exportación; señalar que el texto se enmascara y no se guarda crudo. |
| 5:20–6:20 | Resiliencia | Enviar vacío en Swagger `/docs` (HTTP 422) y comentario solo espacios; explicar que entrada inválida no produce 500. |
| 6:20–8:00 | MLflow y Model Card | Abrir `/experimentos` y MLflow local; mostrar 3 runs y por qué `sensible-055`; aclarar límites: 60 sintéticos, recall 0,824 < 0,85, alias `Production` académico. |
| 8:00–9:00 | Radar | Abrir `/relacionamiento`; explicar proxy (no NPS oficial), Fisher/Wilson, encuesta y kappa 0,473 sintética. |
| 9:00–9:40 | Streamlit/repo | Mostrar Streamlit apuntando a la API (solo HTTP) y repo/CI en verde. |
| 9:40–10:00 | Cierre | Reproducibilidad, Docker, CI/CD, rollback y límites honestos. Dejar 5 min para preguntas. |

### 8.3 Si algo falla

- Si MLflow local no abre: mostrar `/experimentos` (lee `docs/experiments`
  versionado e incrustado en la imagen).
- Si Streamlit falla: la UI principal Jinja sigue funcionando; Streamlit es
  opcional.
- Si el navegador no resuelve el dominio: usar datos móviles/hotspot; el DNS
  público ya tiene el registro.
- Si el contenedor se cae: no entrar por SSH durante la demo; el contenedor
  tiene `restart: unless-stopped` y healthcheck. Si persiste, mostrar logs o
  capturas y explicar el rollback del RUNBOOK.

---

## 9. Preguntas de la exposición y respuestas

### 9.1 SOFTWARE

#### 1. ¿Por qué `preprocess_img.py` está separado de `read_img.py`?

En EmoScope no hay archivos de imagen; el equivalente es la separación entre
ingesta/preprocesamiento y dominio/UI:

- `csv_ingest.py`: parseo y validación de CSV/pegado.
- `language.py`: detección de idioma.
- `privacy.py`: enmascarado de PII antes de persistir.
- `inference.py`: contrato `TextAnalyzer` y adaptadores `DemoAnalyzer` /
  `TransformersAnalyzer`.
- `service.py`: orquesta análisis, urgencia, privacidad y persistencia.
- `api/` y `templates/`: contrato HTTP y UI; la UI no importa el modelo.

**Por qué:** responsabilidad única, pruebas aisladas, posibilidad de cambiar el
analizador sin tocar UI/API, y privacidad garantizada antes de guardar. Se puede
mostrar `EmoScopeService.analyze_text()` y las pruebas de `csv_ingest`, `privacy`
y `service`.

#### 2. Muestra la prueba AAA que evita un tensor fuera de [0, 1]

En EmoScope no hay tensores de imagen; los scores de sentimiento y emoción se
validan en tres capas: `RawPrediction`, `Analysis` y `PredictionResponse`
(Pydantic `ge=0.0, le=1.0`).

```python
@pytest.mark.parametrize("score", [-0.1, 1.1, True, "0.5"])
def test_raw_prediction_invalid_score(score):
    # Arrange: score inválido
    # Act + Assert: el constructor rechaza antes de llegar a la API
    with pytest.raises(ValueError):
        RawPrediction(Sentiment.POS, score, Emotion.JOY, 0.5, "v")
```

También: `tests/test_domain.py::TestAnalysis::test_validates_sentiment_score_range`
y `test_validates_emotion_score_range` con `[-0.01, 1.01]`. Si la pregunta es
literal sobre tensores/imágenes: “en nuestro dominio los scores de salida son
equivalentes y se validan con `RawPrediction`/Pydantic y pruebas de rango”.

#### 3. ¿Cómo garantiza `uv.lock` que una dependencia no cambie en producción?

- `uv.lock` fija versiones exactas y hashes de dependencias directas y
  transitivas; no es un rango abierto.
- El Dockerfile ejecuta `uv sync --frozen --no-dev --no-cache`: instala lo que
  dice el lock, sin resolver nuevas versiones ni instalar dependencias de
  desarrollo; además elimina la caché de uv para no inflar la imagen.
- CI usa `uv sync --locked --all-groups --extra frontend`: falla si el lock no
  está sincronizado con `pyproject.toml`.
- `uv-lock` en pre-commit mantiene el lock sincronizado; no se usa `pip` ni
  `requirements.txt`.
- Cada imagen se etiqueta con el SHA corto del commit en `main`, así se despliega
  exactamente el lock revisado.

### 9.2 BACKEND

#### 1. ¿Qué valida Pydantic y cómo responde `/predict` ante un archivo vacío?

**Pydantic valida:**

- `PredictRequest.text`: `min_length=1`, `max_length=2000`.
- `PredictRequest.id`: opcional, `max_length=64`.
- `PredictionResponse`: scores `ge=0.0, le=1.0`.
- `HealthResponse`, `StatsResponse`, `ExperimentRun` y `CandidateDecision`.

**Respuestas ante vacío:**

- `/api/v1/predict` con `{"text": ""}` o sin `text` → **422** de Pydantic.
- `/api/v1/predict` con `{"text": "   "}` → Pydantic lo acepta (3 chars); el
  servicio lanza “El texto no puede estar vacío” y se traduce a **422**
  (`code: invalid_input`).
- `/api/v1/predict` sin cuerpo/JSON inválido → **422**.
- `/api/v1/predict/batch` con CSV vacío o `id,text` sin filas →
  `CsvValidationError` → **422**; en la UI `/batch` se muestra **400** amigable.
- El alias legado `/api/analyze` conserva **400** en validación de servicio.

```bash
curl -i -X POST https://emoscope.javierhenao.com/api/v1/predict \
  -H 'Content-Type: application/json' -d '{"text": ""}'
# HTTP/2 422
```

Pruebas: `tests/test_contract.py::TestPredictContract::test_predict_rejects_whitespace_with_422`,
`test_batch_v1_invalid_is_422`, `tests/test_api.py::test_api_empty_text`.

#### 2. ¿Qué aporta `.proto` frente a mandar una imagen en Base64 por JSON?

En EmoScope **no hay `.proto` ni gRPC** todavía: el contrato es REST/JSON y
multipart para CSV; gRPC está documentado como evolución futura.

- Un `.proto` define contrato binario tipado y genera clientes/servidores; gRPC
  aporta Protobuf compacto, HTTP/2, streaming y validación de esquema.
- JSON + Base64 agrega ~33 % de sobrecarga y codifica/decodifica el binario; para
  textos cortos y CSV el JSON/multipart es suficiente y más fácil de inspeccionar
  con Swagger.
- Para archivos binarios grandes (imágenes/audio) o streaming de alto volumen,
  gRPC/Protobuf sería más eficiente. En EmoScope el cuello de botella es la
  inferencia, no el transporte.
- Si la pregunta es literal sobre imágenes: “para imagen usaríamos multipart o
  gRPC con Protobuf; para nuestro texto/CSV mantenemos REST/JSON y documentamos
  gRPC como trabajo futuro”.

#### 3. ¿Dónde se carga el `.h5` y por qué no dentro de `predict()`?

En EmoScope no hay `.h5`; los pesos son de Hugging Face (`pysentimiento/robertuito-*`)
y se cargan en `TransformersAnalyzer._load()`:

- `get_analyzer(settings)` elige `DemoAnalyzer` o `TransformersAnalyzer` según
  `EMOSCOPE_MODEL_MODE`.
- `create_app()` define el `lifespan` de FastAPI y llama `analyzer.load()` **una
  sola vez al arrancar**; guarda `app.state.model_loaded`.
- `predict()` solo usa los pipelines ya cargados.
- **Por qué no en `predict()`:** evita descargar pesos y cargar modelos en cada
  request; reduce latencia/memoria; permite que `/health` reporte `degraded` y
  `/predict` devuelva 503 si el modelo no cargó, sin tumbar el proceso.
- En Docker modo demo, `DemoAnalyzer.load()` es no-op y `/health` reporta
  `models: ["demo-lexicon-0.1"]`; en transformers se cargan los dos pipelines.

Pruebas: `tests/test_contract.py::TestLifespan::test_model_loads_once` y
`test_model_unavailable_is_degraded_and_503`.

### 9.3 MLOPS

#### 1. ¿Por qué eligieron ese run en MLflow y no el baseline o el ViT?

No hay ViT en EmoScope; los tres runs comparables son:

| Run | Umbral | Recall urgente | Precisión urgente | F1 urgente |
|---|---|---:|---:|---:|
| `baseline-070` | 0,70 | 0,294 | 1,000 | 0,455 |
| `sensible-055` | 0,55 | 0,824 | 0,824 | 0,824 |
| `conservadora-085` | 0,85 | 0,000 | 0,000 | 0,000 |

Se eligió `sensible-055` porque maximiza F1/recall urgente y equilibra
precisión; `baseline-070` solo detecta 29,4 % de urgencias y `conservadora-085`
ninguna. **No cumple el recall objetivo 0,85** y la muestra es sintética; por eso
el alias `Production` es solo del despliegue académico/demo, con tags
`validation=no-alcanza-recall` y `deployment=academic-demo`. Si se pregunta por
un ViT: “no aplica a texto; el equivalente sería comparar RoBERTuito con otro
transformer en español, pendiente de evaluación real”.

#### 2. ¿Qué limitación ética y subgrupo débil declararon en `MODEL_CARD.md`?

- **Licencia/uso:** código MIT, pero pesos `pysentimiento`/RoBERTuito/TASS
  académicos y **no comerciales**; no usar en producción comercial sin
  autorización.
- **Dominio:** entrenados con tuits en español de TASS 2020, no con reseñas de
  clientes; pueden fallar con sarcasmo, ironía o lenguaje corporativo.
- **Muestra:** evaluación del proyecto con 60 comentarios sintéticos; no
  representa PQRS reales; el modelo real aún no se evalúa en datos del proyecto.
- **Subgrupo débil:** `sensible-055` tiene recall urgente **0,667** en canal
  `app` y clientes nuevos, frente a **1,000** en `web`/recurrentes; el promedio
  global esconde la brecha.
- **Otros:** proxy NPS no oficial (kappa 0,473 < 0,60 en ola sintética); falso
  negativo en queja urgente es costoso; revisión humana obligatoria; no
  diagnóstico clínico/legal/financiero.

#### 3. Si el contenedor falla tras un deploy hoy, ejecuta el rollback de tu `RUNBOOK.md`

El procedimiento está probado y documentado en `RUNBOOK.md` §6 y §11:

```bash
ssh -i ~/.ssh/emoscope_deploy root@161.35.227.75
cd /opt/emoscope
cat .current_image
cat .previous_image
bash deploy_remote.sh rollback
curl -fsS http://127.0.0.1:8000/health
curl -fsS https://emoscope.javierhenao.com/health
```

- `deploy_remote.sh deploy` guarda la imagen actual en `.previous_image`, descarga
  la nueva, levanta el contenedor y espera `/health`; si falla, restaura
  automáticamente la anterior.
- El rollback **no borra** el volumen SQLite `emoscope-data`.
- Evidencia real: se pasó de `083a718` a `2befbf4` con `/health` OK y se
  restauró `083a718` con `workflow_dispatch`; registrado en `RUNBOOK.md` §11.
- Regla de la clase: si no se sabe revertir, no se está listo para desplegar.

### 9.4 Preguntas frecuentes del Módulo 4 y de producto

| Pregunta | Respuesta corta |
|---|---|
| ¿Por qué el servicio público corre en modo demo? | Droplet de 2 GB; demo es determinista, liviano y sin descargar ~870 MB de pesos. RoBERTuito está disponible con `--extra ml` y se probó localmente; está declarado en `/health`, Model Card y RUNBOOK. |
| ¿Por qué Caddy? | Proxy inverso simple con HTTPS automático Let's Encrypt; API en puerto interno 8000, solo 80/443 público. |
| ¿Por qué multi-stage/no-root/sin dev? | Reproducibilidad, seguridad y tamaño; el Dockerfile usa `uv sync --frozen --no-dev --no-cache`, `USER appuser` y healthcheck. |
| ¿Por qué no `latest` en la imagen? | Se etiqueta con SHA corto del commit; el rollback puede volver a una imagen inmutable y exacta. |
| ¿Cómo se publica la imagen? | Job `Docker` tras `Calidad`; login con `GITHUB_TOKEN` (`packages: write`), push a GHCR privado solo en `main`/`workflow_dispatch`; deploy usa `GITHUB_TOKEN` con `packages: read` (o `GHCR_READ_TOKEN` si existe). |
| ¿Cómo se protegen los secretos? | GitHub Secrets (`DROPLET_*`), `.env` del Droplet con permisos 600 y nunca en Git; `tests/test_secrets.py`; verificación `git log -p`. |
| ¿Cómo se asegura HTTPS? | Let's Encrypt + Caddy; certificado emitido y renovado automáticamente; se verificó `https://emoscope.javierhenao.com/health`. |
| ¿Qué pasa si falla una prueba? | `Docker` depende de `Calidad`; no se construye/publica imagen; `Deploy` depende de `Docker`; la URL no cambia. |
| ¿El servicio se reinicia solo? | `restart: unless-stopped` + healthcheck cada 30 s; Caddy espera `service_healthy`; no hay que entrar por SSH durante la demo. |
| ¿Cuánto cuesta? | Droplet ~USD 12/mes (facturación por hora; crédito de USD 5); Cloudflare DNS/GitHub Free/GHCR privado dentro del límite; apagar/destruir Droplet al finalizar. |
| ¿Se puede usar en producción comercial? | No: pesos no comerciales, sin autenticación/multiusuario/HTTPS operativo para terceros, sin monitoreo de deriva ni muestra real validada. |
| ¿Qué falta? | Benchmark real de Transformers, muestra real anonimizada 200–300, evaluación real de RoBERTuito, ola real NPS, monitoreo/deriva, auth/multiusuario/PostgreSQL, deployment con monitoreo. |
| ¿Qué aporta Streamlit si ya está Jinja? | Valida el desacoplamiento: consume solo HTTP, no importa `emoscope` ni modelo; es cliente opcional de demostración. |
| ¿Cómo se procesan 500 comentarios? | `POST /api/v1/predict/batch`, CSV `id,text`, máximo 500 filas/10 MB; UI `/batch`; el protocolo de benchmark de 500 filas está definido en `docs/BENCHMARK.md` (medición real pendiente). |
| ¿Qué pasa con idiomas distintos al español? | Lingua detecta con confianza y se rechaza con 422/400; se aceptan anglicismos frecuentes. |
| ¿Hay autenticación? | No en el MVP; es una decisión de alcance. La API pública actual debe tratarse como demo académica. |
| ¿Cómo se garantiza la reproducibilidad? | `uv.lock`, Python 3.13, modo demo determinista, datos sintéticos, commits de modelos fijados, MLflow local, scripts versionados, Docker y CI. |

### 9.5 Frases que NO se deben decir

- “El modelo tiene 94,85 % de precisión.” → Es **cobertura de pruebas**, no accuracy.
- “El proxy es un NPS oficial.” → Es un **proxy de recomendación** orientativo.
- “La kappa del proxy es 0,95 y ya está validado.” → La ola demo tiene kappa
  **0,473** (< 0,60); 0,95 es calibración sintética.
- “El candidato cumple el objetivo de recall.” → Recall urgente **0,824** < 0,85.
- “Tenemos encuesta real.” → Solo hay ola sintética; la real está pendiente.
- “El benchmark de Transformers mide X ms.” → Aún no hay medición real; solo
  protocolo.
- “Los datos son reales.” → Son sintéticos; los datos reales no se versionan.
- “Está desplegado en producción comercial.” → Es un despliegue académico/demo,
  con pesos no comerciales y sin autenticación.

---

## 10. Módulo 4 en detalle: despliegue y operación

### 10.1 Requisitos de la clase

- Entregable: URL pública con `/health` en verde, pipeline CI/CD en verde,
  `RUNBOOK.md`, `MODEL_CARD.md` en la raíz, cero credenciales en el historial y
  otra persona puede desplegar sin ayuda.
- Sustentación: 15 minutos estrictos (10 demo + 5 preguntas individuales), sin
  PowerPoint, datos ciegos, defensa cruzada, servicio autónomo.
- Rúbrica SIGED: Módulo 1 25 %, Módulo 2 35 %, Módulo 3 25 %, Módulo 4 15 %;
  sustentación M4: 30 % demo end-to-end, 25 % arquitectura/CI-CD/reproducibilidad,
  25 % trazabilidad MLflow + Model Card, 20 % defensa individual.

### 10.2 Configuración del servidor

| Elemento | Valor |
|---|---|
| Proveedor | DigitalOcean |
| Droplet | Ubuntu 24.04 LTS, Basic, 2 GB RAM / 1 vCPU / 50 GB SSD |
| IP pública | `161.35.227.75` |
| Dominio | `emoscope.javierhenao.com` (registro A, Cloudflare DNS only) |
| Firewall | UFW: 22, 80, 443; puerto 8000 solo `127.0.0.1` |
| SSH | Llave ed25519 dedicada; password authentication deshabilitado; root solo llave |
| Docker | Engine 29.10.2 + Compose v5.8.1 |
| Proxy/TLS | Caddy 2 + Let's Encrypt |
| Directorio app | `/opt/emoscope` (`docker-compose.prod.yml`, `Caddyfile`, `.env`, `deploy_remote.sh`) |
| Servicio | `docker compose -f docker-compose.prod.yml up -d` |

### 10.3 Secretos y variables

| Nombre | Dónde vive | Uso |
|---|---|---|
| `DROPLET_HOST` | GitHub Actions Secret | IP del Droplet |
| `DROPLET_USER` | GitHub Actions Secret | `root` |
| `DROPLET_SSH_KEY` | GitHub Actions Secret | Llave privada de deploy |
| `GHCR_READ_TOKEN` | Opcional en GitHub Secrets | PAT `read:packages`; si no existe se usa `GITHUB_TOKEN` |
| `DEPLOY_ENABLED` | GitHub Actions Variable | `true` para habilitar el job `Deploy` |
| `EMOSCOPE_RESEND_API_KEY` | `/opt/emoscope/.env` del Droplet (600) | Envío de email; nunca en Git |
| `EMOSCOPE_EMAIL_ENABLED` | `/opt/emoscope/.env` | `true` en producción |
| `EMOSCOPE_EMAIL_FROM` / `REPLY_TO` | `/opt/emoscope/.env` | Remitente y reply-to verificados |

### 10.4 Pipeline CI/CD exacto

1. **Calidad**: checkout, uv, `uv sync --locked --all-groups --extra frontend`,
   `pre-commit`, `ty check`, `pytest --cov --cov-fail-under=90`,
   `export_openapi.py` + `git diff --exit-code`, `check_commands_doc.py`.
2. **Docker**: depende de Calidad; construye imagen, smoke test `/health`,
   verifica `/api/v1/experiments` y `/experimentos` contienen `sensible-055`,
   ejecuta `make docker-check`, valida `docker-compose.prod.yml config -q`, y en
   `main`/`workflow_dispatch` publica `ghcr.io/javier-henao/emoscope:<sha-corto>`
   con `GITHUB_TOKEN` (`packages: write`).
3. **Deploy**: depende de Docker y `DEPLOY_ENABLED=true`; copia
   `docker-compose.prod.yml`, `Caddyfile` y `deploy_remote.sh` al Droplet por
   `scp`; hace login temporal en GHCR; ejecuta
   `bash deploy_remote.sh deploy ghcr.io/javier-henao/emoscope:<sha>`; verifica
   la URL pública `/health`.

### 10.5 Operación diaria

```bash
# Estado de contenedores
docker compose --env-file .env -f docker-compose.prod.yml ps

# Logs
docker compose --env-file .env -f docker-compose.prod.yml logs -f --tail=200 emoscope
docker compose --env-file .env -f docker-compose.prod.yml logs -f --tail=200 caddy

# Salud local y pública
curl -i http://127.0.0.1:8000/health
curl -i https://emoscope.javierhenao.com/health

# Rollback manual
cd /opt/emoscope
bash deploy_remote.sh rollback
```

### 10.6 Fallos típicos y respuesta

| Síntoma | Causa / solución |
|---|---|
| `ImportError: libGL.so.1` | Dependencia gráfica en slim si se añade OpenCV/ML; usar headless o instalar `libgl1`/`libglib2.0-0`. En EmoScope demo no aplica. |
| Timeout a IP:8000 | Firewall cerrado o puerto mal expuesto; abrir 80/443 y usar Caddy. |
| CI verde, prod falla | Diferencia de variables/secretos/imagen; revisar `docker compose logs` y `/health`. |
| Token en historial | Rotar token, limpiar historial, usar GitHub Secrets; `git log -p | grep -i token`. |
| Rollback imposible | `.previous_image` vacío o imagen podada; no hacer prune y reautenticar GHCR para pull del tag anterior. |
| `/experimentos` vacío | Faltaban `docs/experiments` en la imagen; corregido en `.dockerignore`/`Dockerfile` y verificado en CI. |
| Email no configurado | Faltaban variables Resend en compose/.env; corregido y verificado en `/analisis/{id}/email`. |
| Caddy sin certificado | DNS no apunta al Droplet, puerto 80/443 cerrado o proxy Cloudflare activo; usar DNS only. |

---

## 11. Modelo, ética y licencia

- Código: **MIT**, autores Daniela Olave, Jorge Gutiérrez y Javier Henao.
- Pesos `pysentimiento/robertuito-*`: uso **académico, investigación y no
  comercial**; entrenados con TASS 2020/EmoEvent; no son MIT.
- Model Card: `docs/MODEL_CARD.md` y copia `MODEL_CARD.md` en raíz.
- Métricas del modelo original: macro F1 **0,560** emoción y **0,705**
  sentimiento (no comparables con las métricas del léxico demo).
- Evaluación local: 60 comentarios sintéticos; `sensible-055` recall urgente
  0,824; no se promueve comercialmente; `others` y subgrupos débiles.
- Proxy NPS: no oficial; ola sintética n=24, kappa 0,473 < 0,60; ola real
  pendiente.
- Privacidad: datos reales nunca en Git; PII enmascarada antes de persistir;
  límites documentados; revisión humana obligatoria.
- Para producción real: cambiar modelo si se exige licencia permisiva, obtener
  datos con consentimiento, evaluar sesgo/deriva y añadir autenticación,
  monitoreo y controles operativos.

---

## 12. Reproducibilidad local

```bash
git clone https://github.com/javier-henao/emoscope.git
cd emoscope

make dev          # uv sync --all-groups --extra frontend + hooks
make check        # Ruff, formato, ty y 746 pruebas
make test-cov     # cobertura con umbral 90 %
make audit        # estructura, contrato, 200+ pruebas y comandos
make commands     # docs/COMANDOS sincronizado
make pre-commit   # higiene, Ruff y uv-lock
```

Servicios locales:

```bash
make stack        # API 8000 + Streamlit 8501 + MLflow 5050
make docker-check # build + run + smoke test /health en puerto 8001
make frontend     # Streamlit en 8501 (si ya hay API)
make mlflow       # MLflow en 5050
make experiments  # 3 runs + Model Registry (requiere MLflow activo)
make pdf          # regenera M2 PDF
make docx         # regenera M2 Word
```

Extras:

- `--extra frontend`: Streamlit + httpx (pruebas de UI Streamlit).
- `--extra ml`: pysentimiento, torch, transformers (inferencia real; ~870 MB de
  pesos en la primera ejecución).
- `--extra experiments`: MLflow, pandas.

Modo real local:

```bash
uv sync --extra ml
EMOSCOPE_MODEL_MODE=transformers make run
```

Nota: el Droplet de 2 GB usa modo `demo`; el modo `transformers` está probado
localmente y se documenta como modo opcional.

---

## 13. Glosario de siglas

| Sigla | Significado |
|---|---|
| API | Application Programming Interface |
| CI/CD | Integración y entrega/despliegue continuo |
| CSP | Content Security Policy |
| CSRF | Cross-Site Request Forgery |
| GHCR | GitHub Container Registry |
| ISO/IEC 25010 | Marco de calidad de producto de software |
| MLflow | Plataforma de tracking/registry de experimentos |
| MVP | Producto mínimo viable |
| NPS | Net Promoter Score (aquí solo proxy, no NPS oficial) |
| OpenAPI | Especificación del contrato HTTP |
| PII | Información personal identificable |
| RoBERTuito | Modelo RoBERTa preentrenado en español |
| TDD | Test-Driven Development |
| TLS/HTTPS | Cifrado de transporte |
| UFW | Uncomplicated Firewall |
| uv | Gestor de paquetes/entornos de Python (Astral) |

---

## 14. Checklist antes de la sustentación

- [ ] Abrir `https://emoscope.javierhenao.com/health` y verificar `status: ok`.
- [ ] Tener abiertas las pestañas de demo: inicio, analizar, historial, Radar,
      experimentos, modelo, Swagger, MLflow local y Streamlit local.
- [ ] Preparar dos comentarios ciegos nuevos y un caso vacío/CSV inválido.
- [ ] Verificar `make stack` local y MLflow con 3 runs (o usar `/experimentos`
      como respaldo).
- [ ] Verificar que el correo funcione o tener claro que está configurado en el
      Droplet (no enviar correos masivos; usar consentimiento).
- [ ] Ensayar la demo de 10 minutos sin tocar terminal; respetar tiempos.
- [ ] Repasar las 9 preguntas del banco (Software/Backend/MLOps) y la defensa
      cruzada por responsable:
      - Daniela: UI/UX, accesibilidad, Streamlit, proceso Scrum/Kanban.
      - Jorge: IA, inferencia, urgencia, MLflow, Model Card, Radar/NPS.
      - Javier: API/contrato, seguridad, Docker, CI/CD, Droplet, RUNBOOK.
- [ ] Verificar que la URL cargue desde tu navegador; si hay caché DNS, usar
      datos móviles o flush DNS.
- [ ] No decir que el proxy es NPS oficial, que la cobertura es precisión del
      modelo, que el recall cumple 0,85 ni que hay datos/encuesta real.
- [ ] Al terminar el curso, destruir el Droplet y verificar que no queden
      recursos facturables.

---

## 15. Anexos

### 15.1 Enlaces útiles

- Repositorio: <https://github.com/javier-henao/emoscope>
- Servicio público: <https://emoscope.javierhenao.com>
- Health: <https://emoscope.javierhenao.com/health>
- Swagger: <https://emoscope.javierhenao.com/docs>
- Experimentos: <https://emoscope.javierhenao.com/experimentos>
- Radar: <https://emoscope.javierhenao.com/relacionamiento>
- Modelo: <https://emoscope.javierhenao.com/modelo>
- MLflow local: <http://127.0.0.1:5050>
- Streamlit local: <http://127.0.0.1:8501>

### 15.2 Documentos internos para citar

- `README.md` — funcionalidades e inicio rápido.
- `CONSTITUTION.md` — decisiones y arquitectura.
- `docs/M2_EmoScope_Documento_Tecnico.pdf` / `.docx` / `.md` — entrega M2.
- `docs/MODEL_CARD.md` y `MODEL_CARD.md` — modelo, licencia y límites.
- `docs/MLFLOW.md` y `docs/experiments/` — runs, candidato y matrices.
- `docs/BENCHMARK.md` — protocolo de latencia (medición real pendiente).
- `docs/CONTRATO_API.md` y `docs/openapi.json` — contrato HTTP v1.
- `docs/TRABAJO_EN_EQUIPO.md` — proceso de PRs y Definition of Done.
- `docs/AUDITORIA.md` y `docs/AUDITORIA_FORENSE.md` — auditoría técnica y de seguridad.
- `RUNBOOK.md` — deploy, logs, health, rollback y troubleshooting.
- `specs/001-api-contract-frontend/` y `specs/002-radar-relacion/` — specs Spec Kit.

### 15.3 Tarjeta rápida para llevar

```text
EmoScope = priorizar comentarios en español, no chatbot.
Stack: FastAPI + Jinja + SQLite + uv + Docker + Caddy + GitHub Actions + GHCR.
Modelo: RoBERTuito (sentimiento/emoción) o DemoAnalyzer determinista.
Urgencia: enojo >= umbral o NEG >= umbral; motivo explícito.
Privacidad: PII enmascarada antes de guardar; .env fuera de Git.
MLflow: baseline-070, sensible-055, conservadora-085; candidato recall 0.824 < 0.85.
Radar: proxy NPS; kappa demo 0.473 < 0.60; no es NPS oficial.
Calidad: 746 pruebas, 94.85 % cobertura, CI/CD verde.
Producción: https://emoscope.javierhenao.com/health (modo demo, Droplet 2 GB).
Rollback: deploy_remote.sh rollback, probado y documentado en RUNBOOK.md.
Límites: sin datos reales, benchmark real ni encuesta real todavía; no comercial.
```
