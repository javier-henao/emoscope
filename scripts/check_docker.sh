#!/usr/bin/env bash
# Construye la imagen, levanta el contenedor y verifica /health.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

IMAGE="${EMOSCOPE_DOCKER_IMAGE:-emoscope:local}"
CONTAINER="${EMOSCOPE_DOCKER_CONTAINER:-emoscope-smoke}"
PORT="${EMOSCOPE_DOCKER_PORT:-8001}"

cleanup() {
  docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM

if ! docker info >/dev/null 2>&1; then
  echo "Docker no está disponible. Inicia Docker Desktop o el daemon." >&2
  exit 1
fi

echo "Construyendo $IMAGE..."
docker build -t "$IMAGE" .

cleanup
echo "Levantando $CONTAINER en http://127.0.0.1:$PORT ..."
docker run -d --name "$CONTAINER" -p "$PORT:8000" "$IMAGE" >/dev/null

for _ in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
    echo "Docker OK: /health responde en http://127.0.0.1:$PORT/health"
    exit 0
  fi
  sleep 2
done

echo "El contenedor no respondió en 60 s. Logs:" >&2
docker logs "$CONTAINER" >&2 || true
exit 1
