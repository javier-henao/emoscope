# MLflow — experimentación y Model Registry

**Estado:** implementado y ejecutado · **Experimento:** `emoscope-urgency-v1`
**UI local:** `http://127.0.0.1:5050`

## Acceso desde EmoScope

La página `/experimentos` tiene dos accesos a la UI original de MLflow:

- **Abrir MLflow:** lleva a `MLFLOW_TRACKING_URI` (por defecto
  `http://127.0.0.1:5050`).
- **Ver run:** cada fila con `run_id` y `experiment_id` abre directamente
  `/#/experiments/<experiment_id>/runs/<run_id>`.

El enlace general se muestra siempre que la URL configurada sea `http(s)`; los
enlaces por run solo aparecen si la evidencia incluye ambos identificadores. La
UI de MLflow debe estar en ejecución (`make mlflow`).

## 1. Instalación y arranque

MLflow se declara en el extra `experiments`:

```bash
uv sync --extra experiments
make mlflow
```

Equivalente al comando oficial de MLflow:

```bash
mlflow server \
  --backend-store-uri sqlite:///mlruns/mlflow.db \
  --artifacts-destination ./mlruns/artifacts \
  --host 127.0.0.1 --port 5050
```

En otra terminal:

```bash
make experiments
# o: MLFLOW_TRACKING_URI=http://127.0.0.1:5050 \
#     uv run --extra experiments python scripts/run_experiments.py
```

`mlruns/` está ignorado por Git porque es el backend local. Los resultados
comparables y las figuras sí se versionan en [`docs/experiments/`](./experiments).

## 2. Qué registra cada run

| Elemento | Ejemplos |
|---|---|
| Parámetros | `analyzer`, `model_version`, `emotion_threshold`, `sentiment_threshold`, filas y hash del dataset, commit |
| Métricas | macro F1 sentimiento/emoción, accuracy, recall/precisión/F1 urgente, p50/p95 |
| Artefactos | `predictions.csv` (texto enmascarado), `subgroups.csv`, `metrics.json`, matrices de confusión, `MODEL_CARD.md`, dataset |
| Metadatos | etapa, tarea, dataset sintético, run ID y fecha |

El script usa `mlflow.set_tracking_uri`, `mlflow.set_experiment`,
`mlflow.start_run`, `mlflow.log_params`, `mlflow.log_metrics`,
`mlflow.log_artifact` y `mlflow.pyfunc.log_model`.

## 3. Los tres runs

Misma muestra sintética de 60 comentarios etiquetados; solo cambia el umbral de
urgencia. Las métricas de sentimiento/emoción son idénticas porque el analizador
demo es el mismo; lo que se compara es la política de priorización.

| Run | Umbral emoción/sentimiento | Recall urgente | Precisión urgente | F1 urgente | F1 sentimiento | F1 emoción |
|---|---|---:|---:|---:|---:|---:|
| `baseline-070` | 0,70 / 0,70 | 0,294 | 1,000 | 0,455 | 0,950 | 0,911 |
| `sensible-055` | 0,55 / 0,55 | **0,824** | **0,824** | **0,824** | 0,950 | 0,911 |
| `conservadora-085` | 0,85 / 0,85 | 0,000 | 0,000 | 0,000 | 0,950 | 0,911 |

![Comparación de runs](./experiments/comparison.png)

**Candidato:** `sensible-055`.

**Justificación escrita:** se elige `sensible-055` porque maximiza el F1 de
urgencia (0,824) y equilibra recall/precisión; el baseline solo detecta 29,4 %
de las urgencias y la configuración conservadora no detecta ninguna. El candidato
**no alcanza** el recall objetivo 0,85: queda como limitación documentada. El
alias `Production` se asigna solo para el despliegue académico del servicio en
modo `demo`, con los tags `validation=no-alcanza-recall` y
`deployment=academic-demo`; no es una promoción comercial validada.

## 4. Subgrupos

El run candidato se evalúa por canal y tipo de cliente:

| Dimensión | Grupo | Muestras | Recall urgente | Precisión urgente | F1 sentimiento |
|---|---|---|---:|---:|---:|
| canal | app | 20 | 0,667 | 0,800 | 0,897 |
| canal | tienda | 19 | 0,800 | 0,800 | 0,948 |
| canal | web | 21 | 1,000 | 0,857 | 1,000 |
| cliente | nuevo | 30 | 0,667 | 0,857 | 0,898 |
| cliente | recurrente | 30 | 1,000 | 0,800 | 1,000 |

El promedio global esconde que el canal `app` y los clientes nuevos tienen menor
recall. Es una limitación del léxico demo, no una evidencia de equidad.

## 5. Model Registry

El run candidato registra un modelo `pyfunc` llamado `emoscope-analyzer`:

- **Versión:** 1.
- **Alias:** `candidate` y `Production` (este último solo para el despliegue académico en modo `demo`).
- **Tags:** `validation=no-alcanza-recall`, `deployment=academic-demo`.
- **Entrada:** DataFrame con columna `text`.
- **Salida:** sentimiento, emoción, scores, urgencia y motivo.

```python
import mlflow

model = mlflow.pyfunc.load_model("models:/emoscope-analyzer@candidate")
model.predict({"text": ["Pésimo servicio, nadie atiende"]})
```

La API de EmoScope sigue usando su propio analizador; el registro es evidencia
de reproducibilidad, no un despliegue automático. Para promoverlo se debe cumplir
el recall objetivo y validar con datos reales.

## 6. Reproducción

```bash
# Terminal 1
make mlflow

# Terminal 2
make experiments

# Ver resultados
open http://127.0.0.1:5050
cat docs/experiments/comparison.md
cat docs/experiments/candidate.json
```

La pestaña de experimentos de Streamlit consume
`GET /api/v1/experiments`; no lee archivos del servidor ni importa MLflow.

Salidas versionadas:

```text
docs/experiments/
├── comparison.csv
├── comparison.md
├── comparison.png
├── candidate.json
├── baseline-070/
├── sensible-055/
└── conservadora-085/
```

## 7. Limitaciones y siguiente experimento

- La muestra es sintética y el analizador es el léxico demo; no sustituye la
  evaluación del modelo RoBERTuito.
- El recall urgente del candidato es 0,824 < 0,85.
- El canal `app` y los clientes nuevos tienen recall más bajo.
- El siguiente run debe usar `TransformersAnalyzer` con una muestra etiquetada
  real/anonimizada y registrar el benchmark de latencia con los pesos reales.

## 8. Referencias oficiales

- [MLflow Tracking](https://mlflow.org/docs/latest/tracking.html)
- [MLflow Model Registry](https://mlflow.org/docs/latest/model-registry.html)
- [MLflow pyfunc](https://mlflow.org/docs/latest/python_api/mlflow.pyfunc.html)
- [MLflow self-hosting](https://mlflow.org/docs/latest/self-hosting/architecture/tracking-server)
