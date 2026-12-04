"""Las seis gráficas del dashboard, construidas con Plotly.

Cada función recibe un DataFrame **ya filtrado** y devuelve una figura. No tocan
Streamlit, no leen archivos y no deciden qué datos mirar: eso permite construirlas y
revisarlas en una terminal, y obliga a que la vista se quede en componer.

Criterios de diseño que se siguen en todas, y por qué
-----------------------------------------------------

**La paleta sale del logotipo de la Universidad Galileo**, contando sus píxeles: el
dorado `#a78d57` y el casi negro `#171819`. Los tonos no se retocan «para que
combinen». Como la marca tiene un solo color cromático, la rampa secuencial se
construye variando solo la luminosidad de ese dorado, y el dorado exacto es su paso
central. Ver el bloque de paleta más abajo para las dos consecuencias que esto tiene.

**Hay dos paletas, una por tema, y la oscura está elegida, no invertida.** Cada función
recibe `tema` y pinta con la paleta que corresponde. El dorado de marca es el mismo en
las dos (da 3.19:1 sobre blanco y 5.93:1 sobre el fondo oscuro, y ambos superan el 3:1
que necesita una marca gráfica), así que la identidad no cambia al cambiar de tema. Lo
que cambia es el cromo y **la dirección de la rampa**: sobre blanco va de claro a
oscuro, sobre negro de oscuro a claro, porque en los dos casos el paso que queda más
cerca del fondo tiene que seguir separándose de él.

**Nunca dos escalas Y en un mismo plot.** La alineación entre dos ejes verticales es
arbitraria, así que un doble eje inventa una correlación que no está en el dato. Donde
hacen falta dos medidas sobre el mismo tiempo, se usan dos paneles que comparten el eje
X (ver `evolucion_temporal`).

**El color codifica el trabajo que hace, no decora.** Una sola serie va en un solo
tono; magnitud continua va en una rampa de ese mismo tono. Colorear barras de un
ranking con una rampa sería codificar dos veces lo que la longitud de la barra ya
dice.

**Marcas finas y cromo recesivo.** Rejilla y ejes a un paso del fondo, líneas de 2 px,
sin etiquetas de valor sobre cada punto: para leer cifras exactas están las tablas que
la vista despliega debajo de cada gráfica.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from webapp.columnas import (
    AREA_HABITABLE,
    BARRIO,
    CALIDAD,
    ID,
    IDS_ATIPICOS,
    OBJETIVO,
    etiqueta,
)

# --- Paleta de la Universidad Galileo -----------------------------------------------
#
# Los dos colores de marca se extrajeron contando los píxeles del logotipo
# (`Galileo-Sin-slogan-1-1536x539.png`), no a ojo ni de memoria:
#
#   #a78d57  dorado      el aro del busto y la regla bajo «UNIVERSIDAD»  (13 976 px)
#   #171819  casi negro  el logotipo «Galileo UNIVERSIDAD»               (51 225 px)
#
# El busto es una fotografía, así que sus grises y marrones no son color de marca.
#
# Dos consecuencias de que la marca tenga **un solo color cromático**, y por qué se
# resolvieron así:
#
# 1. Donde hacía falta una rampa secuencial (la calidad en la dispersión), se construyó
#    variando la luminosidad del dorado con el tono fijo en H=40.5. El dorado exacto es
#    el paso central de esa rampa, no una aproximación.
# 2. Donde hacía falta un par divergente (el signo de una correlación), **no se inventó
#    un segundo tono**: la dirección de la barra respecto del cero ya codifica el signo,
#    y se hizo visible la línea del cero para que se lea sin ambigüedad. Falsear una
#    polaridad con dos dorados que nadie distingue habría sido peor que no codificarla.

#: El dorado de Galileo, tal cual sale del logotipo. Es el mismo en los dos temas.
DORADO = "#a78d57"

#: Nombres de los dos temas. Son los valores que aceptan las funciones de este módulo.
TEMA_CLARO = "claro"
TEMA_OSCURO = "oscuro"


@dataclass(frozen=True)
class Paleta:
    """Los colores de un tema.

    Separar la paleta de las figuras es lo que permite dibujar las dos versiones de una
    gráfica y compararlas sin levantar Streamlit, y lo que evita que el tema se cuele
    dentro de cada función como una condicional suelta.
    """

    #: Fondo sobre el que se dibuja. Es el que vuelve visibles los separadores.
    superficie: str
    #: Texto principal.
    tinta: str
    #: Texto secundario: títulos de eje, marcas, anotaciones.
    tinta_secundaria: str
    #: Rejilla y línea base, a un paso del fondo, nunca punteadas.
    rejilla: str
    linea_base: str
    #: Color de una serie única: el dorado de marca en ambos temas.
    serie: str
    #: El dorado translúcido, para el relleno de las cajas.
    relleno: str
    #: Rampa secuencial de un solo tono para magnitud continua.
    rampa: tuple[tuple[float, str], ...]


#: Tema claro. La rampa va de claro a oscuro y su paso más claro da 2.13:1 sobre
#: blanco: por debajo de 2:1 se perdería contra el fondo. El dorado de marca es el paso
#: central. El texto secundario es gris neutro y no dorado, porque el dorado da 3.19:1
#: y un texto necesita 4.5:1.
PALETA_CLARA = Paleta(
    superficie="#ffffff",
    tinta="#171819",
    tinta_secundaria="#666666",
    rejilla="#e7e7e7",
    linea_base="#c2c2c2",
    serie=DORADO,
    relleno="rgba(167, 141, 87, 0.18)",
    rampa=(
        (0.00, "#c2b08a"),
        (0.25, "#b29b6b"),
        (0.50, DORADO),
        (0.75, "#7f6c42"),
        (1.00, "#4a3e26"),
    ),
)

#: Tema oscuro. **No es la paleta clara invertida**: cada paso se eligió contra el
#: fondo oscuro y se midió contra él. La rampa va de oscuro a claro, que es la
#: dirección en la que «más» se separa del fondo cuando el fondo es negro; su paso más
#: oscuro da 3.71:1 y el más claro 10.98:1. El dorado de marca sigue siendo el paso
#: central, así que la identidad es la misma en los dos temas.
PALETA_OSCURA = Paleta(
    superficie="#0e1117",
    tinta="#fafafa",
    tinta_secundaria="#a3a8b0",
    rejilla="#2b2f36",
    linea_base="#454a52",
    serie=DORADO,
    relleno="rgba(167, 141, 87, 0.22)",
    rampa=(
        (0.00, "#7f6c42"),
        (0.25, "#9e8552"),
        (0.50, DORADO),
        (0.75, "#c2b08a"),
        (1.00, "#d2c4a8"),
    ),
)


def paleta(tema: str) -> Paleta:
    """Devuelve la paleta del tema pedido.

    Args:
        tema: `TEMA_CLARO` o `TEMA_OSCURO`.

    Returns:
        La paleta correspondiente. Ante un valor desconocido devuelve la clara, porque
        es el fondo sobre el que la aplicación arranca: una gráfica con el cromo del
        tema equivocado se lee mal, pero una excepción no se lee en absoluto.
    """
    return PALETA_OSCURA if tema == TEMA_OSCURO else PALETA_CLARA


#: Tipografía: la misma sans del sistema en todo, sin faces decorativas.
FUENTE = 'system-ui, -apple-system, "Segoe UI", sans-serif'

#: Nombres de mes en español. Se escriben a mano en vez de depender del `locale` del
#: sistema, que en una máquina distinta daría los meses en otro idioma.
MESES = (
    "ene",
    "feb",
    "mar",
    "abr",
    "may",
    "jun",
    "jul",
    "ago",
    "sep",
    "oct",
    "nov",
    "dic",
)


def _mes_legible(fecha: pd.Timestamp) -> str:
    """Formatea una fecha como «jul 2010».

    Args:
        fecha: Fecha cuyo mes y año interesan.

    Returns:
        El mes abreviado en español y el año.
    """
    return f"{MESES[fecha.month - 1]} {fecha.year}"


def _disposicion(
    figura: go.Figure, tonos: Paleta, alto: int, titulo_x: str, titulo_y: str
) -> go.Figure:
    """Aplica a una figura el cromo común a todas las gráficas del dashboard.

    Centraliza fondo, tipografía, rejilla, márgenes y la capa de hover para que las
    seis gráficas se lean como un solo sistema y no como seis estilos distintos.

    Args:
        figura: Figura a la que aplicar el estilo.
        tonos: Paleta del tema activo.
        alto: Altura en píxeles, incluida la banda de las etiquetas del eje X.
        titulo_x: Título del eje horizontal.
        titulo_y: Título del eje vertical.

    Returns:
        La misma figura, modificada en el sitio.
    """
    figura.update_layout(
        paper_bgcolor=tonos.superficie,
        plot_bgcolor=tonos.superficie,
        font={"family": FUENTE, "size": 13, "color": tonos.tinta_secundaria},
        height=alto,
        margin={"l": 8, "r": 8, "t": 8, "b": 8},
        hoverlabel={
            "bgcolor": tonos.superficie,
            "bordercolor": tonos.linea_base,
            "font": {"family": FUENTE, "size": 13, "color": tonos.tinta},
        },
        showlegend=False,
        bargap=0.25,
    )
    ejes = {
        "showgrid": True,
        "gridcolor": tonos.rejilla,
        "gridwidth": 1,
        "griddash": "solid",
        "zeroline": False,
        "linecolor": tonos.linea_base,
        "linewidth": 1,
        "ticks": "outside",
        "tickcolor": tonos.linea_base,
        "ticklen": 4,
        "title_font": {"size": 12, "color": tonos.tinta_secundaria},
    }
    figura.update_xaxes(**ejes, title_text=titulo_x)
    figura.update_yaxes(**ejes, title_text=titulo_y)
    return figura


def distribucion_del_precio(
    datos: pd.DataFrame, bloques: int = 40, tema: str = TEMA_CLARO
) -> go.Figure:
    """Histograma de los precios de venta, con la mediana marcada.

    Responde a «¿cómo se reparten los precios?»: el histograma muestra que la
    distribución tiene una cola larga a la derecha, es decir que el promedio queda por
    encima de la mediana porque unas pocas casas caras lo empujan. Por eso el
    dashboard publica las dos cifras y no solo el promedio.

    Args:
        datos: DataFrame ya filtrado.
        bloques: Número de barras del histograma.
        tema: `TEMA_CLARO` o `TEMA_OSCURO`.

    Returns:
        La figura del histograma.
    """
    tonos = paleta(tema)
    precio = datos[OBJETIVO]
    figura = go.Figure(
        go.Histogram(
            x=precio,
            nbinsx=bloques,
            marker={"color": tonos.serie, "cornerradius": 4},
            hovertemplate="De $ %{x}<br>%{y} viviendas<extra></extra>",
        )
    )
    if len(precio) > 0:
        mediana = float(precio.median())
        figura.add_vline(
            x=mediana,
            line_width=2,
            line_color=tonos.tinta_secundaria,
            annotation_text=f"mediana $ {mediana:,.0f}".replace(",", " "),
            annotation_position="top right",
            annotation_font={"family": FUENTE, "size": 12, "color": tonos.tinta_secundaria},
        )
    _disposicion(figura, tonos, alto=340, titulo_x="Precio de venta (USD)", titulo_y="Viviendas")
    figura.update_layout(bargap=0.04)
    return figura


def precio_por_barrio(datos: pd.DataFrame, orden: list[str], tema: str = TEMA_CLARO) -> go.Figure:
    """Diagrama de cajas del precio por barrio, ordenado por precio mediano.

    Responde a «¿cuánto vale la ubicación?». Se eligió la caja sobre la barra de
    promedio porque la barra esconde justo lo que el negocio necesita saber: dos
    barrios pueden tener medianas parecidas y dispersiones muy distintas, y en el
    segundo caso el precio de una vivienda concreta es mucho menos predecible.

    Los puntos que quedan fuera de los bigotes se dibujan: son ventas reales.

    Args:
        datos: DataFrame ya filtrado.
        orden: Barrios de menor a mayor precio mediano, tal como los da
            `datos.orden_de_barrios`. El más caro queda arriba.
        tema: `TEMA_CLARO` o `TEMA_OSCURO`.

    Returns:
        La figura con una caja por barrio.
    """
    tonos = paleta(tema)
    figura = go.Figure(
        go.Box(
            x=datos[OBJETIVO],
            y=datos[BARRIO],
            orientation="h",
            fillcolor=tonos.relleno,
            line={"color": tonos.serie, "width": 1.5},
            marker={"color": tonos.serie, "size": 5, "opacity": 0.6},
            hovertemplate="%{y}<br>$ %{x}<extra></extra>",
        )
    )
    _disposicion(
        figura,
        tonos,
        alto=max(360, 26 * max(len(orden), 1) + 90),
        titulo_x="Precio de venta (USD)",
        titulo_y="",
    )
    figura.update_yaxes(
        categoryorder="array",
        categoryarray=orden,
        showgrid=False,
        ticks="",
        tickfont={"size": 12},
    )
    return figura


def precio_vs_area(
    datos: pd.DataFrame, tendencia: tuple[float, float] | None, tema: str = TEMA_CLARO
) -> go.Figure:
    """Dispersión de precio contra área habitable, con la calidad en color.

    Responde a «¿cuánto del precio explica el tamaño?». El color añade la calidad
    general porque sin ella la nube parece solo ruidosa: una casa grande de calidad 5 y
    otra del mismo tamaño de calidad 9 no valen lo mismo, y la rampa lo deja ver.

    La calidad va en la rampa dorada, de claro a oscuro, porque es una magnitud
    ordenada. Sus diez niveles no se pintan con diez colores distintos: a partir de
    siete clases los tonos vecinos se confunden.

    Args:
        datos: DataFrame ya filtrado.
        tendencia: Pendiente y ordenada de la recta de mínimos cuadrados, tal como las
            da `datos.tendencia_precio_area`, o `None` para no dibujarla.
        tema: `TEMA_CLARO` o `TEMA_OSCURO`.

    Returns:
        La figura de dispersión.
    """
    tonos = paleta(tema)
    figura = go.Figure(
        go.Scatter(
            x=datos[AREA_HABITABLE],
            y=datos[OBJETIVO],
            mode="markers",
            marker={
                "size": 9,
                "color": datos[CALIDAD],
                "colorscale": [list(paso) for paso in tonos.rampa],
                "cmin": 1,
                "cmax": 10,
                "opacity": 0.85,
                "line": {"width": 1.5, "color": tonos.superficie},
                "colorbar": {
                    "title": {
                        "text": "Calidad",
                        "font": {"size": 12, "color": tonos.tinta_secundaria},
                    },
                    "thickness": 10,
                    "len": 0.75,
                    "outlinewidth": 0,
                    "tickfont": {"size": 11, "color": tonos.tinta_secundaria},
                },
            },
            customdata=datos[[CALIDAD, BARRIO]],
            hovertemplate=(
                "%{x} pies cuadrados<br>$ %{y}<br>"
                "Calidad %{customdata[0]}<br>%{customdata[1]}<extra></extra>"
            ),
        )
    )

    if tendencia is not None and len(datos) > 0:
        pendiente, ordenada = tendencia
        extremos = [float(datos[AREA_HABITABLE].min()), float(datos[AREA_HABITABLE].max())]
        figura.add_trace(
            go.Scatter(
                x=extremos,
                y=[ordenada + pendiente * borde for borde in extremos],
                mode="lines",
                line={"color": tonos.tinta_secundaria, "width": 2},
                hovertemplate=f"Tendencia: $ {pendiente:,.0f} por pie cuadrado<extra></extra>",
            )
        )
        figura.add_annotation(
            x=extremos[1],
            y=ordenada + pendiente * extremos[1],
            text=f"tendencia: $ {pendiente:,.0f} / pie cuadrado".replace(",", " "),
            showarrow=False,
            xanchor="right",
            yshift=-16,
            font={"family": FUENTE, "size": 12, "color": tonos.tinta_secundaria},
        )

    atipicas = datos[datos[ID].isin(IDS_ATIPICOS)]
    for _, vivienda in atipicas.iterrows():
        figura.add_annotation(
            x=float(vivienda[AREA_HABITABLE]),
            y=float(vivienda[OBJETIVO]),
            text=f"id {int(vivienda[ID])}",
            showarrow=True,
            arrowhead=0,
            arrowwidth=1,
            arrowcolor=tonos.linea_base,
            ax=0,
            ay=28,
            font={"family": FUENTE, "size": 11, "color": tonos.tinta_secundaria},
        )

    _disposicion(
        figura,
        tonos,
        alto=420,
        titulo_x="Área habitable (pies cuadrados)",
        titulo_y="Precio de venta (USD)",
    )
    return figura


def precio_por_calidad(datos: pd.DataFrame, tema: str = TEMA_CLARO) -> go.Figure:
    """Diagrama de cajas del precio por nivel de calidad general.

    Responde a «¿cuánto paga el mercado por la calidad?», que es la relación más fuerte
    del dataset (correlación 0.79 con el precio).

    Cada etiqueta del eje lleva el número de ventas de ese nivel. No es un adorno: en
    el dataset completo los niveles 1 y 2 tienen 2 y 3 viviendas, y una caja dibujada
    sobre dos observaciones no describe un mercado. Sin ese dato a la vista, el
    gráfico invita a conclusiones que el dato no sostiene.

    Args:
        datos: DataFrame ya filtrado.
        tema: `TEMA_CLARO` o `TEMA_OSCURO`.

    Returns:
        La figura con una caja por nivel de calidad presente en los datos.
    """
    tonos = paleta(tema)
    conteos = datos.groupby(CALIDAD, observed=True)[OBJETIVO].size().sort_index()
    figura = go.Figure(
        go.Box(
            x=datos[CALIDAD],
            y=datos[OBJETIVO],
            fillcolor=tonos.relleno,
            line={"color": tonos.serie, "width": 1.5},
            marker={"color": tonos.serie, "size": 5, "opacity": 0.6},
            hovertemplate="Calidad %{x}<br>$ %{y}<extra></extra>",
        )
    )
    _disposicion(
        figura,
        tonos,
        alto=400,
        titulo_x=f"{etiqueta(CALIDAD)} (1 a 10)",
        titulo_y="Precio de venta (USD)",
    )
    figura.update_xaxes(
        showgrid=False,
        tickmode="array",
        tickvals=[int(nivel) for nivel in conteos.index],
        ticktext=[f"{int(nivel)}<br>n={conteo}" for nivel, conteo in conteos.items()],
        tickfont={"size": 12},
    )
    return figura


def evolucion_temporal(serie: pd.DataFrame, tema: str = TEMA_CLARO) -> go.Figure:
    """Precio mediano y volumen de ventas mes a mes, en dos paneles con el mismo eje X.

    Responde a dos preguntas a la vez: «¿a qué precio se vendió?» y «¿cuánto se
    vendió?».

    **Son dos paneles y no dos escalas en un plot a propósito.** Un doble eje Y obliga a
    elegir una alineación arbitraria entre las dos escalas, y esa elección dibuja una
    correlación que no está en el dato. Dos paneles alineados por el tiempo dejan
    comparar la forma de las dos series sin afirmar nada sobre su relación.

    El último mes se anota explícitamente: los datos de Ames terminan en julio de 2010,
    así que la última barra es un mes incompleto. Sin la nota, se lee como un derrumbe
    del mercado que nunca ocurrió.

    Args:
        serie: Tabla mensual tal como la da `datos.ventas_por_mes`, con las columnas
            `Mes`, `Ventas` y `Precio mediano`.
        tema: `TEMA_CLARO` o `TEMA_OSCURO`.

    Returns:
        La figura de dos paneles.
    """
    tonos = paleta(tema)
    figura = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.09,
        row_heights=[0.55, 0.45],
    )
    figura.add_trace(
        go.Scatter(
            x=serie["Mes"],
            y=serie["Precio mediano"],
            mode="lines",
            line={"color": tonos.serie, "width": 2, "shape": "linear"},
            hovertemplate="%{x|%b %Y}<br>Precio mediano $ %{y}<extra></extra>",
        ),
        row=1,
        col=1,
    )
    figura.add_trace(
        go.Bar(
            x=serie["Mes"],
            y=serie["Ventas"],
            marker={"color": tonos.serie, "cornerradius": 4},
            hovertemplate="%{x|%b %Y}<br>%{y} ventas<extra></extra>",
        ),
        row=2,
        col=1,
    )

    if not serie.empty:
        ultimo = serie["Mes"].iloc[-1]
        figura.add_annotation(
            x=ultimo,
            y=1.0,
            yref="paper",
            text=f"último mes con datos: {_mes_legible(ultimo)}",
            showarrow=False,
            xanchor="right",
            yanchor="bottom",
            font={"family": FUENTE, "size": 12, "color": tonos.tinta_secundaria},
        )

    _disposicion(figura, tonos, alto=460, titulo_x="", titulo_y="")
    figura.update_yaxes(title_text="Precio mediano (USD)", row=1, col=1)
    figura.update_yaxes(title_text="Ventas en el mes", row=2, col=1)
    figura.update_xaxes(showgrid=False, row=1, col=1)
    figura.update_xaxes(showgrid=False, title_text="Mes de cierre", row=2, col=1)
    return figura


def correlacion_con_precio(tabla: pd.DataFrame, tema: str = TEMA_CLARO) -> go.Figure:
    """Barras de la correlación de cada variable con el precio, de mayor a menor.

    Responde a «¿qué mueve el precio?». Confirma, sobre el dato que el negocio está
    mirando, el hallazgo del modelado: la calidad general y el área habitable son las
    dos variables que más lo explican.

    El signo lo lleva la **dirección** de la barra respecto de la línea del cero, que se
    dibuja a propósito: una variable que baja con el precio extiende su barra hacia la
    izquierda. No se usa un par de colores divergente porque la marca tiene un solo
    color cromático, y dos dorados que nadie distingue habrían fingido una codificación
    que no existe. La longitud ya codifica la fuerza, así que tampoco se le añade una
    rampa encima.

    No lleva una etiqueta de valor sobre cada barra: con quince barras eso se vuelve
    ilegible. Las cifras exactas están en la tabla que la vista despliega debajo.

    Una advertencia que la gráfica no puede dar por sí sola, y que la vista escribe al
    pie: la correlación mide relación lineal, no causa. «Plazas de garaje» correlaciona
    con el precio sobre todo porque las casas caras son grandes, no porque añadir una
    plaza suba el precio en esa proporción.

    Args:
        tabla: Tabla tal como la da `datos.correlaciones_con_precio`, con las columnas
            `Variable`, `Correlación` y `Observaciones`.
        tema: `TEMA_CLARO` o `TEMA_OSCURO`.

    Returns:
        La figura de barras horizontales.
    """
    tonos = paleta(tema)
    ordenada = tabla.iloc[::-1]
    figura = go.Figure(
        go.Bar(
            x=ordenada["Correlación"],
            y=ordenada["Variable"],
            orientation="h",
            marker={"color": tonos.serie, "cornerradius": 4},
            customdata=ordenada["Observaciones"],
            hovertemplate=(
                "%{y}<br>correlación %{x:.3f}<br>sobre %{customdata} viviendas<extra></extra>"
            ),
        )
    )
    _disposicion(
        figura,
        tonos,
        alto=max(360, 26 * max(len(ordenada), 1) + 90),
        titulo_x="Correlación de Pearson con el precio",
        titulo_y="",
    )
    figura.update_yaxes(showgrid=False, ticks="", tickfont={"size": 12})
    figura.update_xaxes(
        range=[min(0.0, float(ordenada["Correlación"].min()) - 0.05), 1.0],
        zeroline=True,
        zerolinecolor=tonos.linea_base,
        zerolinewidth=1,
    )
    return figura
