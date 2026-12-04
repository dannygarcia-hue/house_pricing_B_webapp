"""Punto de entrada de la webapp de analítica de house_pricing.

Declara las pestañas con `st.navigation` y `st.Page`, que es la forma nativa de
Streamlit de enrutar páginas. Se eligió sobre la carpeta `pages/` porque el orden, los
títulos y los iconos quedan explícitos en este archivo en vez de depender de prefijos
numéricos en los nombres de archivo.

El menú **se dibuja en `webapp/menu.py`**, no aquí y no por Streamlit: a `st.navigation`
se le pide `position="hidden"` para que no ponga su propia lista de enlaces. Sigue
siendo él quien decide qué página se ejecuta y quien mantiene la URL; lo único que
cambia es cómo se presentan las opciones. El motivo está en la cabecera de `menu.py`.

Se ejecuta con `streamlit run app.py`, o con `make servir`.
"""

import streamlit as st

from webapp.configuracion import obtener_configuracion
from webapp.menu import Opcion, dibujar

configuracion = obtener_configuracion()

st.set_page_config(
    page_title=configuracion.titulo,
    page_icon=":material/home_work:",
    layout="wide",
    initial_sidebar_state="expanded",
)

#: Las tres pestañas, con la línea que el menú muestra bajo cada nombre. Solo
#: «Dashboard» tiene contenido; las otras dos son marcadores explícitos, que es mejor
#: que ocultarlas: así el equipo de negocio ve a dónde va la aplicación.
OPCIONES = [
    Opcion(
        pagina=st.Page(
            "webapp/vistas/dashboard.py",
            title="Dashboard",
            icon=":material/analytics:",
            url_path="dashboard",
            default=True,
        ),
        descripcion="Analiza precios y ventas",
    ),
    Opcion(
        pagina=st.Page(
            "webapp/vistas/prediccion.py",
            title="Predicción",
            icon=":material/calculate:",
            url_path="prediccion",
        ),
        descripcion="Estima el precio de una casa",
    ),
    Opcion(
        pagina=st.Page(
            "webapp/vistas/usuario.py",
            title="Usuario",
            icon=":material/person:",
            url_path="usuario",
        ),
        descripcion="Tu información general",
    ),
]

navegacion = st.navigation([opcion.pagina for opcion in OPCIONES], position="hidden")

dibujar(OPCIONES, navegacion)

with st.sidebar:
    st.caption(f"v{configuracion.version}")

navegacion.run()
