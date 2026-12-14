# Model Card — EmoScope

**Versión del documento:** 1.0 · **Fecha:** 15 de diciembre de 2026
**Uso previsto:** académico, educativo y de investigación. **No comercial.**

## 1. Modelos

| Campo | Emoción | Sentimiento |
|---|---|---|
| Modelo | `pysentimiento/robertuito-emotion-analysis` | `pysentimiento/robertuito-sentiment-analysis` |
| Tarea | 6 emociones Ekman + `others` | `POS` / `NEU` / `NEG` |
| Idioma | Español | Español |
| Base | RoBERTuito (RoBERTa de tuits) | RoBERTuito |
| Datos | TASS 2020 Task 2 (~5.000 tuits) | TASS 2020 (~5.000 tuits) |
| Métrica reportada | Macro F1 **0.560** | Macro F1 **0.705** |
| Pesos | 435 MB | 435 MB |
| Versión fijada | `bcd6835f4d1ab1a061bd7437c9d762623c8437ad` | `a2cc0f67ebd705c55191e25a05ba23d885fcc09b` |
| Licencia | No declarada en el Model Card; `pysentimiento` es no comercial/investigación | Igual |
| Hardware | CPU; ~2 GB RAM para los dos modelos | CPU; mismo runtime |

## 2. Uso previsto

- Priorizar comentarios de clientes en español para revisión humana.
- Clasificar sentimiento y emoción en un tablero interno.
- Apoyar la decisión “qué comentario atender primero”.
- Actividad académica del Módulo 2 del curso de IA.

## 3. Fuera de alcance

- Diagnóstico clínico, legal o financiero.
- Decisiones automáticas sin revisión humana.
- Producción comercial: la licencia de los pesos no lo permite sin autorización.
- Idiomas distintos al español.
- Entrenamiento o fine-tuning en el MVP (queda como trabajo futuro/M4, condicionado a datos, licencia y ética).

## 4. Licencia y restricciones

El archivo [`LICENSE.md` de pysentimiento](https://github.com/pysentimiento/pysentimiento/blob/master/LICENSE.md) indica:

> “pysentimiento is an open-source library for **non-commercial use and scientific research purposes only**.”

Los modelos fueron entrenados con **TASS 2020**, cuya licencia es un
**Research/Non Commercial License Agreement**: uso interno, no comercial, solo
investigación, no transferible y con firma para acceder al dataset
([licencia TASS](http://tass.sepln.org/tass_data/download.php)).

**Copyright del código:** © 2026 Daniela Olave Alarcón, Jorge Enrique Gutiérrez Ramírez y Javier Henao Hernández (MIT).

**Decisión del proyecto:** uso académico/no comercial, con atribución y sin
despliegue comercial. Si el docente o una empresa exigen una licencia permisiva
tipo MIT/Apache, se debe cambiar de modelo antes de implementar.

## 5. Datos y evaluación

- Entrenamiento: TASS 2020, tuits en español; no son reseñas de clientes.
- Evaluación del modelo original: macro F1 0.560 (emoción) y 0.705 (sentimiento).
- Evaluación del proyecto: **60 comentarios sintéticos etiquetados** en
  `data/evaluation/comments_labeled.csv`, registrados en MLflow con tres políticas
  de urgencia. La muestra real de 200–300 comentarios sigue pendiente.
- No se usarán comentarios reales en el repositorio; solo datos sintéticos o anonimizados.

### 5.1 Evaluación local en MLflow

| Run | Umbral | Recall urgente | Precisión urgente | F1 urgente | F1 sentimiento | F1 emoción |
|---|---|---:|---:|---:|---:|---:|
| baseline-070 | 0,70 | 0,294 | 1,000 | 0,455 | 0,950 | 0,911 |
| **sensible-055** | **0,55** | **0,824** | **0,824** | **0,824** | 0,950 | 0,911 |
| conservadora-085 | 0,85 | 0,000 | 0,000 | 0,000 | 0,950 | 0,911 |

**Candidato y despliegue académico:** `sensible-055`, registrado como
`emoscope-analyzer` versión 1 con alias `candidate` y `Production`. El alias
`Production` se usa únicamente para el despliegue académico del servicio en modo
`demo` (tags `validation=no-alcanza-recall` y `deployment=academic-demo`); **no
es una promoción comercial validada**: el recall urgente 0,824 no alcanza el
objetivo 0,85. El detalle, las matrices de confusión y los subgrupos están en
[`docs/MLFLOW.md`](./MLFLOW.md) y [`docs/experiments/`](./experiments/).

Estas métricas **no son comparables** con el macro F1 0,560/0,705 del modelo
RoBERTuito: provienen del léxico demo sobre una muestra sintética. Sirven para
probar el proceso de experimentación, no para afirmar calidad del modelo real.

### 5.2 Proxy de recomendación (Radar de Relación)

El Radar traduce sentimiento y emoción en una postura tipo NPS (promotor,
pasivo, detractor). **No es un NPS oficial**: es un proxy desde el texto. Se
evaluó su fidelidad frente a las etiquetas humanas de la misma muestra
(`scripts/evaluate_nps_proxy.py`, detalle en
[`docs/experiments/nps-proxy/`](./experiments/nps-proxy/)):

| Modelo | Umbral promotor | Exactitud | Kappa de Cohen | Sesgo del índice |
|---|---:|---:|---:|---:|
| demo-lexicon-0.1 | 0,60 | 0,967 | 0,950 | +3 pts |
| demo-lexicon-0.1 | 0,70 | 0,633 | 0,450 | −30 pts |

El umbral 0,60 está calibrado sobre el léxico demo; con RoBERTuito debe repetirse
el barrido. Esto mide fidelidad, **no** validez externa: no prueba que el proxy
coincida con la nota 0-10 de un cliente. Esa validación requiere una encuesta
real cargada en `/relacionamiento`. La kappa 0,95 es en muestra sintética y
está influida por el mismo conjunto usado para calibrar el léxico.

**Validación con encuesta (issue #8).** `scripts/validate_nps_survey.py` cruza
la nota 0-10 de una encuesta `id,text,nps` con el proxy del mismo comentario y
reporta, por ola (nombre, fechas de recolección y fuente real o sintética), la
brecha encuesta − proxy con IC 95 % de diferencias pareadas, la kappa de Cohen
y la matriz de confusión. El Radar muestra el mismo IC y la kappa al cargar una
encuesta. Solo se versionan agregados, nunca comentarios ni identificadores.

| Ola | Fuente | n | Brecha (IC 95 %) | Kappa |
|---|---|---:|---:|---:|
| demo | sintética | 24 | +0,0 (−37,3 a +37,3) | 0,473 |

Con la encuesta sintética la kappa **no** alcanza 0,60. **Aún no hay una ola
real**: hasta cargarla, el proxy es orientativo y no debe presentarse como NPS.

## 6. Sesgos y limitaciones

- Dominio: tuits, no reseñas de clientes; sarcasmo, ironía y lenguaje corporativo.
- Dialectos y registros de español limitados.
- Clases desbalanceadas; la emoción `others` puede absorber casos ambiguos.
- Un falso negativo en una queja urgente es costoso: la regla de urgencia debe
  tener alta recall y revisión humana.
- El modelo no explica sus decisiones; el sistema no debe presentar la probabilidad
  como certeza.
- El recall urgente del candidato demo es 0,824 < 0,85; el canal `app` y los
  clientes nuevos tienen menor recall (0,667).
- La muestra de evaluación es sintética y pequeña (60 casos); no representa la
  distribución real de PQRS.
- El modelo real no se ha evaluado todavía en este proyecto.
- El proxy de recomendación es una estimación desde el texto, no una encuesta
  NPS; el Radar muestra un intervalo referencial y oculta las causas con menos
  de 10 comentarios. El intervalo no corrige el sesgo de auto-selección.

## 7. Hardware y rendimiento

- Dos pesos de ~435 MB = ~870 MB; el runtime de PyTorch/Transformers suma RAM.
- Mínimo recomendado: **2 vCPU, 4 GB RAM, 2 GB de disco**.
- Objetivo: latencia p95 <= 1,5 s por comentario en CPU; lote de 500 <= 60 s.
- El benchmark se ejecuta en el ticket ES-03 y se registra en `docs/BENCHMARK.md`.
- El servicio público del Módulo 4 corre en modo `demo` sobre un Droplet de 2 GB;
  RoBERTuito requiere `uv sync --extra ml`, pesos descargados y más RAM.

## 8. Reproducibilidad

- Fijar los commits de los modelos y el `uv.lock`.
- Modo `demo` por defecto para pruebas/CI; modo `transformers` con `uv sync --extra ml`.
- No descargar modelos en cada request: cargar una vez y cachear.
- Registrar versión del modelo en cada análisis (`model_version`).

## 9. Contacto y responsabilidad

- **Equipo:** Daniela Olave Alarcón, Jorge Enrique Gutiérrez Ramírez y Javier Henao Hernández.
- **Curso:** Desarrollo de Proyectos de Inteligencia Artificial · UAO 2026-6B.
- **Uso:** académico/no comercial; revisión humana obligatoria.

## 10. Referencias

- Pérez et al. (2021). *pysentimiento: A Python Toolkit for Sentiment Analysis and SocialNLP tasks*. arXiv:2106.09462.
- Pérez et al. (2022). *RoBERTuito: a pre-trained language model for social media text in Spanish*. LREC 2022.
- Plaza del Arco et al. (2020). *EmoEvent: A multilingual emotion corpus based on different events*. LREC 2020.
- Hugging Face: [emotion](https://huggingface.co/pysentimiento/robertuito-emotion-analysis), [sentiment](https://huggingface.co/pysentimiento/robertuito-sentiment-analysis).
- Reichheld, F. F. (2003). The one number you need to grow. *Harvard Business Review, 81*(12), 46–54.
- Landis, J. R., y Koch, G. G. (1977). The measurement of observer agreement for categorical data. *Biometrics, 33*(1), 159–174.
- Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *JASA, 22*(158), 209–212.
- TASS 2020: [licencia y datos](http://tass.sepln.org/tass_data/download.php).
