# Frontend Streamlit

Cliente HTTP del contrato FastAPI. No importa `emoscope`, no carga modelos y no
preprocesa texto: solo consume `/api/v1/*`. La barra lateral enlaza a la UI Jinja
servida por la misma API (Inicio, Analizar, Historial, Experimentos y Modelo) y a
la UI de MLflow.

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
| `EMOSCOPE_API_URL` | `http://127.0.0.1:8000` | URL de la API y de la UI Jinja. |
| `MLFLOW_TRACKING_URI` | `http://127.0.0.1:5050` | URL http(s) de la UI de MLflow. |

`make stack` pasa ambas variables a Streamlit, de modo que los puertos
personalizados (`EMOSCOPE_API_PORT`, `EMOSCOPE_MLFLOW_PORT`) también se reflejan
en los enlaces.

Si la API está caída o no responde a tiempo, la página muestra un aviso en
español con la URL afectada y el comando `make run`; no deja un traceback ni una
pantalla en blanco. Los estados sin análisis y sin experimentos tienen mensajes
explícitos. La prueba `tests/test_frontend.py` usa `streamlit.testing.v1.AppTest`
y un cliente HTTP simulado para verificar navegación, errores, estados vacíos y
que el frontend no importa el modelo.
