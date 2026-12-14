# Trabajo en equipo y nuevas implementaciones

**Repositorio:** [`javier-henao/emoscope`](https://github.com/javier-henao/emoscope) · **Visibilidad:** privado

Esta guía define cómo trabajamos desde GitHub: accesos, ramas, issues, PRs,
revisión, merge y criterios para una nueva implementación.

> La fuente técnica sigue siendo [`CONSTITUTION.md`](../CONSTITUTION.md). Si hay
> conflicto, manda la constitución y se actualiza en el mismo PR.

## 1. Equipo y permisos

| Persona | Usuario | Permiso | Puede |
|---|---|---|---|
| Javier Henao | `@javier-henao` | Admin | Configurar el repo, invitar, proteger `main`, mergear |
| Daniela Olave | `@danielaolave-dot` | Write | Crear ramas, push, abrir PRs y revisar |
| Jorge Gutiérrez | `@jorgeenrgutierrez-gif` | Write | Crear ramas, push, abrir PRs y revisar |

Nadie hace push directo a `main`. El flujo es siempre **rama → PR → revisión →
squash merge**.

## 2. Primer acceso

1. Aceptar la invitación de GitHub.
2. Clonar:

```bash
gh repo clone javier-henao/emoscope
cd emoscope
```

O:

```bash
git clone git@github.com:javier-henao/emoscope.git
cd emoscope
```

3. Configurar identidad y entorno:

```bash
git config user.name "Nombre"
git config user.email "correo@ejemplo.com"

uv sync
make dev
make check
```

4. Comprobar que los servicios levantan:

```bash
make stack
```

| Servicio | URL |
|---|---|
| API + UI Jinja | `http://127.0.0.1:8000` |
| Streamlit | `http://127.0.0.1:8501` |
| MLflow | `http://127.0.0.1:5050` |

`make stack` escribe logs en `.run/` y se detiene con `Ctrl+C`.

## 3. Modelo de ramas

`main` es la rama estable y debe tratarse como protegida. Cada cambio sale de
una rama corta.

> **Limitación del plan actual:** GitHub Free no permite branch protection en
> repositorios privados. La regla de PR + 1 aprobación + CI es obligatoria por
> equipo. Si el repositorio pasa a GitHub Pro o se hace público, se activa la
> protección técnica con `Calidad` como check obligatorio.

| Prefijo | Uso |
|---|---|
| `feat/` | Nueva funcionalidad |
| `fix/` | Corrección de bug |
| `docs/` | Documentación |
| `refactor/` | Cambio interno sin alterar comportamiento |
| `test/` | Pruebas |
| `chore/` | Mantenimiento, CI o configuración |

Ejemplos:

```text
feat/streamlit-parity
fix/ui-accessibility-320
feat/nps-survey-validation
perf/radar-aggregation
ci/coverage-gate
chore/docker-smoke
```

La rama se crea desde `main` actualizado:

```bash
git switch main
git pull --prune
git switch -c feat/mi-cambio
```

## 4. Nueva implementación: flujo obligatorio

### Paso 1 — Issue primero

Toda implementación que dure más de una sesión empieza con un issue usando la
plantilla de funcionalidad, bug o spike. Debe incluir:

- problema o necesidad;
- alcance y fuera de alcance;
- criterio de aceptación verificable;
- evidencia esperada;
- labels y milestone.

### Paso 2 — ¿Spec Kit o cambio pequeño?

- **Cambio pequeño** (texto, estilo, bug acotado, una prueba): issue + rama + PR.
- **Feature o cambio arquitectónico**: crear spec/plan/tasks en `specs/`.
  Actualizar `CONSTITUTION.md` si cambia una decisión.

### Paso 3 — Implementar con pruebas

- Código en `src/emoscope/`.
- Pruebas en `tests/`, patrón AAA.
- UI en `templates/` y `static/`.
- Documentación en `docs/`.
- No datos reales, secretos ni pesos en Git.

### Paso 4 — Verificar antes del PR

```bash
make check       # Ruff + formato + ty + pytest
make audit       # estructura + contrato + 200+ pruebas
make commands    # docs/COMANDOS.md sincronizado
make pre-commit  # higiene + Ruff + uv.lock
```

Si cambió un target, script, extra, endpoint o variable de entorno, actualizar
`docs/COMANDOS.md` en el mismo PR.

### Paso 5 — Commit y push

```bash
git add -A
git commit -m "feat: descripción breve en imperativo"
git push -u origin feat/mi-cambio
```

Usar [Conventional Commits](https://www.conventionalcommits.org/):

```text
feat: nueva funcionalidad
fix: corrección de bug
docs: documentación
refactor: refactorización
test: pruebas
chore: mantenimiento
```

### Paso 6 — Pull Request

```bash
gh pr create --base main --fill
```

O abrirlo en GitHub. El PR debe:

- tener un solo propósito;
- enlazar el issue con `Closes #N`;
- completar la plantilla;
- incluir evidencia de pruebas;
- no superar ~400 líneas netas; si es más grande, dividirlo.

### Paso 7 — Revisión

- Otro integrante revisa.
- CI `Calidad` debe estar en verde.
- Se resuelven conversaciones.
- Se corrige en la misma rama con commits pequeños.

### Paso 8 — Squash merge y borrado de rama

```bash
make pr-merge PR=<número>
```

o:

```bash
gh pr merge <número> --squash --delete-branch
```

El repositorio tiene `delete_branch_on_merge=true`: GitHub elimina la rama
automáticamente al hacer squash merge, incluso desde la web.

Después:

```bash
git switch main
git pull --prune
git branch -a
```

## 5. Definition of Done

Un PR no está terminado hasta que:

- [ ] El issue está enlazado con `Closes #N`.
- [ ] `make check` pasa.
- [ ] `make audit` pasa.
- [ ] `make commands` pasa.
- [ ] `make pre-commit` pasa.
- [ ] Las pruebas nuevas cubren el comportamiento.
- [ ] La documentación está actualizada.
- [ ] `CONSTITUTION.md` está actualizado si cambió una decisión.
- [ ] No hay secretos, `.env`, datos reales ni artefactos pesados.
- [ ] CI `Calidad` está en verde.
- [ ] Hay una aprobación.
- [ ] Se hizo squash merge y la rama fue eliminada.

## 6. Primera ola de PRs

Estado al cierre de la primera ola:

| Persona | Rama | Objetivo | Estado |
|---|---|---|---|
| Daniela | `fix/auditoria-accesibilidad` | Auditoría de foco, teclado, contraste y móvil | Fusionado (#21) |
| Daniela | `feat/streamlit-navegacion` | Alinear Streamlit con la navegación del producto | Fusionado (#20) |
| Jorge | `feat/nps-survey-validation` | Implementación de la validación NPS; ola real pendiente | Fusionado (#17) |
| Jorge | `perf/radar-aggregation` | Optimización de Fisher y benchmark del Radar | Fusionado (#18) |
| Javier | `ci/coverage-gate` | Umbral de cobertura y reglas de calidad | Fusionado (#15) |
| Javier | `chore/docker-smoke` | Verificación Docker y smoke test reproducible | Fusionado (#16) |

Cada una debe tener su issue con criterio de aceptación antes de abrir el PR. Daniela
ya aceptó la invitación de GitHub; #20 y #21 están fusionados y el issue #4 quedó
cerrado con 746 pruebas en verde.

Cierre del Módulo 4: #22 integra el extra `frontend` en `make dev`; #23 agrega
`RUNBOOK.md`, `docker-compose.prod.yml` con Caddy, publicación de imagen en GHCR,
deploy por SSH con rollback y el alias `Production` académico documentado en
`MODEL_CARD.md`. El servicio público se verifica en
`https://emoscope.javierhenao.com/health`.

## 7. Seguridad y datos

- `.env` está ignorado; nunca se versiona.
- La API key de Resend vive solo en `.env` local.
- CI usa modo demo y no envía correos reales.
- No subir comentarios reales, cédulas, teléfonos, correos ni direcciones.
- No subir pesos de modelos, `mlruns/`, `data/` ni bases SQLite.
- Si un secreto se filtra: rotarlo, eliminarlo de la historia y avisar al equipo.
- El repositorio es privado; no cambiar la visibilidad sin acuerdo.

## 8. Revisión y merge

- Revisor: cualquier integrante distinto del autor.
- SLA orientativo: 24–48 h.
- Comentarios en el PR, no por mensajes privados, para dejar trazabilidad.
- El autor responde y resuelve; no fuerza push sobre `main`.
- Squash merge únicamente; no merge commits ni rebase merge.
- La rama se borra automáticamente y se verifica con `git fetch --prune`.

## 9. Problemas frecuentes

| Síntoma | Solución |
|---|---|
| 404 al abrir el repo | Aceptar la invitación |
| `Permission denied` al push | Revisar permiso Write y SSH/gh auth |
| `gh pr merge` rechaza | Revisar `gh pr checks <n>` y aprobación |
| Rama no desaparece | Revisar `delete_branch_on_merge`; borrar con `git push origin --delete <rama>` |
| CI falla | Ejecutar `make check` localmente y revisar `gh run view` |
| Branch protection no disponible | GitHub Free no la permite en privado; usar GitHub Pro o aplicar la regla por proceso |
| Docker falla | Probar `docker build` y revisar `.dockerignore` |
| `make stack` no inicia | Revisar puertos y logs en `.run/` |
| Conflicto con `main` | `git fetch origin && git rebase origin/main` |

## 10. Comandos de referencia

```bash
# Sincronizar
git switch main
git pull --prune

# Nueva rama
git switch -c feat/mi-cambio

# Verificación
make check
make audit
make commands
make pre-commit

# Publicar rama
git push -u origin feat/mi-cambio

# PR
gh pr create --base main --fill
gh pr checks <número>
gh pr view <número>

# Merge y borrado de rama
make pr-merge PR=<número>
gh pr merge <número> --squash --delete-branch
```

## 11. Enlaces

- [Constitución](../CONSTITUTION.md)
- [Contribución](../CONTRIBUTING.md)
- [Código de conducta](../CODE_OF_CONDUCT.md)
- [Comandos vivos](COMANDOS.md)
- [Contrato API](CONTRATO_API.md)
- [MLflow](MLFLOW.md)
- [Radar de Relación](../specs/002-radar-relacion/spec.md)
