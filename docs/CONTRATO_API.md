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
| `GET` | `/` | Resumen, métricas y accesos rápidos | UI |
| `GET` | `/analizar` | Formularios de comentario, CSV y pegado | UI |
| `GET` | `/historial` | Historial paginado con filtros | UI |
| `GET` | `/analisis/{id}` | Detalle del análisis | UI |
| `GET` | `/analisis/{id}/email` | Componer informe o respuesta | UI |
| `POST` | `/analisis/{id}/email` | Enviar email con CSRF e idempotencia | UI |
| `GET` | `/experimentos` | Evidencia MLflow | UI |
| `GET` | `/modelo` | Model Card y licencia | UI |
| `GET` | `/relacionamiento` | Radar de Relación (proxy, no NPS oficial) | UI |
| `POST` | `/relacionamiento/encuesta` | Carga encuesta NPS `id,text,nps` con CSRF | UI |
| `GET` | `/history/clear/confirm` | Confirmación de borrado (no borra) | UI |
| `POST` | `/history/clear` | Borra todo el historial con token CSRF | UI |
| `POST` | `/paste` | Analiza comentarios pegados (uno por línea) | UI |
| `POST` | `/history/review` | Marca o desmarca un análisis como revisado | UI |
| `GET` | `/history/export.csv` | Descarga todo el historial en CSV | UI |
| `GET` | `/docs` | Swagger UI | Documentación |

### Borrado del historial (solo UI)

Borrar el historial es una acción de la interfaz Jinja, **no** un endpoint del
contrato v1: no aparece en `docs/openapi.json` ni lo consume el cliente Streamlit.

- `GET /history/clear/confirm` solo muestra la confirmación y entrega un token
  CSRF en campo oculto; no modifica datos.
- `POST /history/clear` exige el token y una cookie `HttpOnly` con
  `SameSite=Strict`. Si falta o no coincide, responde `403` y no borra nada.
- Un borrado válido elimina todas las filas de `analyses`, deja los contadores en
  cero y redirige con `303` a `/?history=cleared`.
- No se borran archivos del proyecto ni la muestra `data/evaluation/`.

### Revisión del historial (solo UI)

Marcar un análisis como revisado, o deshacerlo, es una acción de la interfaz
Jinja, **no** un endpoint del contrato v1: no aparece en `docs/openapi.json`.

- `POST /history/review` recibe `analysis_id`, `reviewed` (`1`/`0`) y el token
  CSRF; usa la misma cookie `HttpOnly` con `SameSite=Strict` que el borrado.
- Sin token válido responde `403`; un id inexistente responde `404`.
- El estado `reviewed` es local para la UI: `GET /api/v1/stats` conserva sus
  agregados de todos los análisis y `GET /api/v1/analyses` no lo expone.
- La UI muestra en el contador solo los urgentes pendientes y ordena primero los
  pendientes urgentes.
- En bases existentes, la columna `reviewed` se agrega con `DEFAULT 0`, por lo
  que los registros antiguos quedan pendientes.

### Exportación del historial (solo UI)

`GET /history/export.csv` descarga **todo** el historial como CSV. Es una ruta de
la interfaz Jinja, no un endpoint del contrato v1: no aparece en
`docs/openapi.json`.

- Columnas: `id`, `fecha`, `texto`, `sentimiento`, `emoción`, `urgente`, `motivo`
  y `revisado`, del registro más reciente al más antiguo.
- `texto` es el valor persistido, ya enmascarado antes de guardar; el original no
  se almacena ni se exporta. Al exportar se vuelve a aplicar `redact_pii` para
  cubrir registros antiguos creados antes de ampliar la cobertura.
- Etiquetas en español (`Positivo`, `Enojo`, ...) y `Sí`/`No` para urgencia y
  revisión. `fecha` conserva el ISO 8601 UTC almacenado.
- UTF-8 con BOM y fin de línea `\r\n` para que Excel muestre tildes y eñes.
- Las celdas que empiezan por `=`, `+`, `-`, `@`, tabulador o retorno se prefijan
  con `'` para neutralizar fórmulas.
- Sin datos, el CSV contiene solo la cabecera y la página muestra “Aún no hay
  datos para exportar.”.
- La respuesta se genera en streaming desde SQLite y usa `Cache-Control:
  no-store`; al ser una descarga GET de solo lectura no requiere token CSRF.

### Email (solo UI)

`GET /analisis/{id}/email?kind=report|reply` y `POST /analisis/{id}/email` son
rutas de la interfaz Jinja, no del contrato v1. El POST exige:

- token CSRF y cookie `HttpOnly`/`SameSite=Strict`;
- `kind`, `recipient`, `subject`, `message`, `send_id` y `consent` cuando es una
  respuesta al cliente;
- validación de `Origin` en el middleware.

El envío usa Resend con el dominio verificado `javierhenao.com`. No se persiste
el correo crudo ni el cuerpo: solo `recipient_masked`, tipo, estado, id del
proveedor, error y fecha en `email_deliveries`. Los errores se mapean a `400`
(validación), `403` (CSRF), `429` (límite), `502` (proveedor) o `503` (email no
configurado). Detalle en [`EMAIL.md`](./EMAIL.md).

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
- El texto debe estar en **español**. Se acepta español informal, con errores o
  con anglicismos frecuentes; solo se rechaza cuando otro idioma se detecta con
  claridad. Lingua compara **todos** sus idiomas y usa carga perezosa; además de
  las señales estadísticas, se reconocen marcadores léxicos de español para no
  rechazar préstamos como «el delivery llegó tarde». El rechazo devuelve `422`
  con `code="invalid_input"` y el mensaje
  `Solo se aceptan comentarios en español.`
- `id` es opcional, máximo **64 caracteres**; si se repite, actualiza el registro.
- El texto se enmascara antes de persistir, tanto en el comentario individual como
  en el lote CSV y en los alias de API.
- Se enmascaran correos, teléfonos, cédulas (con puntos, espacios o sin separadores),
  direcciones que empiezan con Calle/Carrera/Cra/Cl/Av/Transversal/Diagonal y nombres
  que siguen a «soy», «me llamo» o «mi nombre es».
- No se ocultan cifras de precio, hora o espera cuando el contexto lo indica
  (`$`, `precio`, `pesos`, `minutos`, `horas`); un número aislado con forma de cédula
  aún puede ser ambiguo.
- Límites: no se detectan nombres sin marcador o en minúscula, alias, direcciones sin
  palabra clave o sin número, ni documentos alfanuméricos.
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

Cada fila se valida como un comentario individual. Si alguna fila no está en
español, la petición se rechaza completa con el mismo `code="invalid_input"`
(422 en v1, 400 en alias legados) y un mensaje que incluye los `id` rechazados,
por ejemplo `Solo se aceptan comentarios en español. Filas rechazadas: 2, 5.`
Las filas rechazadas no se guardan en el historial ni alteran las estadísticas.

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
  "models": ["demo-lexicon-0.1"],
  "commercial_use": false
}
```

En modo `demo`, `models` informa el analizador léxico activo; en modo
`transformers` lista los dos modelos de `pysentimiento` configurados.

| Código | Cuándo | Cuerpo |
|---|---|---|
| `200` | Predicción correcta | `PredictionResponse` |
| `413` | Archivo mayor a 10 MB | `{"detail","code":"payload_too_large"}` |
| `422` | Esquema inválido, texto vacío, idioma distinto al español o CSV inválido | `{"detail","code":"invalid_input"}` |
| `503` | Pesos/modelo no disponibles | `{"detail","code":"model_unavailable"}` |
| `500` | Fallo no controlado | Log del servidor; no se expone traza |

Regla: **una entrada inválida nunca devuelve 500**. La validación de esquema y
de servicio devuelve 422 con `code="invalid_input"`; en los alias legados, un
texto con espacios puede devolver 400 para no romper clientes antiguos. El
cliente recibe un mensaje que explica qué corregir.

### Cabeceras de seguridad

Todas las respuestas incluyen `X-Content-Type-Options: nosniff`,
`X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`,
`Permissions-Policy: camera=(), microphone=(), geolocation=()` y
`Cross-Origin-Opener-Policy: same-origin`. Las páginas HTML y la API añaden
`Cache-Control: no-store`; la UI y la API añaden una CSP con
`default-src 'self'`, `script-src 'self'` y `frame-ancestors 'none'`.

`/docs` y `/redoc` omiten la CSP porque Swagger UI carga recursos de un CDN. Los
formularios de UI validan `Origin`; si el origen no coincide con el host, la
respuesta es `403` con `code="cross_origin"`. Las acciones destructivas y la
marca de revisado usan además token CSRF.

## 7. Versionado

- Un cambio incompatible en campos, tipos o límites incrementa `v1` a `v2`.
- Los alias legados se mantienen mientras la UI antigua los use; se eliminan en
  una versión mayor.
- `make contract` regenera `docs/openapi.json` y el CI verifica que exista.

## 8. Cliente Streamlit

`frontend/streamlit_app.py` consume exclusivamente `/api/v1/*`. La barra lateral
enlaza a Inicio, Analizar, Historial, Experimentos y Modelo de la UI Jinja, y a
MLflow mediante `MLFLOW_TRACKING_URI` (por defecto `http://127.0.0.1:5050`). La
URL base de la API y de la UI Jinja sale de `EMOSCOPE_API_URL` (por defecto
`http://127.0.0.1:8000`).

Si la API está caída o la conexión expira, muestra un mensaje claro en español
con el comando `make run` y no una pantalla en blanco:

```bash
make run       # API en 8000
make frontend  # UI en 8501
```
