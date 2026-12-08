# Frontend Streamlit

Cliente HTTP del contrato FastAPI. No importa `emoscope`, no carga modelos y no
preprocesa texto: solo consume `/api/v1/*`.

```bash
# Terminal 1: API
make run

# Terminal 2: UI
make frontend
# http://127.0.0.1:8501
```

Variables:

| Variable | Default | Uso |
|---|---|---|
| `EMOSCOPE_API_URL` | `http://127.0.0.1:8000` | URL del backend |

La interfaz muestra un error legible si la API está caída; no deja una pantalla
en blanco.
