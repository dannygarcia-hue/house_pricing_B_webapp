"""El menú lateral: una tarjeta por pestaña, con icono, nombre y descripción.

Sustituye al menú que `st.navigation` dibuja por su cuenta, que es una lista de
enlaces con el nombre a secas. El público de esta aplicación es el equipo de negocio,
no quien la desarrolla: una línea que diga «Predicción» no explica qué va a pasar si se
pulsa, y una que diga «Estima el precio de una casa» sí.

Cómo encaja con `st.navigation`
-------------------------------

`app.py` sigue declarando las páginas con `st.Page` y sigue siendo `st.navigation` quien
decide cuál se ejecuta y mantiene la URL: lo único que cambia es que se le pide
`position="hidden"` para que no dibuje su propia lista, y este módulo dibuja la suya.
No se cambió el enrutado, solo su presentación.

Por qué con CSS
---------------

Streamlit no trae un botón con dos líneas de texto y estado activo. La alternativa era
una dependencia de terceros (`streamlit-option-menu`), que el proyecto ya había
descartado una vez. El CSS va dirigido a `.st-key-<clave>`, la clase que Streamlit
pone en el contenedor de cada elemento que lleva `key`, que es más estable que apuntar
a sus nombres internos.

**Si el CSS no llegara a aplicarse**, las tarjetas se degradan a botones normales con
el mismo texto y la activa sigue resaltada, porque además se marca con
`type="primary"`. Se pierde la forma, no la función ni la información.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import streamlit as st

from webapp.graficos import DORADO, paleta
from webapp.tema import tema_activo

if TYPE_CHECKING:  # pragma: no cover
    from streamlit.navigation.page import StreamlitPage

#: Título y bajada que encabezan el menú.
TITULO = "House Pricing"
INSTITUCION = "UNIVERSIDAD GALILEO"


@dataclass(frozen=True)
class Opcion:
    """Una pestaña tal como la presenta el menú."""

    #: La página que `st.navigation` ejecutará al elegirla.
    pagina: StreamlitPage
    #: Una línea que explique qué hace la pestaña, en lenguaje de negocio.
    descripcion: str

    @property
    def clave(self) -> str:
        """Clave del botón, y por tanto la clase CSS que lo identifica.

        Streamlit deja la ruta de la página por defecto en blanco, para que viva en la
        raíz del sitio: de ahí el `inicio` de reserva. No es un caso raro, es el de la
        pestaña que se abre primero.

        Returns:
            Una clave estable y única derivada de la ruta de la página.
        """
        return f"menu_{self.pagina.url_path or 'inicio'}"


def _estilos(activa: str) -> str:
    """Genera el CSS del menú para el tema activo, resaltando una opción.

    El CSS se genera en vez de estar escrito como una constante porque los colores
    salen de la paleta del tema: el mismo menú tiene que leerse sobre fondo blanco y
    sobre fondo oscuro, y el borde de una tarjeta inactiva no puede ser el mismo gris
    en los dos casos.

    Args:
        activa: Clave de la opción que está seleccionada.

    Returns:
        Un bloque `<style>` listo para `st.html`.
    """
    tonos = paleta(tema_activo())
    return f"""
<style>
  /* Las tres tarjetas del menú. */
  [data-testid="stSidebar"] .stButton > button {{
      width: 100%;
      min-height: 4.4rem;
      padding: 0.7rem 0.9rem;
      text-align: left;
      justify-content: flex-start;
      align-items: center;
      gap: 0.7rem;
      line-height: 1.3;
      border: 1px solid {tonos.linea_base};
      border-left: 3px solid transparent;
      border-radius: 10px;
      background: transparent;
      color: {tonos.tinta};
      font-weight: 400;
      transition: border-color 120ms ease, background 120ms ease;
  }}
  [data-testid="stSidebar"] .stButton > button:hover {{
      border-color: {DORADO};
      background: rgba(167, 141, 87, 0.08);
      color: {tonos.tinta};
  }}
  /* El icono, algo mayor que el texto para que la tarjeta se lea de un vistazo. */
  [data-testid="stSidebar"] .stButton > button span[data-testid="stIconMaterial"] {{
      font-size: 1.5rem;
      color: {DORADO};
  }}
  /* La segunda línea de la etiqueta es la descripción: más pequeña y recesiva. */
  [data-testid="stSidebar"] .stButton > button p {{
      margin: 0;
      font-size: 0.78rem;
      color: {tonos.tinta_secundaria};
  }}
  [data-testid="stSidebar"] .stButton > button p strong {{
      display: block;
      font-size: 0.98rem;
      font-weight: 600;
      color: {tonos.tinta};
      margin-bottom: 0.1rem;
  }}

  /* La opción activa: relleno dorado tenue y filo dorado a la izquierda.
     NO es un relleno dorado sólido con texto blanco encima: el dorado da 3.19:1
     sobre blanco y un texto necesita 4.5:1, así que el texto se quedaría por debajo
     del mínimo legible justo en el elemento que dice dónde estás. */
  .st-key-{activa} .stButton > button,
  .st-key-{activa} .stButton > button:hover {{
      background: rgba(167, 141, 87, 0.16);
      border-color: {DORADO};
      border-left: 3px solid {DORADO};
      color: {tonos.tinta};
      cursor: default;
  }}

  /* Encabezado del menú. */
  .menu-titulo {{
      font-size: 1.35rem;
      font-weight: 700;
      color: {tonos.tinta};
      line-height: 1.2;
  }}
  .menu-institucion {{
      font-size: 0.72rem;
      font-weight: 600;
      letter-spacing: 0.14em;
      color: {DORADO};
      margin-top: 0.15rem;
  }}
  .menu-regla {{
      height: 2px;
      background: {DORADO};
      border: 0;
      margin: 0.8rem 0 1rem 0;
      opacity: 0.85;
  }}
</style>
"""


def dibujar(opciones: list[Opcion], activa: StreamlitPage) -> None:
    """Dibuja el menú en la barra lateral y navega si se pulsa otra pestaña.

    Args:
        opciones: Las pestañas, en el orden en que deben aparecer.
        activa: La página que `st.navigation` resolvió como actual.

    Returns:
        Nada. Si el usuario pulsa una pestaña distinta a la activa, la función no
        retorna: `st.switch_page` interrumpe la ejecución del script.
    """
    with st.sidebar:
        clave_activa = next(
            (opcion.clave for opcion in opciones if opcion.pagina.title == activa.title),
            "",
        )
        st.html(_estilos(clave_activa))
        st.html(
            f'<div class="menu-titulo">{TITULO}</div>'
            f'<div class="menu-institucion">{INSTITUCION}</div>'
            f'<hr class="menu-regla" />'
        )

        for opcion in opciones:
            es_activa = opcion.clave == clave_activa
            pulsada = st.button(
                f"**{opcion.pagina.title}**  \n{opcion.descripcion}",
                key=opcion.clave,
                icon=opcion.pagina.icon,
                type="primary" if es_activa else "secondary",
                width="stretch",
            )
            if pulsada and not es_activa:
                st.switch_page(opcion.pagina)
