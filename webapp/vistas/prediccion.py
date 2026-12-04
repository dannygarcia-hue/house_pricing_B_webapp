"""Pestaña «Predicción»: estima el precio de una o de varias viviendas.

Esta vista **compone y no calcula**. Las 30 preguntas y sus leyendas están en
`webapp.formulario`, y hablar con el API es trabajo de `webapp.api`; aquí solo se
dibujan los controles, se recogen las respuestas y se presenta el resultado.

Los dos modos
-------------

- **Una casa** pregunta las 30 variables con el control más cómodo para cada una:
  listas desplegables y deslizadores, en dos columnas.
- **Varias casas** las pregunta en forma de matriz: una columna por vivienda y una fila
  por variable, tal como se comparan las casas entre sí. Ahí los deslizadores no caben
  en una columna estrecha, así que lo continuo se pide con casillas numéricas. Es el
  mismo dato y el mismo rango, en el control que cabe.

Por qué se piden 30 y no 79
---------------------------

El contrato del API exige las 79 columnas crudas de Ames, pero el modelo usa 30: el
pipeline descarta el resto antes de predecir. `formulario.construir_fila` completa esas
49 con el valor típico del entrenamiento, igual en los dos modos. El detalle, y por qué
eso no sesga la estimación, está en la cabecera de `webapp/formulario.py`.

Los formularios son `st.form`, así que mover un control no vuelve a ejecutar el script:
con treinta controles por vivienda, hacerlo en cada cambio haría la página inusable.
Los botones de añadir y quitar casas van **fuera** del formulario, porque tienen que
actuar en el momento.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from webapp import api, formulario
from webapp.configuracion import obtener_configuracion

#: El verde del botón de predecir. No es un color de la Universidad Galileo: el usuario
#: pidió el botón verde, y verde es además la convención para la acción principal de un
#: formulario. Este tono concreto se eligió midiendo: da 5.08:1 con el texto blanco
#: encima (el mínimo para texto es 4.5:1) y 3.72:1 contra el fondo oscuro, así que el
#: botón se lee en los dos temas. Un verde más vivo fallaría el contraste del texto.
VERDE = "#1a7f37"

#: Clave en la que se guarda cuántas viviendas tiene la matriz ahora mismo.
CLAVE_CASAS = "prediccion_numero_de_casas"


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


@st.cache_data(ttl=60, show_spinner=False)
def _error_tipico(url: str) -> int | None:
    """El error típico del modelo, si corresponde al que el API está sirviendo.

    Args:
        url: Raíz del API.

    Returns:
        El error en dólares, o `None` si el modelo servido es otra versión.
    """
    return api.error_tipico_vigente(url)


def _precio(valor: float, decimales: int = 2) -> str:
    """Formatea un precio en dólares con separador de miles legible.

    Args:
        valor: El precio.
        decimales: Cuántos decimales mostrar.

    Returns:
        El precio como texto.
    """
    return f"$ {valor:,.{decimales}f}".replace(",", " ")


def _control(campo: formulario.Campo, contenedor: Any) -> Any:
    """Dibuja el control del modo de una casa y devuelve lo que el usuario eligió.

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


def _control_en_matriz(campo: formulario.Campo, contenedor: Any, casa: int) -> Any:
    """Dibuja una celda de la matriz: el control de una variable para una vivienda.

    Lo continuo se pide con una casilla numérica y no con un deslizador: en una columna
    de una matriz de hasta diez viviendas, un deslizador es imposible de ajustar. Los
    límites y el paso son los mismos, así que no se pierde ninguna validación.

    La etiqueta va oculta porque la lleva la primera columna de la fila; repetirla en
    cada celda llenaría la pantalla de texto redundante.

    Args:
        campo: La variable a preguntar.
        contenedor: La columna de esta vivienda.
        casa: El índice de la vivienda, empezando en 0.

    Returns:
        El valor elegido.
    """
    clave = f"lote_{campo.nombre}_{casa}"
    if campo.es_continua:
        return contenedor.number_input(
            campo.etiqueta,
            min_value=campo.minimo,
            max_value=campo.maximo,
            value=campo.por_defecto,
            step=campo.paso,
            key=clave,
            label_visibility="collapsed",
        )

    leyendas = dict(campo.opciones)
    valores = [valor for valor, _ in campo.opciones]
    return contenedor.selectbox(
        campo.etiqueta,
        options=valores,
        index=valores.index(campo.por_defecto),
        format_func=lambda valor: leyendas[valor],
        key=clave,
        label_visibility="collapsed",
    )


@st.dialog("Precio estimado", icon=":material/payments:")
def _resultado_una(prediccion: api.Prediccion, desfase: int | None) -> None:
    """Muestra el resultado de una sola vivienda en una ventana modal.

    Args:
        prediccion: Lo que devolvió el API.
        desfase: El desfase horario del navegador, o `None` si no se sabe.
    """
    fecha, zona = api.momento_legible(prediccion.momento, desfase)

    st.markdown(f"## {_precio(prediccion.precio)}")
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


@st.dialog("Precios estimados", icon=":material/payments:", width="large")
def _resultado_lote(lote: api.PrediccionLote, desfase: int | None, error: int | None) -> None:
    """Muestra el resultado de un lote en una tabla dentro de una ventana modal.

    Args:
        lote: Lo que devolvió el API.
        desfase: El desfase horario del navegador, o `None` si no se sabe.
        error: El error típico del modelo, o `None` si no corresponde a esta versión.
    """
    fecha, zona = api.momento_legible(lote.momento, desfase)

    st.markdown(f"### {lote.coherentes} de {lote.recibidas} casas predichas")
    if error is not None:
        st.caption(
            f"Error típico del modelo: **± {_precio(error, 0)}** (RMSE medido sobre "
            "292 casas reservadas). Cada precio de la tabla es una estimación, no una "
            "tasación."
        )
    else:
        st.caption(
            "El API está sirviendo una versión del modelo distinta de la que se midió, "
            "así que no se muestra el error típico: sería una cifra de otra cosa."
        )

    if lote.incoherentes:
        st.warning(
            f"{lote.incoherentes} de las {lote.recibidas} no obtuvo un precio "
            "utilizable. La columna «Motivo» dice por qué. El API devuelve el precio "
            "vacío a propósito, para que nadie pueda sumar un cero por accidente.",
            icon=":material/warning:",
        )

    st.dataframe(
        pd.DataFrame(
            {
                "Casa": [f"Casa {fila.indice + 1}" for fila in lote.resultados],
                "Precio estimado": [
                    _precio(fila.precio) if fila.tiene_precio else "Sin precio"
                    for fila in lote.resultados
                ],
                "Motivo": [fila.motivo_legible for fila in lote.resultados],
                "Fecha y hora": [fecha] * len(lote.resultados),
                "UUID": [lote.uuid] * len(lote.resultados),
            }
        ),
        width="stretch",
        hide_index=True,
    )
    st.caption(
        f"La hora está en {zona}. El identificador es **uno por lote**, no uno por "
        "vivienda: en el log del API señala esta llamada completa."
    )


def _avisar_del_fallo(error: Exception, lote: bool) -> None:
    """Traduce un fallo del API al mensaje que corresponde.

    Args:
        error: La excepción que lanzó `webapp.api`.
        lote: Si venía de una predicción de varias viviendas.
    """
    if isinstance(error, api.ApiNoDisponible):
        st.error(
            f"**El servicio de predicciones dejó de responder.** {error}\n\n"
            "Comprueba que `house_pricing_api` siga levantado y vuelve a intentarlo.",
            icon=":material/cloud_off:",
        )
        return

    if isinstance(error, api.FilaRechazada):
        rechazo = api.interpretar_rechazo(str(error))
        if rechazo.casa is not None and rechazo.columna is not None:
            etiquetas = {campo.nombre: campo.etiqueta for campo in formulario.CAMPOS}
            nombre = etiquetas.get(rechazo.columna, rechazo.columna)
            st.warning(
                f"**El servicio rechazó el envío por la casa {rechazo.casa}, "
                f"en «{nombre}».** {rechazo.problema}\n\n"
                + (
                    "La validación del API es todo o nada: por esa sola casa no se "
                    "predijo ninguna."
                    if lote
                    else ""
                ),
                icon=":material/rule:",
            )
        else:
            st.warning(f"**El servicio rechazó los datos.** {error}", icon=":material/rule:")
        return

    st.error(
        f"**El servicio falló al calcular la estimación.** {error}\n\n"
        "No es algo que se arregle desde aquí: hay que mirar el log del API.",
        icon=":material/error:",
    )


# --- La página ----------------------------------------------------------------------

configuracion = obtener_configuracion()

st.title("Predicción")
st.caption("Estima el precio de una vivienda, o de varias a la vez, con el modelo entrenado.")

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
  .st-key-formulario_compacto [data-baseweb="select"] > div {{
      min-height: 2.1rem;
      font-size: 0.82rem;
  }}
  .st-key-formulario_compacto [data-testid="stSelectbox"],
  .st-key-formulario_compacto [data-testid="stSlider"],
  .st-key-formulario_compacto [data-testid="stNumberInput"] {{
      margin-bottom: 0.1rem;
  }}
  .st-key-formulario_compacto [data-testid="stNumberInput"] input {{
      font-size: 0.82rem;
      padding: 0.3rem 0.4rem;
  }}
  .st-key-formulario_compacto [data-testid="stSlider"] [data-testid="stThumbValue"] {{
      font-size: 0.72rem;
  }}
  .st-key-formulario_compacto [data-testid="stSliderTickBarMin"],
  .st-key-formulario_compacto [data-testid="stSliderTickBarMax"] {{
      font-size: 0.7rem;
  }}
  .st-key-formulario_compacto [data-testid="stExpander"] summary p {{
      font-size: 0.95rem;
      font-weight: 600;
  }}
  /* La columna de nombres de variable de la matriz. */
  .matriz-variable {{
      font-size: 0.8rem;
      line-height: 2.2rem;
  }}
  .matriz-casa {{
      font-size: 0.82rem;
      font-weight: 600;
      text-align: center;
  }}

  /* El botón principal, en verde y del tamaño de su contenido. */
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

modo = st.segmented_control(
    "Qué quieres estimar",
    options=["Una casa", "Varias casas"],
    default="Una casa",
    key="prediccion_modo",
    label_visibility="collapsed",
)

st.caption(
    "Se preguntan las 30 variables que el modelo usa. Las otras 49 que exige el "
    "contrato del API se completan con el valor típico del entrenamiento: el pipeline "
    "las descarta antes de predecir, así que no mueven el resultado."
)

desfase = st.context.timezone_offset

if modo == "Varias casas":
    # --- Varias casas: una columna por vivienda, una fila por variable --------------
    if CLAVE_CASAS not in st.session_state:
        st.session_state[CLAVE_CASAS] = formulario.CASAS_INICIALES
    casas = st.session_state[CLAVE_CASAS]

    # Los botones van fuera del formulario: dentro, Streamlit solo admite el de envío,
    # y añadir una casa tiene que surtir efecto en el momento y no al predecir.
    quitar, anadir, hueco = st.columns([1, 1, 10])
    if quitar.button(
        "",
        icon=":material/remove:",
        help="Quitar la última casa",
        disabled=casas <= 1,
        key="quitar_casa",
    ):
        st.session_state[CLAVE_CASAS] = casas - 1
        st.rerun()
    if anadir.button(
        "",
        icon=":material/add:",
        help=f"Añadir una casa (máximo {formulario.MAXIMO_DE_CASAS})",
        disabled=casas >= formulario.MAXIMO_DE_CASAS,
        key="anadir_casa",
    ):
        st.session_state[CLAVE_CASAS] = casas + 1
        st.rerun()
    hueco.caption(
        f"{casas} de un máximo de {formulario.MAXIMO_DE_CASAS} casas. El tope es de pantalla, no "
        "del servicio: el API admite 500 por petición."
    )

    anchos = [2.2] + [1.6] * casas
    respuestas_lote: list[dict[str, Any]] = [{} for _ in range(casas)]

    with st.container(key="formulario_compacto"), st.form("formulario_lote", border=False):
        for seccion, campos in formulario.SECCIONES.items():
            with st.expander(seccion, expanded=True):
                # El encabezado se repite en cada sección: sin él, al desplazarse se
                # pierde de vista a qué casa corresponde cada columna.
                cabecera = st.columns(anchos)
                for indice in range(casas):
                    cabecera[indice + 1].html(f'<div class="matriz-casa">Casa {indice + 1}</div>')
                for campo in campos:
                    fila = st.columns(anchos)
                    fila[0].html(f'<div class="matriz-variable">{campo.etiqueta}</div>')
                    for indice in range(casas):
                        respuestas_lote[indice][campo.nombre] = _control_en_matriz(
                            campo, fila[indice + 1], indice
                        )

        with st.container(key="boton_predecir"):
            enviado = st.form_submit_button(
                f"Predecir {casas} casas" if casas != 1 else "Predecir 1 casa",
                type="primary",
                icon=":material/calculate:",
            )

    st.caption(
        "Lo que no existe no tiene medidas: si una casa lleva «No tiene garaje», su "
        "año, acabado, capacidad y área se mandan vacíos aunque los controles muestren "
        "otra cosa. Lo mismo con la chimenea, el revestimiento y el sótano."
    )

    if enviado:
        filas = [formulario.construir_fila(respuesta) for respuesta in respuestas_lote]
        try:
            with st.spinner(f"Consultando al modelo por {casas} casas..."):
                lote = api.predecir_varias(filas, configuracion.url_api)
        except (api.ApiNoDisponible, api.FilaRechazada, api.ApiFallo) as error:
            _avisar_del_fallo(error, lote=True)
        else:
            st.session_state["ultimo_lote"] = lote
            _resultado_lote(lote, desfase, _error_tipico(configuracion.url_api))

    ultimo = st.session_state.get("ultimo_lote")
    if ultimo is not None:
        st.divider()
        st.caption("Último lote de esta sesión, por si se cerró la ventana:")
        precios = [fila.precio for fila in ultimo.resultados if fila.tiene_precio]
        izquierda, derecha = st.columns([1, 2])
        izquierda.metric("Casas con precio", f"{ultimo.coherentes} de {ultimo.recibidas}")
        if precios:
            derecha.metric(
                "Precio mediano del lote", _precio(sorted(precios)[len(precios) // 2], 0)
            )
        st.markdown(f"**Identificador del lote** &nbsp; `{ultimo.uuid}`")

else:
    # --- Una casa -------------------------------------------------------------------
    respuestas: dict[str, Any] = {}

    with st.container(key="formulario_compacto"), st.form("formulario_prediccion", border=False):
        for seccion, campos in formulario.SECCIONES.items():
            # Cada sección se pliega. Arrancan todas abiertas: el formulario se ve
            # entero desde el principio y plegar es una decisión de quien lo llena, no
            # una sorpresa que le esconda campos que no sabe que existen.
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
        "Lo que no existe no tiene medidas: si eliges «No tiene garaje», su año, "
        "acabado, capacidad y área se mandan vacíos aunque los controles muestren otra "
        "cosa. Lo mismo con la chimenea, el revestimiento y el sótano."
    )

    if enviado:
        fila = formulario.construir_fila(respuestas)
        try:
            with st.spinner("Consultando al modelo..."):
                prediccion = api.predecir_una(fila, configuracion.url_api)
        except (api.ApiNoDisponible, api.FilaRechazada, api.ApiFallo) as error:
            _avisar_del_fallo(error, lote=False)
        else:
            st.session_state["ultima_prediccion"] = prediccion
            _resultado_una(prediccion, desfase)

    ultima = st.session_state.get("ultima_prediccion")
    if ultima is not None:
        fecha, zona = api.momento_legible(ultima.momento, desfase)
        st.divider()
        st.caption("Última estimación de esta sesión, por si se cerró la ventana:")
        izquierda, derecha = st.columns([1, 2])
        izquierda.metric("Precio estimado", _precio(ultima.precio, 0))
        derecha.markdown(
            f"**Fecha y hora** &nbsp; {fecha} ({zona})  \n**Identificador** &nbsp; `{ultima.uuid}`"
        )
