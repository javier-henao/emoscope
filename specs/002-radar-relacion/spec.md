# Feature Specification: Radar de Relación

**Feature Branch**: `002-radar-relacion`

**Created**: 2026-12-12

**Status**: Implemented

**Input**: Convertir el historial de análisis en lectura de relación con el
cliente (postura tipo NPS, segmentos accionables, ciclo cerrado, causas, valor
en riesgo), sin modificar la inferencia, la regla de urgencia, el contrato de la
API ni el esquema de `analyses`. Agrega una tabla lateral `nps_scores`; la UI
llama **proxy de recomendación** al índice emocional y lo distingue del NPS real.

## User Scenarios & Testing

### User Story 1 - Leer la postura de los clientes (Priority: P1)

Una líder de servicio abre `/relacionamiento` y ve el proxy de recomendación del periodo,
su margen de error, la comparación con el periodo anterior (marcada como
significativa o dentro del margen) y cuatro segmentos con su jugada.

**Independent Test**: `tests/test_relationship_page.py`, `tests/test_insights.py`.

**Acceptance Scenarios**:

1. **Given** un historial vacío, **When** se abre la página, **Then** se ve un estado vacío y ningún error.
2. **Given** menos de 30 comentarios, **When** se abre la página, **Then** el índice se rotula como «muestra pequeña».
3. **Given** menos de 10 detractores, **When** se abre la página, **Then** no se muestran causas y se explica por qué.

### User Story 2 - Contrastar con un NPS real (Priority: P1)

La líder sube un CSV `id,text,nps` y ve el NPS real frente al emocional, la
coincidencia, la matriz 3×3 y los casos discrepantes (riesgos ocultos y fans
silenciosos). La nota se guarda en la tabla lateral `nps_scores`.

**Independent Test**: `tests/test_insights_pro.py::TestSurvey*`, `tests/test_relationship_page.py`.

### User Story 3 - Enterarse de un pico de detractores (Priority: P2)

Si el último día con datos tiene al menos 3 detractores y el límite inferior del
intervalo de Wilson al 95% supera la proporción base de los 14 días anteriores,
aparece un banner con el caso más grave y un enlace para escalarlo.

**Independent Test**: `tests/test_insights_pro.py::TestSpike*`, `TestWilson`.

### Edge Cases

- CSV con notas fuera de 0-10, decimales o vacías: 400 con mensaje claro.
- Formulario sin token CSRF u origen cruzado: 403.
- Supuestos del valor en riesgo fuera de rango: se acotan y se avisa.
- Análisis borrados del historial: sus notas se depuran (`keep_only`).

## Requirements

- **FR-001**: La capa es aditiva: `src/emoscope/insights/`, un router propio y plantillas/estáticos con prefijo `rr-`.
- **FR-002**: La regla del proxy de recomendación es explícita, parametrizable y documentada en la página.
- **FR-003**: Toda cifra inferencial muestra su incertidumbre (margen del índice, Wilson, Fisher).
- **FR-004**: Los supuestos económicos se rotulan como ilustrativos.
- **FR-005**: La fidelidad del proxy se evalúa con kappa de Cohen sobre la muestra etiquetada (`scripts/evaluate_nps_proxy.py`).

## Success Criteria

- **SC-001**: Kappa del proxy de recomendación frente a las etiquetas humanas ≥ 0,60 (Landis y Koch, 1977).
- **SC-002**: Ninguna causa se publica con p ≥ 0,05 ni con menos de 10 comentarios en el grupo.
- **SC-003**: Un día de 3/4 detractores sobre una base del 40% no dispara alerta.
- **SC-004**: `make check` y `make audit` en verde; la suite existente no cambia.

## Assumptions and limits

- El proxy de recomendación **no** es un NPS: es una estimación de postura desde el texto.
  Su validez externa (coincidencia con la nota 0-10) solo puede medirse con una
  encuesta real; mientras tanto es una hipótesis.
- Las métricas actuales vienen del léxico demo sobre 60 comentarios sintéticos.
