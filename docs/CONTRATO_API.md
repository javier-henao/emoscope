# Contrato HTTP — EmoScope v1

**Versión del contrato:** `v1` · **App:** `0.2.0` · **OpenAPI:** [`openapi.json`](./openapi.json)

El contrato es la frontera entre la UI y el servicio de IA. La UI no importa
TensorFlow, Transformers ni el modelo: solo conoce HTTP/JSON. El backend valida
la entrada, ejecuta la inferencia una vez por request y devuelve una respuesta
estable.

## 1. Arquitectura

```mermaid
flowchart LR
    UI[Streamlit / Jinja UI] -->|HTTP JSON| API[FastAPI]
    API --> SVC[EmoScopeService]
    SVC --> AN[Analizador demo o Transformers]
    SVC --> REPO[(SQLite)]
    API --> DOC[/docs + /openapi.json/]
```

- **REST para la UI** (Streamlit/Jinja/móvil) porque es simple, depurable y
  funciona con `/docs`.
- **gRPC no se usa en el MVP**: sería para comunicación servicio-a-servicio con
  latencia crítica. Queda documentado como evolución M3, no como dependencia.
- **Una sola carga del modelo:** el `lifespan` de FastAPI llama `load()` una vez;
  las requests reutilizan el analizador.

## 2. Endpoints

| Método | Ruta | Uso | Estado |
|---|---|---|---|
| `POST` | `/api/v1/predict` | Predicción individual | **v1** |
| `POST` | `/predict` | Alias de conveniencia | v1 |
| `POST` | `/api/v1/predict/batch` | Lote CSV `id,text` | **v1** |
| `GET` | `/api/v1/health` | Salud, versión y modelo | **v1** |
| `GET` | `/api/v1/stats` | Agregados | **v1** |
| `GET` | `/api/v1/analyses?limit=20` | Historial | **v1** |
| `GET` | `/api/v1/experiments` | Evidencia de runs MLflow | **v1** |
| `POST` | `/api/analyze` | Alias legado | Deprecado |
| `POST` | `/api/batch` | Alias legado | Deprecado |
| `GET` | `/health`, `/api/stats`, `/api/analyses` | Compatibilidad | Deprecado |
| `GET` | `/` | UI server-side | UI |
| `GET` | `/docs` | Swagger UI | Documentación |

## 3. Predicción individual

```http
POST /api/v1/predict
Content-Type: application/json

{
  "text": "Llevo 40 minutos en la fila y nadie atiende la caja.",
  "id": "ticket-1042"
}
```

```json
{
  "id": "ticket-1042",
  "text": "Llevo 40 minutos en la fila y nadie atiende la caja.",
  "sentiment": "NEG",
  "sentiment_label": "Negativo",
  "sentiment_score": 0.91,
  "emotion": "anger",
  "emotion_label": "Enojo",
  "emotion_score": 0.88,
  "urgent": true,
  "urgency_reason": "Enojo y sentimiento negativo con alta confianza.",
  "model_version": "demo-lexicon-0.1"
}
```

Reglas:

- `text` es obligatorio, máximo **2.000 caracteres**.
- `id` es opcional, máximo **64 caracteres**; si se repite, actualiza el registro.
- El texto se enmascara antes de persistir.
- `urgent` es una recomendación; la decisión final es humana.

## 4. Lote CSV

```http
POST /api/v1/predict/batch
Content-Type: multipart/form-data

file=@comentarios.csv
```

El CSV debe tener encabezados `id,text` (orden indistinto), UTF-8 y máximo
**500 filas**. El archivo no se guarda; se procesan sus filas y se devuelve una
lista de predicciones.

## 5. Evidencia de experimentos

`GET /api/v1/experiments` devuelve los tres runs de `docs/experiments/comparison.csv`
y el candidato de `candidate.json`. La UI Streamlit consume este endpoint; no lee
archivos del servidor ni importa MLflow.

```json
{
  "runs": [
    {"run": "baseline-070", "urgent_recall": 0.2941, "candidate": false}
  ],
  "candidate": {"run_name": "sensible-055", "meets_urgent_recall": false}
}
```

## 6. Salud y errores

```http
GET /api/v1/health
```

```json
{
  "status": "ok",
  "app": "EmoScope",
  "version": "0.2.0",
  "contract_version": "v1",
  "model_mode": "demo",
  "model_loaded": true,
  "models": ["pysentimiento/robertuito-emotion-analysis", "..."],
  "commercial_use": false
}
```

| Código | Cuándo | Cuerpo |
|---|---|---|
| `200` | Predicción correcta | `PredictionResponse` |
| `413` | Archivo mayor a 10 MB | `{"detail","code":"payload_too_large"}` |
| `422` | Esquema inválido, texto vacío o CSV inválido | `{"detail","code":"invalid_input"}` |
| `503` | Pesos/modelo no disponibles | `{"detail","code":"model_unavailable"}` |
| `500` | Fallo no controlado | Log del servidor; no se expone traza |

Regla: **una entrada inválida nunca devuelve 500**. La validación de esquema y
de servicio devuelve 422 con `code="invalid_input"`; en los alias legados, un
texto con espacios puede devolver 400 para no romper clientes antiguos. El
cliente recibe un mensaje que explica qué corregir.

## 7. Versionado

- Un cambio incompatible en campos, tipos o límites incrementa `v1` a `v2`.
- Los alias legados se mantienen mientras la UI antigua los use; se eliminan en
  una versión mayor.
- `make contract` regenera `docs/openapi.json` y el CI verifica que exista.

## 8. Cliente Streamlit

`frontend/streamlit_app.py` consume exclusivamente `/api/v1/*`. Si la API está
caída, muestra un mensaje claro y no una pantalla en blanco:

```bash
make run       # API en 8000
make frontend  # UI en 8501
```
