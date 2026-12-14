#!/usr/bin/env bash
# Despliegue y rollback remoto de EmoScope en el Droplet.
# Uso:
#   bash deploy_remote.sh deploy ghcr.io/javier-henao/emoscope:<sha-corto>
#   bash deploy_remote.sh rollback
#
# Requiere Docker Engine + docker compose v2 y los archivos
# docker-compose.prod.yml y Caddyfile en APP_DIR (por defecto /opt/emoscope).
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/emoscope}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
ENV_FILE="${ENV_FILE:-.env}"
ACTION="${1:-deploy}"

cd "$APP_DIR"

if [ ! -f "$ENV_FILE" ]; then
  cat >"$ENV_FILE" <<'EOF'
DOMAIN=emoscope.javierhenao.com
EMOSCOPE_MODEL_MODE=demo
EMOSCOPE_PORT=8000
EMOSCOPE_PUBLIC_BASE_URL=https://emoscope.javierhenao.com
EOF
  chmod 600 "$ENV_FILE"
fi

set -a
# shellcheck disable=SC1090
. "./$ENV_FILE"
set +a

PORT="${EMOSCOPE_PORT:-8000}"

set_env() {
  local key="$1" value="$2"
  if grep -q "^${key}=" "$ENV_FILE"; then
    sed -i "s|^${key}=.*|${key}=${value}|" "$ENV_FILE"
  else
    printf '%s=%s\n' "$key" "$value" >>"$ENV_FILE"
  fi
  # El proceso ya cargó .env con `set -a`; actualizar también el entorno
  # evita que Compose use el valor anterior (el entorno tiene prioridad).
  export "${key}=${value}"
}

health_ok() {
  local i
  for i in $(seq 1 30); do
    if curl -fsS "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
  done
  return 1
}

compose() {
  docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"
}

logout_ghcr() {
  docker logout ghcr.io >/dev/null 2>&1 || true
}

if [ -n "${GHCR_READ_TOKEN:-}" ]; then
  printf '%s' "$GHCR_READ_TOKEN" | docker login ghcr.io -u "${GHCR_USER:-javier-henao}" --password-stdin >/dev/null
fi

trap logout_ghcr EXIT

case "$ACTION" in
  deploy)
    NEW_IMAGE="${2:?Uso: deploy_remote.sh deploy <imagen:tag>}"
    CURRENT_IMAGE="$(cat .current_image 2>/dev/null || true)"
    if [ -n "$CURRENT_IMAGE" ]; then
      printf '%s\n' "$CURRENT_IMAGE" >.previous_image
    fi
    set_env EMOSCOPE_IMAGE "$NEW_IMAGE"
    compose pull emoscope
    compose up -d --no-build
    if health_ok; then
      printf '%s\n' "$NEW_IMAGE" >.current_image
      echo "Deploy OK: $NEW_IMAGE"
      exit 0
    fi
    echo "Health check local falló para $NEW_IMAGE; revisando logs y rollback..." >&2
    compose logs --tail=100 emoscope >&2 || true
    if [ -n "$CURRENT_IMAGE" ]; then
      set_env EMOSCOPE_IMAGE "$CURRENT_IMAGE"
      compose up -d --no-build
      if health_ok; then
        printf '%s\n' "$CURRENT_IMAGE" >.current_image
        echo "Rollback OK: $CURRENT_IMAGE" >&2
        exit 1
      fi
    fi
    echo "Rollback falló; requiere intervención manual." >&2
    exit 1
    ;;
  rollback)
    if [ ! -f .previous_image ]; then
      echo "No hay .previous_image; no se puede hacer rollback." >&2
      exit 1
    fi
    PREVIOUS_IMAGE="$(cat .previous_image)"
    CURRENT_IMAGE="$(cat .current_image 2>/dev/null || true)"
    set_env EMOSCOPE_IMAGE "$PREVIOUS_IMAGE"
    compose up -d --no-build
    if health_ok; then
      printf '%s\n' "$PREVIOUS_IMAGE" >.current_image
      if [ -n "$CURRENT_IMAGE" ]; then
        printf '%s\n' "$CURRENT_IMAGE" >.previous_image
      fi
      echo "Rollback OK: $PREVIOUS_IMAGE"
      exit 0
    fi
    echo "El rollback a $PREVIOUS_IMAGE no pasó el health check." >&2
    compose logs --tail=100 emoscope >&2 || true
    exit 1
    ;;
  *)
    echo "Uso: deploy_remote.sh {deploy <imagen:tag>|rollback}" >&2
    exit 2
    ;;
esac
