"""Pestaña «Predicción»: estima el precio de una vivienda pidiéndoselo al API.

Esta vista **compone y no calcula**. Las 30 preguntas y sus leyendas están en
`webapp.formulario`, y hablar con el API es trabajo de `webapp.api`; aquí solo se
dibujan los controles, se recogen las respuestas y se presenta el resultado.

Por qué se piden 30 y no 79
---------------------------

El contrato del API exige las 79 columnas crudas de Ames, pero el modelo usa 30: el
pipeline descarta el resto antes de predecir. Pedir las 79 sería pedir 49 datos que no
cambian el resultado. `formulario.construir_fila` completa esas 49 con el valor típico
del entrenamiento. El detalle, y por qué eso no sesga la estimación, está en la
cabecera de `webapp/formulario.py`.

El formulario es un `st.form`, así que mover un deslizador no vuelve a ejecutar el
script: con treinta controles, hacerlo en cada cambio haría la página inusable.

Cada sección va en un `st.expander`, que trae su propia flecha para plegarla. Arrancan
todas abiertas a propósito: el formulario se ve entero desde el principio, y plegar es
una decisión de quien lo llena y no una sorpresa que le esconda campos cuya existencia
no sospecha.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from webapp import api, formulario
from webapp.configuracion import obtener_configuracion
from webapp.graficos import paleta
from webapp.tema import tema_activo

#: El verde del botón de predecir. No es un color de la Universidad Galileo: el usuario
#: pidió el botón verde, y verde es además la convención para la acción principal de un
#: formulario. Este tono concreto se eligió midiendo: da 5.08:1 con el texto blanco
#: encima (el mínimo para texto es 4.5:1) y 3.72:1 contra el fondo oscuro, así que el
#: botón se lee en los dos temas. Un verde más vivo fallaría el contraste del texto.
VERDE = "#1a7f37"


@st.cache_data(ttl=15, show_spinner=False)
def _api_responde(url: str) -> bool:
    """Pregunta al API si está vivo, sin repetir la consulta en cada recarga.

    Se memoriza 15 segundos porque esto bloquea el dibujado de la página: sin caché,
    cada interacción pagaría la espera, y con el API caído serían tres segundos en
    blanco cada vez.

    Args:
        url: Raíz del API.

    Returns:
        `True` si contesta su prueba de vida.
    """
    return api.esta_disponible(url)


@st.dialog("Precio estimado", icon=":material/payments:")
def _resultado(prediccion: api.Prediccion, desfase: int | None) -> None:
    """Muestra el resultado de la predicción en una ventana modal.

    Args:
        prediccion: Lo que devolvió el API.
        desfase: El desfase horario del navegador, o `None` si no se sabe.
    """
    fecha, zona = api.momento_legible(prediccion.momento, desfase)
    precio = f"$ {prediccion.precio:,.2f}".replace(",", " ")

    st.markdown(f"## {precio}")
    st.caption("Estimación del modelo para la vivienda descrita en el formulario.")
    st.divider()
    st.markdown(
        f"**Fecha y hora** &nbsp; {fecha}  \n<small>{zona}</small>", unsafe_allow_html=True
    )
    st.markdown(f"**Identificador de la predicción**  \n`{prediccion.uuid}`")
    st.caption(
        "Ese identificador es con el que el API registra esta predicción en su log: "
        "sirve para encontrarla después si alguien audita el resultado."
    )


def _control(campo: formulario.Campo, contenedor: Any) -> Any:
    """Dibuja el control que corresponde a un campo y devuelve lo que el usuario eligió.

    Args:
        campo: La variable a preguntar.
        contenedor: La columna donde va el control.

    Returns:
        El valor elegido, ya en el tipo que espera el contrato del API.
    """
    if campo.es_continua:
        return contenedor.slider(
            campo.etiqueta,
            min_value=campo.minimo,
            max_value=campo.maximo,
            value=campo.por_defecto,
            step=campo.paso,
            help=campo.ayuda or None,
            format=f"%d {campo.sufijo}".strip(),
            key=f"pred_{campo.nombre}",
        )

    leyendas = dict(campo.opciones)
    valores = [valor for valor, _ in campo.opciones]
    return contenedor.selectbox(
        campo.etiqueta,
        options=valores,
        index=valores.index(campo.por_defecto),
        format_func=lambda valor: leyendas[valor],
        help=campo.ayuda or None,
        key=f"pred_{campo.nombre}",
    )


configuracion = obtener_configuracion()
tonos = paleta(tema_activo())

st.title("Predicción")
st.caption("Estima el precio de una vivienda con el modelo entrenado.")

if not _api_responde(configuracion.url_api):
    st.error(
        f"**El servicio de predicciones no responde en {configuracion.url_api}.**\n\n"
        "Hay que levantarlo antes de poder estimar un precio. Desde el repositorio "
        "`house_pricing_api`:\n\n"
        "```bash\n"
        "conda activate env_house_pricing\n"
        "make servir\n"
        "```\n\n"
        "Si corre en otra dirección, ajusta `URL_API` en el archivo `.env` de esta "
        "webapp.",
        icon=":material/cloud_off:",
    )
    st.stop()

st.html(f"""
<style>
  /* Controles compactos. Todo va dentro de `.st-key-formulario_compacto`, la clase que
     Streamlit pone en el contenedor del elemento que lleva `key`: así el resto de la
     aplicación conserva su tamaño normal y nada de esto se escapa al dashboard. */
  .st-key-formulario_compacto label p {{
      font-size: 0.8rem;
      margin-bottom: 0.1rem;
  }}
  /* La caja de un desplegable. */
  .st-key-formulario_compacto [data-baseweb="select"] > div {{
      min-height: 2.1rem;
      font-size: 0.82rem;
  }}
  .st-key-formulario_compacto [data-testid="stSelectbox"],
  .st-key-formulario_compacto [data-testid="stSlider"] {{
      margin-bottom: 0.1rem;
  }}
  /* El deslizador: barra más fina y cifras más pequeñas. */
  .st-key-formulario_compacto [data-testid="stSlider"] [data-testid="stThumbValue"] {{
      font-size: 0.72rem;
  }}
  .st-key-formulario_compacto [data-testid="stSliderTickBarMin"],
  .st-key-formulario_compacto [data-testid="stSliderTickBarMax"] {{
      font-size: 0.7rem;
  }}
  /* El título de cada sección plegable. */
  .st-key-formulario_compacto [data-testid="stExpander"] summary p {{
      font-size: 0.95rem;
      font-weight: 600;
  }}

  /* El botón principal, en verde y del tamaño de su contenido. Se apunta a la clase
     que Streamlit pone en el contenedor del elemento con `key`, no a sus nombres
     internos. */
  .st-key-boton_predecir button {{
      background: {VERDE};
      border: 1px solid {VERDE};
      color: #ffffff;
      font-weight: 600;
      font-size: 0.85rem;
      padding: 0.3rem 1.1rem;
      min-height: 2.1rem;
  }}
  .st-key-boton_predecir button:hover {{
      background: #15803d;
      border-color: #15803d;
      color: #ffffff;
  }}
  .st-key-boton_predecir button p {{ color: #ffffff; font-size: 0.85rem; }}
</style>
""")

st.caption(
    "Se preguntan las 30 variables que el modelo usa. Las otras 49 que exige el "
    "contrato del API se completan con el valor típico del entrenamiento: el pipeline "
    "las descarta antes de predecir, así que no mueven el resultado."
)

respuestas: dict[str, Any] = {}

with st.container(key="formulario_compacto"), st.form("formulario_prediccion", border=False):
    for seccion, campos in formulario.SECCIONES.items():
        # Cada sección se pliega. Arrancan todas abiertas: el formulario se ve entero
        # desde el principio y plegar es una decisión de quien lo llena, no una
        # sorpresa que le esconda campos que no sabe que existen.
        with st.expander(seccion, expanded=True):
            columnas = st.columns(2)
            for indice, campo in enumerate(campos):
                respuestas[campo.nombre] = _control(campo, columnas[indice % 2])

    with st.container(key="boton_predecir"):
        enviado = st.form_submit_button(
            "Predecir",
            type="primary",
            icon=":material/calculate:",
        )

st.caption(
    "Lo que no existe no tiene medidas: si eliges «No tiene garaje», su año, acabado, "
    "capacidad y área se mandan vacíos aunque los controles muestren otra cosa. Lo "
    "mismo con la chimenea, el revestimiento y el sótano."
)

if enviado:
    fila = formulario.construir_fila(respuestas)
    try:
        with st.spinner("Consultando al modelo..."):
            prediccion = api.predecir_una(fila, configuracion.url_api)
    except api.ApiNoDisponible as error:
        st.error(
            f"**El servicio de predicciones dejó de responder.** {error}\n\n"
            "Comprueba que `house_pricing_api` siga levantado y vuelve a intentarlo.",
            icon=":material/cloud_off:",
        )
    except api.FilaRechazada as error:
        st.warning(
            f"**El servicio rechazó los datos de esta vivienda.** {error}",
            icon=":material/rule:",
        )
    except api.ApiFallo as error:
        st.error(
            f"**El servicio falló al calcular la estimación.** {error}\n\n"
            "No es algo que se arregle desde aquí: hay que mirar el log del API.",
            icon=":material/error:",
        )
    else:
        st.session_state["ultima_prediccion"] = prediccion
        _resultado(prediccion, st.context.timezone_offset)

ultima = st.session_state.get("ultima_prediccion")
if ultima is not None:
    fecha, zona = api.momento_legible(ultima.momento, st.context.timezone_offset)
    st.divider()
    st.caption("Última estimación de esta sesión, por si se cerró la ventana:")
    izquierda, derecha = st.columns([1, 2])
    izquierda.metric("Precio estimado", f"$ {ultima.precio:,.0f}".replace(",", " "))
    derecha.markdown(
        f"**Fecha y hora** &nbsp; {fecha} ({zona})  \n**Identificador** &nbsp; `{ultima.uuid}`"
    )
