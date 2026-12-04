"""Pruebas del módulo de gráficos.

Lo que una prueba puede comprobar de una gráfica es limitado, y conviene ser honesto
sobre el límite: aquí se verifica que la figura se construye, que codifica los datos
que debe y que respeta las decisiones de diseño que no son negociables. **No se verifica
que la gráfica se lea bien**: eso solo se sabe abriéndola en el navegador.

Son pruebas de regresión sobre decisiones, no sobre apariencia. La más importante es
`test_la_evolucion_temporal_no_usa_doble_eje`: ese es el error que esta gráfica existe
para no cometer.
"""

from __future__ import annotations

import pandas as pd
import pytest

from webapp.datos import (
    correlaciones_con_precio,
    orden_de_barrios,
    tendencia_precio_area,
    ventas_por_mes,
)
from webapp.graficos import (
    DORADO,
    PALETA_CLARA,
    PALETA_OSCURA,
    TEMA_CLARO,
    TEMA_OSCURO,
    correlacion_con_precio,
    distribucion_del_precio,
    evolucion_temporal,
    paleta,
    precio_por_barrio,
    precio_por_calidad,
    precio_vs_area,
)


@pytest.fixture
def viviendas() -> pd.DataFrame:
    """Seis viviendas con variación en las cuatro dimensiones que usan las gráficas.

    Returns:
        Un DataFrame con lo justo para construir las seis figuras.
    """
    return pd.DataFrame(
        {
            "Id": [1, 2, 3, 524, 5, 6],
            "Neighborhood": ["NAmes", "NAmes", "CollgCr", "Edwards", "CollgCr", "Edwards"],
            "YrSold": [2006, 2007, 2008, 2008, 2009, 2010],
            "MoSold": [3, 6, 1, 7, 11, 5],
            "GrLivArea": [1200, 1400, 1800, 4676, 2100, 1500],
            "OverallQual": [5, 6, 7, 10, 8, 6],
            "SalePrice": [130000, 160000, 210000, 160000, 265000, 175000],
        }
    )


def test_la_distribucion_dibuja_un_histograma(viviendas: pd.DataFrame) -> None:
    """Una sola traza de histograma, sobre la columna de precio."""
    figura = distribucion_del_precio(viviendas)
    assert [traza.type for traza in figura.data] == ["histogram"]
    assert list(figura.data[0].x) == list(viviendas["SalePrice"])


def test_la_distribucion_marca_la_mediana(viviendas: pd.DataFrame) -> None:
    """La mediana va anotada: es la cifra que describe la vivienda típica."""
    figura = distribucion_del_precio(viviendas)
    textos = [anotacion.text for anotacion in figura.layout.annotations]
    assert any("mediana" in texto for texto in textos)


def test_el_precio_por_barrio_respeta_el_orden_pedido(viviendas: pd.DataFrame) -> None:
    """El eje usa el orden por precio mediano, no el alfabético de pandas."""
    orden = orden_de_barrios(viviendas)
    figura = precio_por_barrio(viviendas, orden)
    assert [traza.type for traza in figura.data] == ["box"]
    assert figura.layout.yaxis.categoryorder == "array"
    assert list(figura.layout.yaxis.categoryarray) == orden


def test_el_precio_por_calidad_pone_el_numero_de_ventas_en_el_eje(
    viviendas: pd.DataFrame,
) -> None:
    """Cada etiqueta lleva su `n`: una caja sobre una vivienda no describe nada."""
    figura = precio_por_calidad(viviendas)
    etiquetas = list(figura.layout.xaxis.ticktext)
    assert all("n=" in etiqueta for etiqueta in etiquetas)
    assert "6<br>n=2" in etiquetas


def test_la_dispersion_codifica_la_calidad_en_color(viviendas: pd.DataFrame) -> None:
    """El color lleva la calidad, en una rampa de un solo tono con barra de escala."""
    figura = precio_vs_area(viviendas, tendencia_precio_area(viviendas))
    nube = figura.data[0]
    assert list(nube.marker.color) == list(viviendas["OverallQual"])
    assert nube.marker.colorbar.title.text == "Calidad"
    assert (nube.marker.cmin, nube.marker.cmax) == (1, 10)


def test_la_dispersion_senala_las_ventas_atipicas(viviendas: pd.DataFrame) -> None:
    """La vivienda 524 queda anotada cuando está en el dato."""
    figura = precio_vs_area(viviendas, tendencia_precio_area(viviendas))
    textos = [anotacion.text for anotacion in figura.layout.annotations]
    assert "id 524" in textos


def test_la_dispersion_sin_tendencia_solo_dibuja_la_nube(viviendas: pd.DataFrame) -> None:
    """Sin recta que dibujar, la figura no inventa una traza vacía."""
    figura = precio_vs_area(viviendas, None)
    assert len(figura.data) == 1


def test_la_evolucion_temporal_no_usa_doble_eje(viviendas: pd.DataFrame) -> None:
    """Dos paneles con el mismo eje X, nunca dos escalas Y en un mismo plot.

    La alineación entre dos ejes verticales es arbitraria, así que un doble eje dibuja
    una correlación que el dato no afirma. Esta prueba existe para que nadie la
    reintroduzca «para ahorrar espacio»: un eje secundario superpuesto se declara con
    `overlaying`, y dos paneles no.
    """
    figura = evolucion_temporal(ventas_por_mes(viviendas))
    assert figura.layout.yaxis.overlaying is None
    assert figura.layout.yaxis2.overlaying is None
    # Dos paneles: cada eje Y ocupa su propia franja vertical, sin solaparse.
    arriba, abajo = figura.layout.yaxis.domain, figura.layout.yaxis2.domain
    assert abajo[1] <= arriba[0]


def test_la_evolucion_temporal_tiene_las_dos_medidas(viviendas: pd.DataFrame) -> None:
    """Precio mediano como línea arriba, volumen como barras abajo."""
    figura = evolucion_temporal(ventas_por_mes(viviendas))
    assert [traza.type for traza in figura.data] == ["scatter", "bar"]


def test_la_evolucion_temporal_avisa_del_ultimo_mes(viviendas: pd.DataFrame) -> None:
    """El mes final se anota, para que un mes incompleto no se lea como un derrumbe."""
    figura = evolucion_temporal(ventas_por_mes(viviendas))
    textos = [anotacion.text for anotacion in figura.layout.annotations]
    assert any("último mes con datos" in texto for texto in textos)
    assert any("may 2010" in texto for texto in textos)


def test_la_correlacion_codifica_el_signo_con_la_direccion() -> None:
    """La marca tiene un solo color cromático, así que el signo lo lleva la dirección.

    Una variable que baja con el precio extiende su barra a la izquierda del cero, y la
    línea del cero se dibuja para que eso se lea. Pintar el signo con dos dorados que
    nadie distingue habría fingido una codificación que no existe.
    """
    tabla = pd.DataFrame(
        {
            "Variable": ["Sube", "Baja"],
            "Correlación": [0.8, -0.6],
            "Observaciones": [100, 100],
        }
    )
    figura = correlacion_con_precio(tabla)
    # La figura invierte el orden para que la barra más fuerte quede arriba.
    assert list(figura.data[0].y) == ["Baja", "Sube"]
    assert figura.data[0].marker.color == DORADO
    assert figura.layout.xaxis.zeroline is True
    # El rango abarca la barra negativa entera: ninguna queda cortada.
    assert figura.layout.xaxis.range[0] <= -0.6


def test_todas_las_graficas_usan_el_dorado_de_galileo(viviendas: pd.DataFrame) -> None:
    """El color de marca sale del logotipo y no se retoca.

    `#a78d57` son los píxeles del aro del busto y de la regla bajo «UNIVERSIDAD». Esta
    prueba falla si alguien «ajusta» el tono para que combine mejor con algo.
    """
    assert DORADO == "#a78d57"
    assert PALETA_CLARA.tinta == "#171819"
    assert PALETA_CLARA.relleno == "rgba(167, 141, 87, 0.18)"

    assert distribucion_del_precio(viviendas).data[0].marker.color == DORADO
    assert precio_por_barrio(viviendas, orden_de_barrios(viviendas)).data[0].line.color == DORADO
    assert precio_por_calidad(viviendas).data[0].line.color == DORADO
    temporal = evolucion_temporal(ventas_por_mes(viviendas))
    assert temporal.data[0].line.color == DORADO
    assert temporal.data[1].marker.color == DORADO


def test_el_dorado_de_marca_es_el_mismo_en_los_dos_temas() -> None:
    """La identidad no cambia al cambiar de tema.

    El dorado da 3.19:1 sobre blanco y 5.93:1 sobre el fondo oscuro, y ambos superan el
    3:1 que necesita una marca gráfica, así que no hace falta una versión por tema.
    """
    assert PALETA_CLARA.serie == PALETA_OSCURA.serie == DORADO


def test_la_rampa_de_calidad_es_un_solo_tono_con_el_dorado_al_centro(
    viviendas: pd.DataFrame,
) -> None:
    """Magnitud ordenada va en una rampa de un tono, no en diez colores distintos.

    El paso central **es** el dorado de marca en los dos temas, no una aproximación.
    """
    assert [paso[1] for paso in PALETA_CLARA.rampa] == [
        "#c2b08a",
        "#b29b6b",
        DORADO,
        "#7f6c42",
        "#4a3e26",
    ]
    figura = precio_vs_area(viviendas, tendencia_precio_area(viviendas))
    assert [paso[1] for paso in figura.data[0].marker.colorscale] == [
        paso[1] for paso in PALETA_CLARA.rampa
    ]


def test_la_rampa_oscura_no_es_la_clara_invertida() -> None:
    """Cada paso del tema oscuro se eligió contra el fondo oscuro, no dando la vuelta.

    Sobre negro la rampa va de oscuro a claro, que es la dirección en la que «más» se
    separa del fondo. Si fuera la clara invertida, sus pasos serían los mismos cinco
    colores en orden contrario, y no lo son.
    """
    claros = [paso[1] for paso in PALETA_CLARA.rampa]
    oscuros = [paso[1] for paso in PALETA_OSCURA.rampa]
    assert oscuros != list(reversed(claros))
    assert oscuros == ["#7f6c42", "#9e8552", DORADO, "#c2b08a", "#d2c4a8"]
    # El dorado de marca sigue siendo el paso central en los dos.
    assert claros[2] == oscuros[2] == DORADO


@pytest.mark.parametrize("tema", [TEMA_CLARO, TEMA_OSCURO])
def test_las_seis_graficas_respetan_el_tema(viviendas: pd.DataFrame, tema: str) -> None:
    """Fondo, rejilla y texto de las seis salen de la paleta del tema pedido.

    Es la regresión que evita el fallo visible: una figura con fondo blanco sobre una
    página oscura es un rectángulo que deslumbra en medio del contenido.
    """
    tonos = paleta(tema)
    figuras = (
        distribucion_del_precio(viviendas, tema=tema),
        precio_por_barrio(viviendas, orden_de_barrios(viviendas), tema=tema),
        precio_vs_area(viviendas, tendencia_precio_area(viviendas), tema=tema),
        precio_por_calidad(viviendas, tema=tema),
        evolucion_temporal(ventas_por_mes(viviendas), tema=tema),
        correlacion_con_precio(correlaciones_con_precio(viviendas), tema=tema),
    )
    for figura in figuras:
        assert figura.layout.plot_bgcolor == tonos.superficie
        assert figura.layout.paper_bgcolor == tonos.superficie
        assert figura.layout.xaxis.gridcolor == tonos.rejilla
        assert figura.layout.font.color == tonos.tinta_secundaria
        for anotacion in figura.layout.annotations:
            assert anotacion.font.color == tonos.tinta_secundaria


def test_un_tema_desconocido_cae_en_el_claro() -> None:
    """Ante un valor que no se reconoce, se dibuja claro en vez de lanzar.

    Una gráfica con el cromo del tema equivocado se lee mal; una excepción no se lee.
    """
    assert paleta("sepia") is PALETA_CLARA
    assert paleta(TEMA_OSCURO) is PALETA_OSCURA


def test_la_correlacion_no_etiqueta_cada_barra(viviendas: pd.DataFrame) -> None:
    """Quince valores impresos sobre quince barras es ilegible: la tabla los lleva."""
    figura = correlacion_con_precio(correlaciones_con_precio(viviendas))
    assert not figura.data[0].text


@pytest.mark.parametrize("filas", [1, 2])
def test_las_graficas_aguantan_una_rebanada_diminuta(viviendas: pd.DataFrame, filas: int) -> None:
    """Un filtro muy estrecho deja una o dos viviendas, y nada debe lanzar.

    Es el caso al que llega un usuario que estrecha los cuatro filtros a la vez, y la
    vista solo se protege del vacío total.
    """
    pocas = viviendas.head(filas)
    distribucion_del_precio(pocas)
    precio_por_barrio(pocas, orden_de_barrios(pocas))
    precio_por_calidad(pocas)
    precio_vs_area(pocas, tendencia_precio_area(pocas))
    evolucion_temporal(ventas_por_mes(pocas))
