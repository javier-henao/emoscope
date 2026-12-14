# RUNBOOK — EmoScope en producción académica (Módulo 4)

Este runbook describe cómo desplegar, operar y revertir el servicio público de
EmoScope en un Droplet de DigitalOcean. El despliegue se hace desde GitHub
Actions con una imagen publicada en GHCR y etiquetada con el SHA corto del
commit; no se construye nada a mano en el servidor.

## 1. Arquitectura desplegada

- **Droplet:** Ubuntu 24.04 LTS, 2 GB RAM (modo `demo`; usar 4 GB si se
  habilitara `transformers` o MLflow/Streamlit en el servidor).
- **Imagen:** `ghcr.io/javier-henao/emoscope:<sha-corto>` (paquete privado).
- **Compose de producción:** `docker-compose.prod.yml`.
  - `emoscope`: API FastAPI + UI Jinja, puerto interno 8000, `restart: unless-stopped`, volumen `emoscope-data` para SQLite y healthcheck.
  - `caddy`: proxy inverso HTTPS con Let's Encrypt, puertos 80/443, configuración en `Caddyfile`.
- **Dominio:** `emoscope.javierhenao.com` (registro A apuntando a la IP del Droplet).
- **Modo público:** `EMOSCOPE_MODEL_MODE=demo`. RoBERTuito está disponible con
  `uv sync --extra ml`, pero no se carga en el Droplet de 2 GB.
- **Secretos:** solo en GitHub Actions y en el Droplet; nunca en el repositorio,
  la imagen o este archivo.

## 2. Prerrequisitos

1. Droplet de DigitalOcean con Ubuntu 24.04 LTS y 2 GB de RAM.
2. Llave SSH dedicada para GitHub Actions:

   ```bash
   ssh-keygen -t ed25519 -a 100 -C "github-actions-emoscope" -f ~/.ssh/emoscope_deploy -N ""
   ```

   La clave pública se agrega al crear el Droplet (o a
   `/root/.ssh/authorized_keys`). La privada se guarda en el secreto
   `DROPLET_SSH_KEY` de GitHub.

3. DNS: registro `A` para `emoscope.javierhenao.com` apuntando a la IP del
   Droplet. Si se usa Cloudflare, dejar el proxy desactivado inicialmente
   (`DNS only`) para facilitar Let's Encrypt.

4. Firewall del Droplet:

   ```bash
   ufw allow 22/tcp
   ufw allow 80/tcp
   ufw allow 443/tcp
   ufw enable
   ```

   El puerto 8000 queda ligado a `127.0.0.1`; no se expone a Internet.

5. Endurecer SSH:

   ```bash
   sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
   sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin prohibit-password/' /etc/ssh/sshd_config
   systemctl reload ssh
   ```

6. Instalar Docker Engine y el plugin `docker compose` en el Droplet:

   ```bash
   curl -fsSL https://get.docker.com | sh
   docker --version
   docker compose version
   ```

7. Verificar acceso desde el equipo:

   ```bash
   ssh -i ~/.ssh/emoscope_deploy root@<DROPLET_HOST> 'docker --version && docker compose version'
   ```

## 3. Secretos y configuración en GitHub

En **Settings → Secrets and variables → Actions**:

| Nombre | Tipo | Valor |
|---|---|---|
| `DROPLET_HOST` | Secret | IP pública o nombre resoluble del Droplet |
| `DROPLET_USER` | Secret | `root` (o usuario con permisos Docker) |
| `DROPLET_SSH_KEY` | Secret | Contenido completo de la clave privada dedicada |
| `GHCR_READ_TOKEN` | Secret (opcional) | PAT clásico con scope **solo `read:packages`**; si no existe, el job de deploy usa el `GITHUB_TOKEN` integrado con permiso `packages: read` |
| `DEPLOY_ENABLED` | Variable | `true` cuando el Droplet y los secretos estén listos; si no existe o es `false`, el job de deploy se omite |

- Si se usa `GHCR_READ_TOKEN`, se crea en GitHub → Settings → Developer settings →
  Personal access tokens → Tokens (classic), con expiración corta y solo
  `read:packages`. No usar el token personal con permisos de escritura. Si no se
  configura, el workflow usa `GITHUB_TOKEN` (válido solo durante el job) para el
  login temporal en el Droplet.
- El job de publicación usa `GITHUB_TOKEN` con `packages: write`; el paquete
  debe quedar privado en GitHub → Packages.
- Nunca copiar tokens a este repositorio, a `Caddyfile`, a `docker-compose.prod.yml`
  ni a la imagen. Si un token se filtra: rotarlo, retirarlo y revisar
  `git log -p | grep -i token`.

## 4. Pipeline CI/CD

El workflow `.github/workflows/ci.yml` tiene estas etapas:

1. **Calidad** (siempre): `pre-commit`, `ty`, `pytest` con cobertura mínima 90 %,
   contrato OpenAPI y comandos documentados. Usa `uv sync --locked --all-groups
   --extra frontend`.
2. **Docker** (depende de Calidad): construye la imagen, ejecuta el smoke test
   del contenedor, valida `docker-compose.prod.yml` y ejecuta `make docker-check`.
3. **Publicación** (en `Docker`, solo `push`/`workflow_dispatch` sobre `main`):
   etiqueta la imagen ya probada con el SHA corto del commit y la sube a
   `ghcr.io/javier-henao/emoscope:<sha-corto>`. No usa `latest`.
4. **Deploy** (depende de Docker, solo en `main` y si `DEPLOY_ENABLED=true`):
   copia `docker-compose.prod.yml`, `Caddyfile` y `scripts/deploy_remote.sh` al
   Droplet, hace login temporal en GHCR, ejecuta `deploy_remote.sh deploy
   ghcr.io/javier-henao/emoscope:<sha-corto>` y verifica
   `https://emoscope.javierhenao.com/health`.

La regla es: **si falla una prueba o el lint, la imagen no se publica**. Todo
deploy se hace desde [GitHub Actions](../../actions).

## 5. Despliegue paso a paso

### Primera vez

1. Verificar que `DEPLOY_ENABLED=true` y que los cuatro secretos existen.
2. Ejecutar el workflow sobre `main` (push o `workflow_dispatch`). El job
   `Deploy` crea `/opt/emoscope`, copia los archivos y crea `.env` con
   `DOMAIN=emoscope.javierhenao.com`, `EMOSCOPE_MODEL_MODE=demo` y la imagen
   actual.
3. Caddy solicita el certificado Let's Encrypt al primer arranque; puede tardar
   unos segundos mientras el DNS se propaga.
4. Verificar desde Internet:

   ```bash
   curl -fsS https://emoscope.javierhenao.com/health
   curl -fsS https://emoscope.javierhenao.com/api/v1/health
   ```

   Debe responder `200` con `status: "ok"` y `model_mode: "demo"`.

### Despliegue manual desde el Droplet (alternativa de emergencia)

```bash
ssh -i ~/.ssh/emoscope_deploy root@<DROPLET_HOST>
cd /opt/emoscope
docker compose --env-file .env -f docker-compose.prod.yml ps
bash deploy_remote.sh deploy ghcr.io/javier-henao/emoscope:<sha-corto>
```

Si el paquete es privado y no hay sesión en GHCR:

```bash
echo "$GHCR_READ_TOKEN" | docker login ghcr.io -u javier-henao --password-stdin
bash deploy_remote.sh deploy ghcr.io/javier-henao/emoscope:<sha-corto>
```

El script guarda la imagen anterior en `.previous_image`, actualiza `.env`,
hace `pull` de la nueva imagen, `up -d --no-build`, espera `/health` local y,
si falla, intenta volver automáticamente a la imagen anterior.

## 6. Rollback

### Rollback automático

Si el health check local falla después del deploy, `scripts/deploy_remote.sh`
restaura la imagen de `.previous_image`, ejecuta `compose up -d --no-build` y
vuelve a comprobar `/health`. El job de GitHub Actions termina en rojo para
avisar del incidente.

### Rollback manual

```bash
ssh -i ~/.ssh/emoscope_deploy root@<DROPLET_HOST>
cd /opt/emoscope
cat .current_image
cat .previous_image
bash deploy_remote.sh rollback
curl -fsS http://127.0.0.1:8000/health
curl -fsS https://emoscope.javierhenao.com/health
```

- El rollback **no borra** el volumen SQLite `emoscope-data`.
- No ejecutar `docker compose down -v` en producción: elimina los datos.
- Si la imagen anterior ya no está en el Droplet (por ejemplo, tras `docker image
  prune`), autenticarse en GHCR y hacer `docker pull` de ese tag antes del
  rollback.
- **Prueba obligatoria antes de la sustentación:** desplegar una versión,
  desplegar otra y ejecutar el rollback; registrar fecha, SHA nuevo, SHA
  anterior y salida de `/health`.

## 7. Operación y diagnóstico

```bash
# Estado de contenedores y healthcheck
docker compose --env-file .env -f docker-compose.prod.yml ps
docker inspect --format='{{json .State.Health}}' "$(docker compose --env-file .env -f docker-compose.prod.yml ps -q emoscope)"

# Logs en tiempo real
docker compose --env-file .env -f docker-compose.prod.yml logs -f --tail=200 emoscope
docker compose --env-file .env -f docker-compose.prod.yml logs -f --tail=200 caddy

# Salud local y pública
curl -i http://127.0.0.1:8000/health
curl -i https://emoscope.javierhenao.com/health

# Reinicio controlado sin SSH durante la demo
docker compose --env-file .env -f docker-compose.prod.yml restart emoscope
```

- `restart: unless-stopped` reinicia el contenedor si el proceso cae.
- El healthcheck se ejecuta cada 30 s con timeout de 5 s y 3 reintentos.
- Caddy renueva automáticamente los certificados TLS; revisar sus logs si falla
  un challenge de Let's Encrypt.
- No hace falta entrar por SSH para reiniciar el servicio durante la demo; si
  el contenedor está caído, el fallo es de despliegue y se debe diagnosticar
  con logs.

### Fallos típicos

| Síntoma | Causa probable | Acción |
|---|---|---|
| `ImportError: libGL.so.1` | Dependencia gráfica en imagen slim si se añade OpenCV/ML | Usar paquete headless o instalar `libgl1`/`libglib2.0-0`; en EmoScope demo no aplica |
| Timeout a `IP:8000` | Firewall cerrado o puerto no expuesto | Verificar `ufw`, DNS y Caddy; no abrir 8000 a Internet |
| CI verde, prod falla | Variables/secretos distintos, imagen no fijada o RAM insuficiente | Revisar `docker compose logs`, `/health` y recursos; comparar `.env` |
| Token en historial | Secreto commiteado | Rotarlo, limpiar historial y usar GitHub Secrets; verificar `git log -p | grep -i token` |
| Rollback imposible | `.previous_image` vacío o imagen borrada | Mantener tags por SHA y no hacer prune; reautenticar GHCR y hacer pull del tag anterior |
| `/health` en `degraded` | Modelo no cargó o falta extra `ml` | Revisar `EMOSCOPE_MODEL_MODE` y logs; en demo debe ser `ok` |
| Caddy no obtiene certificado | DNS no apunta al Droplet, puerto 80/443 cerrado o proxy Cloudflare activo | Revisar `dig`, firewall y logs de Caddy; usar DNS only inicialmente |

## 8. Seguridad y secretos

- Llave SSH dedicada solo para deploy; nunca reutilizar la llave personal.
- Deshabilitar autenticación por contraseña en SSH.
- Permisos mínimos: `GITHUB_TOKEN` de escritura solo para el job de publicación;
  `GHCR_READ_TOKEN` solo `read:packages`.
- No exponer `/docs` ni la API sin HTTPS; no abrir 8000/5050/8501 a Internet.
- No subir `.env`, bases SQLite, `mlruns/`, pesos ni comentarios reales al
  repositorio.
- Email opcional en producción: definir `EMOSCOPE_EMAIL_ENABLED=true` y
  `EMOSCOPE_RESEND_API_KEY` en `/opt/emoscope/.env` (permisos 600); el compose
  de producción los pasa al contenedor. Nunca versionar la API key.
- Si se filtra un secreto: rotarlo, revocarlo, limpiar el historial y avisar al
  equipo.

## 9. Costos y responsabilidad

- Droplet 2 GB: aproximadamente USD 12/mes (facturación por hora); con el
  crédito de USD 5 alcanza para unos días de trabajo.
- Destruir el Droplet al terminar la entrega/curso y verificar que no queden
  volúmenes ni snapshots facturables.
- GHCR: gratuito para paquetes públicos y con límite en privados; la imagen es
  pequeña en modo demo.
- El dataset no se sube al servidor; solo el código y la imagen. No almacenar
  datos de clientes reales innecesariamente.

## 10. Checklist de verificación antes de la sustentación

- [ ] `https://emoscope.javierhenao.com/health` responde 200 con `status: ok`.
- [ ] `https://emoscope.javierhenao.com/api/v1/health` responde 200.
- [ ] `https://emoscope.javierhenao.com/docs` (Swagger) carga por HTTPS.
- [ ] CI `Calidad`, `Docker` y `Deploy` en verde sobre `main`.
- [ ] Imagen publicada en GHCR con tag de SHA corto (sin `latest`).
- [ ] `docker compose ps` muestra `emoscope` y `caddy` sanos.
- [ ] Rollback ejecutado al menos una vez con evidencia.
- [ ] `MODEL_CARD.md` y `RUNBOOK.md` presentes en la raíz.
- [ ] `mlruns/` local limpio con 3 runs y alias `Production` documentado.
- [ ] Cero credenciales o `.h5` en Git.
- [ ] Demo ensayada con dato ciego y sin SSH.

## 11. Evidencia de rollback

| Fecha | SHA desplegado | SHA anterior (rollback) | Resultado `/health` | Responsable |
|---|---|---|---|---|
| 2026-12-14 | `ghcr.io/javier-henao/emoscope:083a718` | `ghcr.io/javier-henao/emoscope:2befbf4` | `200 OK`, `status: ok` local y público | Javier |

Prueba realizada en el Droplet con `bash deploy_remote.sh rollback`: el contenedor
se recreó con la imagen anterior, pasó el healthcheck y la URL pública siguió
respondiendo. Después se restauró `083a718` con `workflow_dispatch` (run
`49336778112`). El despliegue actual se verifica en
`https://emoscope.javierhenao.com/health`.
