"""Qué tema tiene puesto quien está mirando la aplicación.

Es el único sitio del proyecto que pregunta por el tema, y existe para que
`webapp.graficos` no tenga que importar Streamlit: las figuras reciben el nombre del
tema como un dato y se pueden construir y comparar en una terminal.

Streamlit expone el tema del navegador en `st.context.theme`, que es un diccionario con
la clave `type`. Vale `None` cuando no hay navegador detrás (las pruebas con `AppTest`,
o una versión del cliente que no lo informe), y en ese caso se devuelve el tema claro:
es el fondo sobre el que arranca la aplicación.
"""

from __future__ import annotations

import streamlit as st

from webapp.graficos import TEMA_CLARO, TEMA_OSCURO


def tema_activo() -> str:
    """Devuelve el tema que el navegador está usando ahora mismo.

    No se envuelve en `try`: `st.context.theme` es un diccionario y `get` no lanza, así
    que basta con tolerar que falte el atributo o que el valor venga vacío.

    Returns:
        `TEMA_OSCURO` si el navegador está en oscuro, `TEMA_CLARO` en cualquier otro
        caso, incluido el de no poder saberlo.
    """
    contexto = getattr(st, "context", None)
    tema = getattr(contexto, "theme", None) if contexto is not None else None
    tipo = tema.get("type") if tema is not None else None
    return TEMA_OSCURO if tipo == "dark" else TEMA_CLARO
