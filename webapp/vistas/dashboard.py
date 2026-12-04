"""Pestaña «Dashboard»: analítica de los datos con los que se entrenó el modelo.

Esta vista **compone y no calcula**: los cuatro KPIs, los cuatro filtros y las seis
gráficas salen de `webapp.datos` y `webapp.graficos`, que se pueden probar sin levantar
Streamlit. Aquí solo se decide qué va arriba, qué va al lado y qué texto acompaña a
cada cosa.

Tres decisiones de composición que no son de estilo:

- **Los filtros van en una sola fila arriba, y alcanzan a todo.** Los KPIs y las seis
  gráficas se dibujan sobre exactamente la misma rebanada del dato, así que una cifra
  de arriba y una barra de abajo nunca cuentan cosas distintas. Estar arriba y no en
  una barra lateral deja ver de un vistazo qué recorte se está mirando.
- **Una gráfica por fila, a ancho completo.** Ninguna va a media columna: a 25 barrios
  y 15 variables, las etiquetas necesitan el ancho para no solaparse.
- **Debajo de cada gráfica agregada hay una tabla desplegable.** Un valor al que solo
  se llega pasando el cursor por encima es un valor inaccesible: para quien no usa
  ratón, para quien exporta el dato y para quien necesita la cifra exacta.
- **El tema se resuelve una vez y se pasa a las seis gráficas.** Una figura con fondo
  blanco sobre una página oscura es un rectángulo que deslumbra en medio del contenido.
"""

import streamlit as st

from webapp import graficos
from webapp.columnas import IDS_ATIPICOS
from webapp.configuracion import obtener_configuracion
from webapp.datos import (
    DatosNoDisponibles,
    Filtros,
    aplicar_filtros,
    correlaciones_con_precio,
    faltantes_reales,
    obtener_entrenamiento,
    opciones_de_filtro,
    orden_de_barrios,
    precio_por_barrio,
    precio_por_calidad,
    resumen,
    sin_atipicos,
    tendencia_precio_area,
    ventas_por_mes,
)
from webapp.tema import tema_activo

#: La barra de herramientas de Plotly se recorta a lo que sirve a un lector de
#: negocio: zoom, desplazamiento y volver al encuadre inicial. Se quitan el lazo, la
#: selección y el logotipo, que solo añaden ruido.
CONTROLES = {
    "displaylogo": False,
    "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"],
}

configuracion = obtener_configuracion()

#: El tema que tiene puesto el navegador. Las seis gráficas lo reciben para que su
#: fondo, su rejilla y su texto se fundan con la página en vez de dibujar un
#: rectángulo blanco en medio de una pantalla oscura.
tema = tema_activo()

st.title("Dashboard")
st.caption("Las viviendas con las que se entrenó el modelo de precios.")

try:
    datos_completos = obtener_entrenamiento(configuracion.csv_entrenamiento)
except DatosNoDisponibles as error:
    st.error(str(error))
    st.stop()

# --- Filtros -----------------------------------------------------------------------
#
# Van arriba y en una sola fila, porque recortan todo lo que viene debajo: así el
# lector ve el recorte y los datos juntos, sin abrir nada.
#
# Las opciones se calculan sobre los datos completos, no sobre los ya filtrados: así
# los rangos de los controles no se mueven bajo el cursor cuando el usuario cambia una
# selección, y tampoco cambian al excluir las dos ventas atípicas.
opciones = opciones_de_filtro(datos_completos)

de_barrio, de_anio, de_calidad, de_precio = st.columns(4)

barrios = de_barrio.multiselect(
    "Barrio",
    options=opciones.barrios,
    default=[],
    placeholder=f"Todos ({len(opciones.barrios)})",
    help="Sin selección se incluyen todos los barrios.",
)
anios = de_anio.slider(
    "Año de venta",
    min_value=opciones.anios[0],
    max_value=opciones.anios[-1],
    value=(opciones.anios[0], opciones.anios[-1]),
    step=1,
)
calidad = de_calidad.slider(
    "Calidad general",
    min_value=opciones.calidad_minima,
    max_value=opciones.calidad_maxima,
    value=(opciones.calidad_minima, opciones.calidad_maxima),
    step=1,
    help="Calidad de materiales y acabados, de 1 (muy baja) a 10 (excelente).",
)
precio = de_precio.slider(
    "Rango de precio (USD)",
    min_value=opciones.precio_minimo,
    max_value=opciones.precio_maximo,
    value=(opciones.precio_minimo, opciones.precio_maximo),
    step=5_000,
    format="$%d",
)

# El interruptor va debajo de los cuatro filtros y no dentro de la fila: no recorta el
# dato por una dimensión, decide si se muestran dos registros concretos.
excluir = st.toggle(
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

base = sin_atipicos(datos_completos) if excluir else datos_completos
datos = aplicar_filtros(
    base,
    Filtros(barrios=tuple(barrios), anios=anios, calidad=calidad, precio=precio),
)

if datos.empty:
    st.warning(
        "Ninguna vivienda cumple los cuatro filtros a la vez. Amplía alguno en la barra lateral.",
        icon=":material/filter_alt_off:",
    )
    st.stop()

cifras = resumen(datos)

if len(datos) < len(datos_completos):
    st.caption(
        f"Mostrando {len(datos):,} de {len(datos_completos):,} viviendas.".replace(",", " ")
    )

# --- KPIs --------------------------------------------------------------------------
primera, segunda, tercera, cuarta = st.columns(4)
primera.metric("Viviendas", f"{cifras.filas:,}".replace(",", " "))
segunda.metric("Precio mediano", f"$ {cifras.precio_mediano:,.0f}".replace(",", " "))
tercera.metric(
    "Precio promedio",
    f"$ {cifras.precio_medio:,.0f}".replace(",", " "),
    help=(
        "El promedio queda por encima de la mediana porque unas pocas casas muy caras "
        "lo empujan. La mediana describe mejor la vivienda típica."
    ),
)
cuarta.metric(
    "Precio por pie²",
    f"$ {cifras.precio_por_pie2:,.1f}".replace(",", " "),
    help=(
        "Mediana del precio por pie cuadrado de área habitable sobre el nivel del "
        "suelo. No incluye el sótano: un sótano terminado y uno sin terminar valen "
        "muy distinto, y sumarlos mezclaría dos cosas en una sola cifra."
    ),
)

st.divider()

# --- Gráficas ----------------------------------------------------------------------

st.subheader("Distribución del precio")
st.caption("¿Cómo se reparten los precios? ¿Dónde está la vivienda típica?")
st.plotly_chart(
    graficos.distribucion_del_precio(datos, tema=tema),
    width="stretch",
    config=CONTROLES,
    key="distribucion",
)

st.subheader("Precio por calidad")
st.caption("¿Cuánto paga el mercado por la calidad de materiales y acabados?")
st.plotly_chart(
    graficos.precio_por_calidad(datos, tema=tema),
    width="stretch",
    config=CONTROLES,
    key="calidad",
)
with st.expander("Ver los datos"):
    st.caption(
        "`n` es el número de ventas del nivel. Una caja dibujada sobre dos o tres "
        "viviendas no describe un mercado."
    )
    st.dataframe(precio_por_calidad(datos), width="stretch", hide_index=True)

st.subheader("Precio contra área habitable")
st.caption(
    "¿Cuánto del precio explica el tamaño? El color añade la calidad general, porque "
    "dos casas del mismo tamaño y distinta calidad no valen lo mismo."
)
st.plotly_chart(
    graficos.precio_vs_area(datos, tendencia_precio_area(datos), tema=tema),
    width="stretch",
    config=CONTROLES,
    key="area",
)
if not excluir and datos["Id"].isin(IDS_ATIPICOS).any():
    st.caption(
        "Las dos viviendas señaladas son las ventas atípicas: entre las más grandes "
        "del conjunto y vendidas muy por debajo de la tendencia. Se pueden excluir "
        "desde la barra lateral."
    )

st.subheader("Evolución temporal")
st.caption(
    "¿A qué precio y en qué volumen se vendió a lo largo del tiempo? Son dos paneles "
    "con el mismo eje de tiempo, y no dos escalas en una sola gráfica: alinear dos "
    "ejes verticales es arbitrario y dibujaría una relación que el dato no afirma."
)
mensual = ventas_por_mes(datos)
st.plotly_chart(
    graficos.evolucion_temporal(mensual, tema=tema),
    width="stretch",
    config=CONTROLES,
    key="tiempo",
)
st.caption(
    "El último mes del conjunto es un mes incompleto: los datos de Ames terminan en "
    "julio de 2010. La caída final del volumen es ese corte, no el mercado."
)
with st.expander("Ver los datos"):
    st.dataframe(mensual, width="stretch", hide_index=True)

st.subheader("Precio por barrio")
st.caption(
    "¿Cuánto vale la ubicación? Las cajas muestran además la dispersión: dos barrios "
    "con medianas parecidas pueden ser muy distintos de predecir."
)
st.plotly_chart(
    graficos.precio_por_barrio(datos, orden_de_barrios(datos), tema=tema),
    width="stretch",
    config=CONTROLES,
    key="barrio",
)
with st.expander("Ver los datos"):
    st.dataframe(precio_por_barrio(datos), width="stretch", hide_index=True)

st.subheader("Qué se relaciona con el precio")
st.caption(
    "Las 15 variables numéricas más relacionadas con el precio, por correlación de "
    "Pearson. Una barra hacia la izquierda del cero sería una variable que baja cuando "
    "el precio sube."
)
correlaciones = correlaciones_con_precio(datos)
if correlaciones.empty:
    st.info(
        "Hacen falta al menos tres viviendas para calcular correlaciones.",
        icon=":material/info:",
    )
else:
    st.plotly_chart(
        graficos.correlacion_con_precio(correlaciones, tema=tema),
        width="stretch",
        config=CONTROLES,
        key="correlacion",
    )
    st.caption(
        "**Correlación no es causa.** «Plazas de garaje» aparece alto sobre todo "
        "porque las casas caras son grandes, no porque añadir una plaza suba el "
        "precio en esa proporción. Quedan fuera las columnas que el CSV guarda como "
        "números pero son códigos, como el tipo de vivienda y el mes de venta: su "
        "correlación no significaría nada."
    )
    with st.expander("Ver los datos"):
        st.caption(
            "`Observaciones` son las viviendas usadas en cada cálculo: las columnas "
            "con faltantes reales usan menos que el resto."
        )
        st.dataframe(
            correlaciones.drop(columns=["columna"]),
            width="stretch",
            hide_index=True,
        )

st.divider()

# --- El dato crudo -----------------------------------------------------------------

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
