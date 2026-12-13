#!/usr/bin/env bash
# Levanta API, Streamlit y MLflow con los puertos locales del proyecto.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

API_PORT="${EMOSCOPE_API_PORT:-8000}"
FRONTEND_PORT="${EMOSCOPE_FRONTEND_PORT:-8501}"
MLFLOW_PORT="${EMOSCOPE_MLFLOW_PORT:-5050}"
RUN_DIR="$ROOT/.run"

mkdir -p "$RUN_DIR" mlruns/artifacts

pids=()
cleanup() {
  local code=$?
  trap - EXIT INT TERM
  for pid in "${pids[@]:-}"; do
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
  for pid in "${pids[@]:-}"; do
    wait "$pid" 2>/dev/null || true
  done
  if [ "$code" -eq 0 ]; then
    echo "Stack detenido."
  fi
  exit "$code"
}
trap cleanup EXIT INT TERM

port_in_use() {
  command -v lsof >/dev/null 2>&1 &&
    lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1
}

for port in "$API_PORT" "$FRONTEND_PORT" "$MLFLOW_PORT"; do
  if port_in_use "$port"; then
    echo "El puerto $port ya está en uso. Detén el proceso o cambia el puerto." >&2
    exit 1
  fi
done

echo "Iniciando EmoScope..."
echo "  API:        http://127.0.0.1:$API_PORT"
echo "  Streamlit:  http://127.0.0.1:$FRONTEND_PORT"
echo "  MLflow:     http://127.0.0.1:$MLFLOW_PORT"
echo "  Logs:       $RUN_DIR/*.log"
echo

MLFLOW_TRACKING_URI="http://127.0.0.1:$MLFLOW_PORT" \
  uv run uvicorn emoscope.api:app \
  --host 127.0.0.1 --port "$API_PORT" \
  >"$RUN_DIR/api.log" 2>&1 &
pids+=("$!")

EMOSCOPE_API_URL="http://127.0.0.1:$API_PORT" \
MLFLOW_TRACKING_URI="http://127.0.0.1:$MLFLOW_PORT" \
  uv run --extra frontend streamlit run frontend/streamlit_app.py \
  --server.address 127.0.0.1 --server.port "$FRONTEND_PORT" --server.headless true \
  >"$RUN_DIR/frontend.log" 2>&1 &
pids+=("$!")

MLFLOW_DISABLE_AGENT_HINT=1 \
  uv run --extra experiments mlflow server \
  --backend-store-uri sqlite:///mlruns/mlflow.db \
  --artifacts-destination "$ROOT/mlruns/artifacts" \
  --host 127.0.0.1 --port "$MLFLOW_PORT" \
  >"$RUN_DIR/mlflow.log" 2>&1 &
pids+=("$!")

if command -v curl >/dev/null 2>&1; then
  ready=0
  for _ in $(seq 1 60); do
    if curl -fsS "http://127.0.0.1:$API_PORT/health" >/dev/null 2>&1; then
      ready=1
      break
    fi
    if ! kill -0 "${pids[0]}" 2>/dev/null; then
      echo "La API se detuvo. Revisa $RUN_DIR/api.log" >&2
      tail -n 20 "$RUN_DIR/api.log" >&2 || true
      exit 1
    fi
    sleep 1
  done
  if [ "$ready" -ne 1 ]; then
    echo "La API no respondió en 60 s. Revisa $RUN_DIR/api.log" >&2
    exit 1
  fi
  echo "API lista. Abre http://127.0.0.1:$API_PORT/"
else
  echo "curl no está disponible; no se verificó la salud de la API."
fi

echo "Presiona Ctrl+C para detener los tres servicios."
while true; do
  for pid in "${pids[@]}"; do
    if ! kill -0 "$pid" 2>/dev/null; then
      echo "Un servicio se detuvo. Revisa los logs en $RUN_DIR." >&2
      exit 1
    fi
  done
  sleep 2
done
