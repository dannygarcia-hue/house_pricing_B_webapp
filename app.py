"""Punto de entrada de la webapp de analítica de house_pricing.

Declara las pestañas con `st.navigation` y `st.Page`, que es la forma nativa de
Streamlit de poner un menú en la barra lateral. Se eligió sobre la carpeta `pages/`
porque el orden, los títulos y los iconos quedan explícitos en este archivo en vez de
depender de prefijos numéricos en los nombres de archivo.

Se ejecuta con `streamlit run app.py`, o con `make servir`.
"""

import streamlit as st

from webapp.configuracion import obtener_configuracion

configuracion = obtener_configuracion()

st.set_page_config(
    page_title=configuracion.titulo,
    page_icon=":material/home_work:",
    layout="wide",
    initial_sidebar_state="expanded",
)

#: Las tres pestañas del menú lateral. Solo «Dashboard» tiene contenido; las otras dos
#: son marcadores explícitos, que es mejor que ocultarlas: así el equipo de negocio ve
#: a dónde va la aplicación.
PAGINAS = [
    st.Page(
        "webapp/vistas/dashboard.py",
        title="Dashboard",
        icon=":material/analytics:",
        default=True,
    ),
    st.Page("webapp/vistas/prediccion.py", title="Predicción", icon=":material/calculate:"),
    st.Page("webapp/vistas/usuario.py", title="Usuario", icon=":material/person:"),
]

navegacion = st.navigation(PAGINAS)

with st.sidebar:
    st.caption(f"{configuracion.titulo} · v{configuracion.version}")

navegacion.run()
