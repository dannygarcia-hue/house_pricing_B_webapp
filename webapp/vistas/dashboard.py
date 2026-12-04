"""Pestaña «Dashboard»: analítica de los datos con los que se entrenó el modelo.

Estado: esqueleto. Carga los datos, publica las cifras de encabezado y la calidad del
dato. **Los gráficos todavía no están**: el criterio del proyecto es acordar primero
qué pregunta de negocio responde cada uno.
"""

import streamlit as st

from webapp.columnas import IDS_ATIPICOS
from webapp.configuracion import obtener_configuracion
from webapp.datos import (
    DatosNoDisponibles,
    faltantes_reales,
    obtener_entrenamiento,
    resumen,
    sin_atipicos,
)

configuracion = obtener_configuracion()

st.title("Dashboard")
st.caption("Las viviendas con las que se entrenó el modelo de precios.")

try:
    datos = obtener_entrenamiento(configuracion.csv_entrenamiento)
except DatosNoDisponibles as error:
    st.error(str(error))
    st.stop()

excluir = st.sidebar.toggle(
    "Excluir 2 ventas atípicas",
    value=False,
    help=(
        "Las viviendas "
        f"{' y '.join(str(identificador) for identificador in IDS_ATIPICOS)} "
        "son casas grandes vendidas muy por debajo de su tamaño (ventas parciales). "
        "Son reales, así que se muestran por defecto; este interruptor permite ver "
        "cuánto arrastran a los promedios."
    ),
)
if excluir:
    datos = sin_atipicos(datos)

cifras = resumen(datos)

primera, segunda, tercera, cuarta = st.columns(4)
primera.metric("Viviendas", f"{cifras.filas:,}".replace(",", " "))
segunda.metric("Precio mediano", f"$ {cifras.precio_mediano:,.0f}".replace(",", " "))
tercera.metric("Barrios", cifras.barrios)
cuarta.metric("Años de venta", f"{cifras.primer_anio_venta} a {cifras.ultimo_anio_venta}")

st.info(
    "Esqueleto en pie: los datos se cargan y el menú funciona. La analítica del "
    "dashboard es el siguiente paso; está descrita en `CLAUDE.md`, §7.",
    icon=":material/construction:",
)

with st.expander("Muestra de los datos", expanded=False):
    st.caption(
        f"{cifras.filas} filas y {cifras.columnas} columnas. Los nulos que significan "
        "ausencia ya se leen como «No tiene» o 0."
    )
    st.dataframe(datos.head(50), width="stretch", hide_index=True)

with st.expander("Calidad del dato", expanded=False):
    huecos = faltantes_reales(datos)
    if huecos.empty:
        st.success("No queda ningún valor faltante tras interpretar las ausencias.")
    else:
        st.caption(
            f"{cifras.celdas_faltantes} celdas vacías de verdad. «Previsto» marca las "
            "columnas donde el proyecto de modelado ya sabía que faltan datos; un "
            "falso ahí es algo nuevo que hay que revisar."
        )
        st.dataframe(huecos, width="stretch", hide_index=True)
