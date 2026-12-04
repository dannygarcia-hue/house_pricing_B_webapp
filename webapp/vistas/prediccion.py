"""Pestaña «Predicción»: estimar el precio de una vivienda contra el API.

Estado: marcador. No hay nada implementado todavía, a propósito: el alcance acordado
para esta fase es solo el dashboard.
"""

import streamlit as st

from webapp.configuracion import obtener_configuracion

configuracion = obtener_configuracion()

st.title("Predicción")
st.caption("Estimar el precio de una vivienda con el modelo en producción.")

st.info(
    "Pestaña pendiente. Consumirá `POST /api/v1/predict_one_row` y "
    "`POST /api/v1/predict_multiple_rows` del servicio `house_pricing_api`, que ya "
    "están hechos. El contrato son las 79 columnas crudas por vivienda, con un máximo "
    "de 500 filas por petición.",
    icon=":material/hourglass_empty:",
)

st.markdown(
    f"""
**Lo que falta decidir antes de construirla:**

- Si el formulario pide las 79 columnas o solo las 30 que el modelo usa, rellenando el
  resto con valores típicos (y si eso es honesto frente al negocio).
- Si se permite subir un CSV para predecir en lote, y con qué cota de tamaño.
- Qué se muestra cuando el API responde 503 porque el modelo no está disponible.

**API configurado:** `{configuracion.url_api}` — se cambia con `URL_API` en `.env`.
"""
)
