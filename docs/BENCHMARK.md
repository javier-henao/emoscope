# Benchmark — EmoScope

**Estado:** protocolo definido; medición en modo `transformers` pendiente del
ticket ES-03. No se reportan cifras no medidas.

## 1. Objetivo

Verificar dos umbrales del M2:

| Métrica | Umbral | Entorno |
|---|---|---|
| Latencia p95 por comentario | <= 1,5 s | 2 vCPU, 4 GB RAM, CPU |
| Lote de 500 comentarios | <= 60 s | mismo entorno |

## 2. Protocolo

1. Ejecutar `uv sync --extra ml` y descargar los dos modelos una sola vez.
2. Calentar el runtime con 20 inferencias descartadas.
3. Medir 200 comentarios sintéticos de 20-200 caracteres.
4. Registrar p50, p95 y p99 con `time.perf_counter`.
5. Medir un CSV de 500 filas con `POST /api/batch`.
6. Repetir tres veces y reportar la mediana de cada estadístico.
7. Anotar CPU, RAM, versión de Python, `uv.lock` y commits de los modelos.

## 3. Comandos

```bash
uv sync --extra ml
EMOSCOPE_MODEL_MODE=transformers make run
```

```bash
uv run python scripts/benchmark.py --rows 200 --repeat 3
```

> El script `scripts/benchmark.py` se agrega en ES-03. Hasta entonces este
> documento fija el método para que la medición sea reproducible y no una
> impresión informal.

## 4. Resultados

| Fecha | Modo | p50 | p95 | Lote 500 | Hardware | Responsable |
|---|---|---:|---:|---:|---|---|
| pendiente | transformers | — | — | — | 2 vCPU / 4 GB | Jorge |

## 5. Lectura

- Si p95 > 1,5 s: reducir longitud máxima, cachear resultados repetidos o
  evaluar un modelo más pequeño; no se sube el umbral sin justificarlo.
- Si el lote de 500 supera 60 s: procesar por streaming y mostrar progreso, o
  reducir el máximo por solicitud.
- El modo `demo` no se usa para afirmar latencia de producción: solo para
  pruebas y CI.
