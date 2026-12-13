# Resumen ejecutivo

EmoScope convierte comentarios de clientes en español en una señal operativa: sentimiento, emoción y una prioridad para revisar primero las quejas urgentes. El proyecto se define para un equipo de tres personas y un MVP académico, no comercial, que consume modelos preentrenados de Hugging Face y no entrena desde cero.

La decisión que mejora es **qué comentario revisar primero**. El usuario principal es el agente de servicio al cliente; el usuario secundario es el jefe de experiencia, que necesita ver la distribución de emociones. El sistema no responde automáticamente: prioriza y deja la decisión final a una persona.

El alcance del M2 es una definición técnica verificable: 7 capítulos, 12 tickets con AC y Fibonacci/horas, Gantt/CPM, Model Card, licencia, riesgos y evidencias de repositorio. La implementación del MVP se planifica en seis sprints; este documento no afirma que el sistema completo ya esté en producción.

**Decisión de ingeniería:** se usan dos modelos de clasificación de `pysentimiento` (RoBERTuito) en CPU, con licencia académica/no comercial. No se usa generación de texto ni fine-tuning en el MVP. La licencia y los límites del modelo se documentan en el capítulo 1 y en `docs/MODEL_CARD.md`.

# 1. Contexto y problema

## 1.1 Problema, usuario y decisión

Las empresas reciben comentarios por múltiples canales: PQRS, encuestas, redes sociales y correo. Leerlos todos es lento y las quejas urgentes compiten con comentarios de baja prioridad. El agente necesita una señal temprana para decidir **qué comentario atender primero**; el jefe de experiencia necesita una vista agregada para detectar patrones.

**Caso de diseño:** una cadena regional de supermercados con ocho sedes. El equipo no tiene acceso a los datos internos de una empresa real; por eso la línea base se declara como **hipótesis de trabajo** y se valida en el primer sprint con entrevistas y una exportación anonimizada de PQRS. No se presentan cifras inventadas como evidencia auditada.

**Tabla 1. Línea base de trabajo y validación**

| Elemento | Hipótesis de trabajo | Cómo se valida |
|---|---|---|
| Volumen | 1.200 comentarios/mes; 300/semana | Entrevista + exportación de PQRS de 4 semanas |
| Triage manual | 3 minutos por comentario | Cronometraje de una muestra de 30 casos |
| Urgentes | 25 % del total | Etiquetado de 200-300 comentarios |
| Primera respuesta | 36 horas | Reporte del área de servicio al cliente |
| Coste actual | ~60 horas/mes de lectura | Volumen x tiempo de triage |
| Decisión | Qué comentario revisar primero | Entrevista con agentes y jefe de experiencia |

**Fuente de la hipótesis:** supuesto del equipo para el M2; se reemplaza por la medición del sprint 1. El documento declara la incertidumbre en lugar de inventar un dato.

## 1.2 Evidencia y plan de descubrimiento

El problema existe en la práctica, pero la evidencia cuantitativa debe construirse. El plan del primer sprint es:

1. Entrevistar a dos agentes y a un jefe de experiencia (30 minutos cada uno).
2. Obtener una muestra anonimizada de 300 comentarios de cuatro semanas.
3. Medir volumen, tiempo de triage, porcentaje de urgentes y tiempo de primera respuesta.
4. Etiquetar la muestra con dos anotadores y medir el acuerdo.
5. Reemplazar la hipótesis de la Tabla 1 por los valores medidos.

Si no se consigue la muestra, el proyecto sigue siendo una definición académica, pero las métricas de negocio quedan marcadas como **no verificadas** y no se presentan como resultado.

## 1.3 Modelo base y Model Card

**Tabla 2. Resumen de Model Card**

| Campo | Emoción | Sentimiento |
|---|---|---|
| Modelo | pysentimiento/robertuito-emotion-analysis | pysentimiento/robertuito-sentiment-analysis |
| Tarea | 6 emociones Ekman + others | POS / NEU / NEG |
| Idioma | Español | Español |
| Datos | TASS 2020 Task 2 (~5.000 tuits) | TASS 2020 (~5.000 tuits) |
| Métrica | Macro F1 0.560 | Macro F1 0.705 |
| Pesos | 435 MB | 435 MB |
| Hardware | CPU; ~2 GB RAM para dos modelos | CPU; mismo runtime |
| Licencia | No declarada en el Model Card; pysentimiento no comercial/investigación | Igual |
| Versión | bcd6835f4d1ab1a061bd7437c9d762623c8437ad | a2cc0f67ebd705c55191e25a05ba23d885fcc09b |

El toolkit pysentimiento (Pérez et al., 2021) y el modelo RoBERTuito (Pérez et al., 2022) se distribuyen con la nota **“open-source library for non-commercial use and scientific research purposes only”**. Los modelos se entrenaron con TASS 2020 y EmoEvent (Plaza del Arco et al., 2020); la licencia TASS es **Research/Non Commercial License Agreement**: uso interno, no comercial, solo investigación, no transferible y con firma para el dataset.

**Decisión:** el proyecto es académico/no comercial. No se despliega en una empresa sin autorización. Si el docente exige MIT/Apache, se cambia de modelo antes de implementar. El código se distribuye bajo MIT © 2026 Daniela Olave Alarcón, Jorge Enrique Gutiérrez Ramírez y Javier Henao Hernández.

## 1.4 Usuarios y relación con el curso

- **Agente de servicio al cliente:** recibe la lista priorizada y revisa primero los urgentes.
- **Jefe de experiencia:** consulta distribución de emociones y sentimiento.
- **Equipo técnico:** mantiene el pipeline, las pruebas y la trazabilidad.
- **Curso:** aplica el M1 (modularidad, Docker, pruebas), el M2 (CRISP-DM, Scrum, estimación), el M3 (servicio de IA) y el M4 (monitoreo y Model Card).

# 2. Objetivos y alcance

## 2.1 Objetivo general

Desarrollar EmoScope, una aplicación web mobile-first que clasifique sentimiento y emoción de comentarios de clientes en español con modelos preentrenados de Hugging Face, priorice los comentarios urgentes y permita revisar, medir y auditar los resultados sin entrenar un modelo desde cero.

## 2.2 Objetivos específicos

1. Integrar dos modelos de clasificación en español y responder en **p95 <= 1,5 s** por comentario en 2 vCPU/4 GB RAM.
2. Clasificar sentimiento (POS/NEU/NEG) y emoción (6 Ekman + others) con etiquetas en español.
3. Aplicar una regla de urgencia explícita con **recall >= 0,85** y **precisión >= 0,70** en una muestra etiquetada.
4. Ofrecer una interfaz mobile-first que funcione en 320, 375, 768 y 1440 px, con teclado, foco visible y contraste.
5. Procesar un CSV de **500 comentarios** en **<= 60 s** y rechazar archivos inválidos con mensajes claros.
6. Implementar **200+ pruebas** AAA, CI verde y `make check` reproducible.
7. Documentar Model Card, licencia, sesgos y límites; no usar generación de texto ni fine-tuning en el MVP.

## 2.3 Métricas de éxito

**Tabla 3. Métricas, unidad y condición**

| Dimensión | Métrica | Unidad | Condición de aceptación | Fuente |
|---|---|---|---|---|
| Negocio | Tiempo de primera respuesta de urgentes | horas | <= 4 h en piloto (desde 36 h) | Entrevista + reporte |
| Negocio | Reducción de triage manual | % | >= 30 % en muestra de 300 | Cronometraje |
| Modelo | Macro F1 emoción | 0-1 | >= 0,55 | Muestra etiquetada |
| Modelo | Macro F1 sentimiento | 0-1 | >= 0,70 | Muestra etiquetada |
| Urgencia | Recall de urgentes | 0-1 | >= 0,85 | Muestra etiquetada |
| Urgencia | Precisión de urgentes | 0-1 | >= 0,70 | Muestra etiquetada |
| Latencia | p95 por comentario | s | <= 1,5 s | Benchmark ES-03 |
| Lote | 500 comentarios | s | <= 60 s | Benchmark ES-03 |
| Calidad | Pruebas | número | >= 200 | pytest + CI |
| Cobertura | Cobertura de lógica | % | >= 80 % | pytest-cov |

La línea base de negocio es una hipótesis a validar; las métricas de modelo se miden sobre una muestra etiquetada, no sobre el conjunto de entrenamiento de TASS. Las dimensiones de adecuación funcional, eficiencia y fiabilidad siguen el marco ISO/IEC 25010 (2011).

## 2.4 Matriz In / Nice / Out

**Tabla 4. Alcance**

| In (MVP) | Nice (si alcanza) | Out (explícito) |
|---|---|---|
| Analizar un comentario y un CSV | Exportar resultados a CSV | Entrenamiento desde cero o fine-tuning en M2 |
| Sentimiento y emoción | Comparar dos modelos | Generación de texto o LLM generativo |
| Regla de urgencia y motivo | Tendencias por semana | Integración en vivo con redes sociales |
| Historial SQLite y estadísticas | Alertas por correo/Slack | Multiusuario, login y multi-tenant |
| UI mobile-first responsive | Tema claro/oscuro/sistema persistido | App móvil nativa |
| Docker, CI y 200+ pruebas | Panel de calibración | Producción comercial con licencia TASS |
| Model Card, licencia y límites | Pequeño conjunto de evaluación | Idiomas distintos al español |

El MVP no incluye autenticación ni alta disponibilidad; se documenta como decisión de alcance, no como olvido.

# 3. Solución técnica

## 3.1 Comparación de modelos

**Tabla 5. Alternativas evaluadas**

| Modelo | Tarea | Ventaja | Limitación | Decisión |
|---|---|---|---|---|
| pysentimiento/robertuito-emotion-analysis | Emoción español | Español, CPU, clasificación | Licencia no comercial/TASS | Elegido |
| pysentimiento/robertuito-sentiment-analysis | Sentimiento español | Español, CPU, POS/NEU/NEG | Misma licencia | Elegido |
| nlptown/bert-base-multilingual-uncased-sentiment | Estrellas | Simple | No da emoción; no es el objetivo | Descartado |
| openai/whisper-small | Voz a texto | Atractivo | Pesado, otro dominio, no aporta al MVP | Descartado |
| google/vit-base-patch16-224 | Imágenes | Línea del proyecto anterior | No es texto; fine-tuning costoso | Descartado |
| LLM generativo pequeño | Generación | Flexible | Alucinaciones, coste, evaluación difícil, texto generativo | Descartado |

La decisión no es “el modelo más grande”, sino el que resuelve la tarea en español, en CPU y sin entrenamiento. Los dos modelos de clasificación son adecuados; la licencia es la restricción principal.

## 3.2 Stack técnico

**Tabla 6. Stack**

| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.13 |
| Entorno | uv, pyproject.toml, uv.lock |
| Web | FastAPI + Jinja2 server-side (contrato v1) |
| UI | HTML/CSS mobile-first + Streamlit opcional como cliente HTTP |
| Inferencia | pysentimiento/RoBERTuito (modo transformers) o léxico demo |
| Persistencia | SQLite (MVP), interfaz de repositorio para migrar a PostgreSQL |
| Email | Resend con dominio verificado `javierhenao.com`; envío manual |
| Calidad | Ruff, ty, pytest, pre-commit, GitHub Actions |
| Contenedores | Docker + docker-compose |
| Despliegue | Local o servidor de prueba; Railway opcional en M3 |

La UI principal sigue siendo server-side y mobile-first; se separa en inicio, analizar, historial paginado, detalle, email, experimentos y modelo. Se añade un cliente Streamlit opcional que consume el mismo contrato HTTP para la demo de clase y no importa el modelo. La app es un monolito modular con interfaces claras, no tres microservicios gRPC en el MVP; gRPC queda como evolución de M3 si el curso lo exige.

## 3.3 Arquitectura

**Tabla 7. Componentes**

| Componente | Responsabilidad | No hace |
|---|---|---|
| `api/` | Contratos Pydantic, rutas v1, errores, app factory y templates | Inferencia directa |
| `service.py` | Orquesta análisis, urgencia, privacidad e historial | Renderizar HTML |
| `inference.py` | Adaptador demo/transformers | Acceso a base de datos |
| `urgent.py` | Regla de urgencia explícita | Descargar modelos |
| `csv_ingest.py` | Validar CSV y límites | Guardar archivos |
| `privacy.py` | Enmascarar PII | Decidir urgencia |
| `repository.py` | Persistir, paginar y consultar SQLite | Inferencia |
| `emailer.py` | Render, validación, rate limit y Resend | Persistir cuerpo o correo crudo |
| `templates/` y `static/` | UI mobile-first accesible por páginas | Lógica de negocio |
| `frontend/streamlit_app.py` | Cliente HTTP para demo | Cargar modelos o persistir |

Flujo: formulario/CSV -> validación -> adaptador de inferencia -> regla de urgencia -> redacción de PII -> repositorio -> resultado HTML/JSON. La Figura 1 (sección 3.5) resume el recorrido completo.

## 3.4 Contrato HTTP

| Método | Ruta | Uso | Respuesta |
|---|---|---|---|
| GET | `/` | Resumen y accesos rápidos | HTML |
| GET | `/analizar` | Formularios de entrada | HTML |
| GET | `/historial` | Historial paginado | HTML |
| GET | `/analisis/{id}` | Detalle y revisión | HTML |
| GET/POST | `/analisis/{id}/email` | Informe o respuesta con Resend | HTML |
| GET | `/experimentos` | Evidencia MLflow | HTML |
| GET | `/modelo` | Model Card y licencia | HTML |
| POST | `/analyze` | Analizar un comentario | Redirección al detalle |
| POST | `/batch` | Analizar CSV | Redirección al historial |
| POST | `/api/v1/predict` | Predicción individual | JSON v1 |
| POST | `/api/v1/predict/batch` | Lote CSV | JSON v1 |
| GET | `/api/v1/health` | Estado, versión y modelo cargado | JSON v1 |
| GET | `/api/v1/stats` | Estadísticas | JSON v1 |
| GET | `/api/v1/analyses` | Historial | JSON v1 |
| GET | `/api/v1/experiments` | Evidencia de runs MLflow | JSON v1 |
| GET | `/docs` | Swagger UI | HTML |
| — | `/api/analyze`, `/api/batch`, `/health` | Alias legados | JSON |

Los errores de entrada devuelven 422 (400 en alias legados); un archivo mayor a 10 MB devuelve 413; un modelo no disponible devuelve 503. Una entrada inválida nunca devuelve 500. El texto se limita a 2.000 caracteres y el lote a 500 filas. El contrato se versiona en `v1` y se exporta a `docs/openapi.json` con `make contract`.

## 3.5 Flujo completo

![Figura 1. Flujo de análisis de EmoScope](figures/pipeline.png)

**Figura 1.** Flujo de una solicitud: la validación y el enmascarado ocurren antes de persistir; la urgencia se calcula con una regla explícita y la salida conserva el motivo para revisión humana.

## 3.6 Privacidad y seguridad

- El texto se analiza en memoria y se guarda con correos, teléfonos, nombres, direcciones y cédulas enmascarados (con puntos, espacios o sin separadores).
- La exportación CSV vuelve a aplicar el enmascarado para cubrir registros antiguos y se genera en streaming desde SQLite.
- El enmascarado no oculta precios, horas ni tiempos de espera cuando el contexto lo indica; los nombres sin marcador, alias y direcciones sin palabra clave quedan fuera de cobertura.
- No se envían comentarios a un servicio externo; el modo real descarga pesos desde Hugging Face y ejecuta en CPU.
- La validación de idioma usa todos los idiomas de Lingua con carga perezosa; los marcadores léxicos de español evitan rechazar préstamos como «el delivery».
- No se guardan archivos CSV; solo se procesan sus filas.
- No hay secretos en el repositorio; `.env` está ignorado.
- El repositorio no contiene comentarios reales; las pruebas usan datos sintéticos.
- El sistema no automatiza respuestas ni decisiones disciplinarias; la revisión humana es obligatoria.

## 3.7 Controles de seguridad

- **Entrada:** límites de longitud, UTF-8 estricto, rechazo de NUL y duplicados; el CSV se procesa en memoria.
- **Navegador:** CSP con `script-src 'self'`, `X-Frame-Options: DENY`, `Referrer-Policy`, `no-store` en HTML/API y validación de `Origin` en formularios.
- **Acciones destructivas:** POST + token CSRF, cookie `HttpOnly`/`SameSite=Strict` y confirmación previa.
- **Email:** Resend con dominio verificado, consentimiento, rate limit e idempotencia; no se guarda el correo crudo ni el cuerpo.
- **Ejecución:** modo `demo` sin descargas; modo real local en CPU, sin enviar comentarios a terceros.
- **Cadena de suministro:** `uv.lock`, Dependabot y CI; commits de los modelos fijados y pesos fuera de Git.
- **Uso:** aviso de licencia visible, retención de 90 días y revisión humana antes de cualquier acción.

## 3.8 Radar de Relación (extensión)

El Radar de Relación (`/relacionamiento`) es una capa aditiva para el jefe de experiencia. Convierte el historial en un **proxy de recomendación** (promotores, pasivos y detractores), cuatro segmentos accionables, ciclo cerrado de detractores, causas con Fisher, alerta de pico con Wilson y un simulador de valor en riesgo. No reemplaza una encuesta NPS: su intervalo es referencial y el proxy se valida con encuestas reales `id,text,nps`.

La encuesta usa una tabla lateral `nps_scores`; no modifica `analyses`. Los IDs de encuesta se hashean para no persistir PII ni sobrescribir análisis normales. El informe interno no cuenta como contacto al cliente en el ciclo cerrado; solo las respuestas enviadas.

# 4. Cronograma y ruta crítica

## 4.1 Sprints

**Tabla 8. Sprints**

| Sprint | Fechas | Objetivo | Entregable |
|---|---|---|---|
| 1 | 23 - 26 nov | Fundación y definición | Repo estándar, Model Card, API base, documento M2 |
| 2 | 27 - 30 nov | Inferencia y datos | Adaptador, urgencia, CSV, historial |
| 3 | 1 - 4 dic | UI y contenedores | UI mobile-first, Docker/CI |
| 4 | 5 - 8 dic | Calidad | 200+ pruebas, benchmark, revisión |
| 5 | 9 - 12 dic | Evidencia | PDF/Word, Kanban, demo |
| 6 | 13 - 15 dic | Buffer | Correcciones, release y sustentación |

## 4.2 Gantt

![Figura 2. Gantt de los 12 tickets en seis sprints](figures/gantt.png)

**Figura 2.** Gantt de los 12 tickets. Las barras rojas son las tareas con holgura cero (ruta crítica); las rosadas tienen holgura y pueden solaparse. La correspondencia con los sprints está en la Tabla 9.

**Tabla 9. Gantt por sprints**

| Tarea | S1 | S2 | S3 | S4 | S5 | S6 |
|---|---|---|---|---|---|---|
| Fechas | 23-26 nov | 27-30 nov | 1-4 dic | 5-8 dic | 9-12 dic | 13-15 dic |
| ES-01 Repo estándar | X | | | | | |
| ES-02 Model Card/licencia | X | | | | | |
| ES-03 Adaptador | X | X | | | | |
| ES-04 API base | X | X | | | | |
| ES-05 Urgencia | | X | | | | |
| ES-06 CSV | | X | | | | |
| ES-07 Historial | | X | | | | |
| ES-08 UI mobile-first | | X | X | | | |
| ES-09 200+ pruebas | | | X | X | | |
| ES-10 Docker/CI | | X | X | | | |
| ES-11 PDF 7 capítulos | | | | X | X | |
| ES-12 Kanban/evidencias | | | | X | X | |

## 4.3 Ruta crítica

Duraciones: 1 punto = 0,5 día. El camino crítico es **ES-01 -> ES-02 -> ES-03 -> ES-05 -> ES-09 -> ES-11** (13 días). Con inicio el 23 de noviembre, cierra alrededor del 6 de diciembre; el buffer llega hasta el 15 de diciembre.

**Tabla 10. CPM**

| Tarea | Dur. (d) | Pred. | ES | EF | LS | LF | Holgura | Crítica |
|---|---:|---|---:|---:|---:|---:|---:|---|
| ES-01 | 1,5 | - | 0,0 | 1,5 | 0,0 | 1,5 | 0,0 | Sí |
| ES-02 | 1,0 | ES-01 | 1,5 | 2,5 | 1,5 | 2,5 | 0,0 | Sí |
| ES-03 | 2,5 | ES-02 | 2,5 | 5,0 | 2,5 | 5,0 | 0,0 | Sí |
| ES-04 | 2,5 | ES-01 | 1,5 | 4,0 | 2,5 | 5,0 | 1,0 | No |
| ES-05 | 1,5 | ES-03 | 5,0 | 6,5 | 5,0 | 6,5 | 0,0 | Sí |
| ES-06 | 1,5 | ES-04 | 4,0 | 5,5 | 5,0 | 6,5 | 1,0 | No |
| ES-07 | 1,5 | ES-04 | 4,0 | 5,5 | 5,0 | 6,5 | 1,0 | No |
| ES-08 | 2,5 | ES-04, ES-06 | 5,5 | 8,0 | 8,0 | 10,5 | 2,5 | No |
| ES-09 | 4,0 | ES-03, ES-04, ES-05, ES-06, ES-07 | 6,5 | 10,5 | 6,5 | 10,5 | 0,0 | Sí |
| ES-10 | 2,5 | ES-04 | 4,0 | 6,5 | 9,0 | 11,5 | 5,0 | No |
| ES-11 | 2,5 | ES-05, ES-08, ES-09 | 10,5 | 13,0 | 10,5 | 13,0 | 0,0 | Sí |
| ES-12 | 1,5 | ES-09, ES-10 | 10,5 | 12,0 | 11,5 | 13,0 | 1,0 | No |

## 4.4 Supuestos y capacidad

- Tres personas, dedicación intensiva de ~29 h/semana durante 23 días (23 nov – 15 dic): ~287 h teóricas para un backlog de 200 h.
- Acceso a una muestra anonimizada de comentarios y a entrevistas en el sprint 1.
- Hardware de desarrollo: 2 vCPU/4 GB RAM; el benchmark se ejecuta en ese entorno.
- Los modelos se descargan una vez y se cachean; no se entrenan.
- Si la muestra o las entrevistas se retrasan, la métrica de negocio se marca como no verificada y se reduce el alcance, no se inventa.
- El M2 se entrega al cierre del Sprint 6 (15 dic); definición y MVP se ejecutan en los mismos seis sprints. El plan no elimina la incertidumbre esencial del software (Brooks, 1987): por eso hay sprints cortos, revisión y buffer.

# 5. Historias, AC y estimación

## 5.1 Backlog de 12 tickets

**Tabla 11. Backlog**

| ID | Ticket | AC verificable | Pts / h | Responsable | Depende |
|---|---|---|---|---|---|
| ES-01 | Estandarizar repo | uv sync, make check y pre-commit verdes; CONSTITUTION, CI, PR template y labels | 3 / 12 | Javier | - |
| ES-02 | Model Card y licencia | Ficha con datos, métricas, sesgos, hardware, versión y enlaces; aviso académico | 2 / 8 | Jorge | ES-01 |
| ES-03 | Adaptador de inferencia | Dos modos; etiquetas y scores correctos; carga única; benchmark p95 | 5 / 20 | Jorge | ES-02 |
| ES-04 | API y contrato | /health, /api/analyze, /api/batch, /api/stats; validación y errores | 5 / 20 | Javier | ES-01 |
| ES-05 | Regla de urgencia | Umbral, motivo, pruebas y recall/precisión en muestra etiquetada | 3 / 12 | Jorge | ES-03 |
| ES-06 | Ingesta CSV | Valida id,text, UTF-8, duplicados, límites, 500 filas y PII | 3 / 12 | Daniela | ES-04 |
| ES-07 | Historial SQLite | Guarda, consulta, filtra urgentes, estadísticas y retención | 3 / 12 | Jorge | ES-04 |
| ES-08 | UI mobile-first | 320/375/768/1440; teclado, foco, contraste y etiquetas | 5 / 20 | Daniela | ES-04, ES-06 |
| ES-09 | 200+ pruebas | 200+ AAA, integración de API/CSV/repositorio y make check verde | 8 / 32 | Todos | ES-03...ES-08 |
| ES-10 | Docker y CI | Dockerfile, Compose, healthcheck, volumen y build en Actions | 5 / 20 | Javier | ES-04 |
| ES-11 | PDF 7 capítulos | Portada, índice, 7 capítulos, Gantt/CPM, 12 tickets y referencias | 5 / 20 | Daniela/Javier | ES-02, ES-08 |
| ES-12 | Kanban y evidencias | 12 tarjetas, AC, puntos/horas, enlaces y revisión | 3 / 12 | Daniela | ES-09, ES-10 |

Total: **50 puntos = 200 horas**. Con tres personas y 23 días (23 nov – 15 dic) es exigente pero viable; el backlog exige dedicación intensiva de cierre.

## 5.2 Kanban y Definition of Done

El proceso sigue Scrum (Schwaber & Sutherland, 2020) con sprints cortos de 3-4 días y estos roles:

- **Product Owner:** Javier Henao. Prioriza el backlog, define el alcance y acepta los incrementos.
- **Scrum Master:** Daniela Olave. Facilita ceremonias, elimina bloqueos y protege el WIP.
- **Development Team:** Jorge Gutiérrez (ML/Data), Daniela Olave (UX/UI) y Javier Henao (backend/CI).

Ceremonias: planning al inicio del sprint, daily de 15 minutos, review con demo y retrospectiva con una acción concreta. Artefactos: product backlog, sprint backlog e incremento potencialmente entregable.

- Columnas: Backlog, To do, In progress (WIP máximo 2), Done.
- DoD: código, prueba, revisión de otro integrante, `make check` verde, documentación y sin datos reales.
- Cada ticket se enlaza a una prueba y a una tarjeta; la trazabilidad está en `docs/BACKLOG_12_TICKETS.md`.
- El tablero se puede importar desde `docs/KANBAN.csv`; el enlace de GitHub Projects se agrega en el anexo cuando se publique el repo.

## 5.3 Trazabilidad

| Ticket | Prueba / evidencia |
|---|---|
| ES-01 | `tests/test_docs.py`, CI |
| ES-02 | `tests/test_model_card.py` |
| ES-03 | `tests/test_inference.py` |
| ES-04 | `tests/test_api.py` |
| ES-05 | `tests/test_urgent.py` |
| ES-06 | `tests/test_csv_ingest.py`, `tests/test_privacy.py` |
| ES-07 | `tests/test_repository.py` |
| ES-08 | `tests/test_web.py` |
| ES-09 | `pytest --collect-only` |
| ES-10 | `.github/workflows/ci.yml` |
| ES-11 | `docs/M2_EmoScope_Documento_Tecnico.pdf` |
| ES-12 | `docs/KANBAN.csv` |

# 6. Riesgos, ética y gobernanza

## 6.1 Registro de riesgos

**Tabla 12. Riesgos**

| Riesgo | Prob. | Impacto | Mitigación | Dueño | Fecha |
|---|---|---|---|---|---|
| Licencia no comercial/TASS | Alta | Alto | Aviso académico; si el docente exige MIT/Apache, cambiar de modelo | Javier | Sprint 1 |
| Sesgo de dominio (tuits vs clientes) | Alta | Alto | Evaluar en muestra de clientes; reportar subgrupos y errores; revisión humana | Jorge | Sprint 4 |
| Falso negativo en queja urgente | Media | Alto | Recall >= 0,85; umbral conservador; revisión humana | Jorge | Sprint 2 |
| PII en comentarios | Media | Alto | Enmascarar correos, teléfonos, nombres, direcciones y cédulas; no guardar CSV; retención 90 días | Daniela | Sprint 1 |
| Dos modelos consumen RAM | Media | Medio | Cargar una vez; CPU; límite de lote; 4 GB RAM | Javier | Sprint 2 |
| Retraso de datos/entrevistas | Media | Alto | Gate 0; muestra sintética para pruebas; declarar métricas no verificadas | Javier | Sprint 1 |
| Streamlit/mobile-first | Baja | Medio | UI server-side mobile-first; pruebas 320/375; no depender de Streamlit | Daniela | Sprint 3 |
| Alcance creep (fine-tuning, voz) | Media | Medio | In/Nice/Out; fine-tuning fuera del MVP; cambio por PR | Javier | Cada sprint |

## 6.2 Ética y privacidad

- **Human-in-the-loop:** el sistema prioriza, no sanciona ni responde automáticamente.
- **Transparencia:** se muestra el motivo de urgencia, la versión del modelo y la limitación de dominio.
- **Minimización:** solo se guarda el texto redactado; no se guardan CSV ni archivos originales. El redactor prioriza precisión contextual: distingue cédulas de precios, horas y esperas, pero no detecta nombres sin marcador, alias ni direcciones sin palabra clave.
- **Consentimiento:** si se usan comentarios reales, se anonimizan y se cuenta con autorización; en el repo solo hay datos sintéticos.
- **No comercial:** la licencia de los pesos se respeta; el proyecto no se vende ni se despliega en una empresa sin autorización.
- **Sesgos:** se reportan errores por emoción, sentimiento y subgrupo; no se afirma que el modelo sea justo.

## 6.3 Gobernanza y auditoría

- Model Card versionada en `docs/MODEL_CARD.md`; commits de los modelos fijados.
- `Analysis` guarda `model_version` y el motivo de urgencia.
- El repositorio tiene `CONSTITUTION.md`, PR template, CI, labels y `uv.lock`; no se incluyen secretos, datos reales ni pesos en Git.
- Retención de datos: 90 días para el MVP; borrado manual disponible en el repositorio.

# 7. Anexos y referencias

## 7.1 Repositorio y evidencias

- Repositorio privado: `https://github.com/javier-henao/emoscope` (git, PRs y CI; la protección técnica de `main` se activará con GitHub Pro); clon local en `~/Desktop/EmoScope`.
- Comandos: `uv sync`, `make check`, `make audit`, `make run`, `make pdf`. Pruebas: **705** (`pytest --collect-only`); contrato en `docs/openapi.json`.
- CI: `.github/workflows/ci.yml` (pre-commit, ty, pytest); contenedores: `Dockerfile` y `docker-compose.yml`.
- Evidencias: `docs/KANBAN.csv`, `docs/BACKLOG_12_TICKETS.md`, `docs/M2_EmoScope_Documento_Tecnico.pdf`, `docs/MODEL_CARD.md` y `docs/CRONOGRAMA.md`.
- MLflow: 3 runs en `docs/MLFLOW.md`; candidato `sensible-055` registrado como `emoscope-analyzer@candidate`, con recall 0,824 (no alcanza 0,85). La página `/experimentos` enlaza a la UI original (`Abrir MLflow`) y a cada run (`Ver run`) usando `MLFLOW_TRACKING_URI` y los identificadores de la evidencia.

## 7.2 Referencias

1. Brooks, F. P. (1987). No silver bullet: Essence and accidents of software engineering. *IEEE Computer, 20*(4), 10–19.
2. Hugging Face. (s. f.-a). *pysentimiento/robertuito-emotion-analysis* [Model card]. https://huggingface.co/pysentimiento/robertuito-emotion-analysis
3. Hugging Face. (s. f.-b). *pysentimiento/robertuito-sentiment-analysis* [Model card]. https://huggingface.co/pysentimiento/robertuito-sentiment-analysis
4. ISO/IEC. (2011). *ISO/IEC 25010:2011. Systems and software engineering — Systems and software Quality Requirements and Evaluation (SQuaRE) — System and software quality models*.
5. Pérez, J. M., Giudici, J. C., & Luque, F. (2021). *pysentimiento: A Python toolkit for sentiment analysis and SocialNLP tasks*. arXiv:2106.09462.
6. Pérez, J. M., Furman, D. A., Alonso Alemany, L., & Luque, F. M. (2022). *RoBERTuito: A pre-trained language model for social media text in Spanish*. LREC 2022, 7235–7243.
7. Plaza del Arco, F. M., Strapparava, C., Ureña López, L. A., & Martín-Valdivia, M. T. (2020). *EmoEvent: A multilingual emotion corpus based on different events*. LREC 2020, 1492–1498.
8. pysentimiento. (s. f.). *LICENSE.md*. https://github.com/pysentimiento/pysentimiento/blob/master/LICENSE.md
9. Schwaber, K., & Sutherland, J. (2020). *The Scrum Guide*. https://scrumguides.org
10. TASS. (2020). *Research/Non Commercial License Agreement*. http://tass.sepln.org/tass_data/download.php
