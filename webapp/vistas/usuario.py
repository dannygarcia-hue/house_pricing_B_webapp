"""Pestaña «Usuario»: información general de quien usa la aplicación.

Estado: marcador. No hay autenticación en ninguna pieza del proyecto todavía, así que
aquí no hay un usuario real del que informar.
"""

import streamlit as st

from webapp.configuracion import obtener_configuracion

configuracion = obtener_configuracion()

st.title("Usuario")
st.caption("Información general del usuario de la aplicación.")

st.info(
    "Pestaña pendiente. Hoy no hay usuario que mostrar: ni esta webapp ni el API "
    "tienen autenticación —es el punto 3 de los pendientes del API—, así que cualquier "
    "dato de usuario aquí sería inventado.",
    icon=":material/hourglass_empty:",
)

st.markdown(
    """
**Lo que falta decidir antes de construirla:**

- De dónde viene la identidad: `st.user` con el OIDC nativo de Streamlit, el mismo
  proveedor que use el API, o nada hasta que el API tenga autenticación.
- Qué se muestra: perfil, rol y permisos, o también actividad (predicciones hechas),
  lo que exigiría registrarla en algún sitio.
"""
)

with st.expander("Configuración efectiva", expanded=True):
    st.caption("Útil mientras no haya usuario: qué está leyendo esta instancia.")
    st.markdown(
        f"""
| Parámetro | Valor |
|---|---|
| Versión | `{configuracion.version}` |
| CSV de entrenamiento | `{configuracion.csv_entrenamiento}` |
| API de predicciones | `{configuracion.url_api}` |
"""
    )
