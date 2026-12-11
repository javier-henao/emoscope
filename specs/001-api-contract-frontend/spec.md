# Feature Specification: Contrato de IA y frontend desacoplado

**Feature Branch**: `001-api-contract-frontend`

**Created**: 2026-12-08

**Status**: Implemented

**Input**: Mejorar el frontend de EmoScope con una skill de diseño, exponer el
servicio de IA con un contrato FastAPI claro y dejar evidencia de auditoría,
sin crear todavía un repositorio remoto.

## User Scenarios & Testing

### User Story 1 - Consumir una predicción con un contrato estable (Priority: P1)

Un desarrollador externo envía un comentario a `/api/v1/predict` y recibe
sentimiento, emoción, urgencia, motivo y versión del modelo. Si la entrada es
inválida recibe 422; si el archivo excede el límite, 413; si el modelo no está
disponible, 503. Nunca recibe un 500 por una entrada inválida.

**Why this priority**: es la frontera que permite que cualquier UI (Streamlit,
Jinja, móvil o batch) use el servicio sin importar TensorFlow ni el modelo.

**Independent Test**: `curl` contra `/api/v1/predict` y suite
`tests/test_contract.py`.

**Acceptance Scenarios**:

1. **Given** un texto válido, **When** se envía a `/api/v1/predict`, **Then**
   responde 200 con `PredictionResponse` y `X-Request-ID`.
2. **Given** un texto vacío, **When** se envía, **Then** responde 422 con
   `code="invalid_input"`.
3. **Given** un modelo no disponible, **When** se consulta `/health`, **Then**
   responde `degraded`; `/predict` responde 503.

---

### User Story 2 - Usar una UI que solo conoce HTTP (Priority: P2)

Una persona del equipo sube un comentario desde Streamlit y ve el resultado sin
que la UI cargue pesos ni preprocese texto. Si la API está caída, ve un mensaje
claro y puede reintentar.

**Why this priority**: separa el ciclo de vida de la UI del ciclo de vida del
modelo y permite escalar/reiniciar cada parte por separado.

**Independent Test**: `make run` + `make frontend`; apagar la API y verificar el
mensaje de error.

**Acceptance Scenarios**:

1. **Given** la API activa, **When** se analiza un comentario, **Then** la UI
   muestra sentimiento, emoción, prioridad, scores y motivo.
2. **Given** la API apagada, **When** se abre la UI, **Then** muestra un aviso
   legible, no una pantalla en blanco.

---

### User Story 3 - Auditar y reproducir el servicio (Priority: P3)

El equipo puede regenerar el contrato OpenAPI, ejecutar la auditoría, correr
200+ pruebas y revisar la configuración de Spec Kit, Engram y Guardian Angel.

**Why this priority**: deja evidencia para la entrega y reduce el riesgo de que
el contrato o la documentación se desincronicen.

**Independent Test**: `make audit` y `make contract`.

**Acceptance Scenarios**:

1. **Given** el repositorio, **When** se ejecuta `make audit`, **Then**
   verifica archivos, rutas del contrato y 200+ pruebas.
2. **Given** un cambio de API, **When** se ejecuta `make contract`, **Then**
   `docs/openapi.json` se regenera.

### Edge Cases

- Texto con solo espacios: 422, no 500.
- Texto mayor a 2.000 caracteres: 422.
- CSV sin `id,text`: 422; en el alias legado: 400.
- Archivo mayor a 10 MB: 413.
- Modelo real sin pesos: health degradado y 503.
- API caída en Streamlit: aviso accionable.

## Requirements

### Functional Requirements

- **FR-001**: El contrato v1 DEBE exponer `/api/v1/predict`, `/api/v1/predict/batch`,
  `/api/v1/health`, `/api/v1/stats` y `/api/v1/analyses`.
- **FR-002**: Los alias previos DEBEN seguir funcionando y estar marcados como
  deprecados en OpenAPI.
- **FR-003**: El modelo DEBE cargarse una sola vez en el `lifespan`; si falla,
  la app DEBE seguir viva y responder 503.
- **FR-004**: La UI Streamlit DEBE consumir solo HTTP y no importar `emoscope`.
- **FR-005**: `docs/openapi.json` DEBE regenerarse con `make contract`.
- **FR-006**: `make audit` DEBE verificar estructura, contrato y 200+ pruebas.
- **FR-007**: La app DEBE conservar la UI Jinja mobile-first y la accesibilidad
  existente (foco, teclado, contraste, modo oscuro).

### Non-Functional Requirements

- **NFR-001**: 576 pruebas en verde y `make check` reproducible.
- **NFR-002**: Sin secretos, datos reales ni pesos en Git.
- **NFR-003**: Licencia de pesos académica/no comercial documentada.
- **NFR-004**: Respuesta de error legible y consistente.

### Key Entities

- **PredictRequest**: `text` (1..2000), `id` opcional (<=64).
- **PredictionResponse**: etiquetas, scores, urgencia, motivo, versión.
- **HealthResponse**: estado, versión, contrato, modo, modelo cargado.
- **Analysis**: registro inmutable persistido en SQLite.

## Success Criteria

- **SC-001**: 100% de las rutas v1 documentadas en OpenAPI.
- **SC-002**: 576 pruebas pasan con `make check`.
- **SC-003**: `make audit` termina en verde.
- **SC-004**: La UI muestra error si la API no responde.
- **SC-005**: El contrato se regenera sin editar JSON a mano.

## Out of Scope

- gRPC en producción (se documenta como evolución).
- Autenticación, multiusuario y multi-tenant.
- Fine-tuning o entrenamiento.
- Publicación en GitHub.
