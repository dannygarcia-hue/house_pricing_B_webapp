"""Pruebas del menú lateral y de la detección del tema.

Estas sí ejecutan `app.py` entero, y no una vista suelta como `test_vistas.py`: el menú
se dibuja en el punto de entrada, antes de que corra ninguna página.

**No necesitan el CSV.** El menú se emite antes de `navegacion.run()`, así que aunque
el dashboard se detenga por falta de datos, las tarjetas ya están en la página. Eso es
justamente lo que debe pasar: quedarse sin datos no puede dejar al usuario sin menú.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from webapp.graficos import DORADO, TEMA_CLARO
from webapp.menu import INSTITUCION, TITULO
from webapp.tema import tema_activo

RAIZ = Path(__file__).resolve().parent.parent

#: Lo que el usuario pidió que dijera cada tarjeta, palabra por palabra.
DESCRIPCIONES = {
    "Dashboard": "Analiza precios y ventas",
    "Predicción": "Estima el precio de una casa",
    "Usuario": "Tu información general",
}


def _aplicacion() -> AppTest:
    """Ejecuta el punto de entrada completo.

    Returns:
        La aplicación ya ejecutada, para interrogar su contenido.
    """
    return AppTest.from_file(str(RAIZ / "app.py"), default_timeout=120).run()


def _bloques_html(aplicacion: AppTest) -> list[str]:
    """Devuelve el contenido de los bloques de HTML crudo de la página.

    Args:
        aplicacion: La aplicación ya ejecutada.

    Returns:
        El cuerpo de cada bloque emitido con `st.html`.
    """
    return [elemento.body for elemento in aplicacion.get("html")]


def test_el_punto_de_entrada_se_ejecuta_sin_excepciones() -> None:
    """`app.py` arranca aunque el CSV no esté: el menú no depende de los datos."""
    aplicacion = _aplicacion()
    assert not aplicacion.exception, [error.value for error in aplicacion.exception]


def test_el_menu_tiene_una_tarjeta_por_pestana_con_su_descripcion() -> None:
    """Icono, nombre y una línea que explique qué hace, en lenguaje de negocio."""
    aplicacion = _aplicacion()
    tarjetas = aplicacion.sidebar.button
    assert len(tarjetas) == 3

    for tarjeta, (nombre, descripcion) in zip(tarjetas, DESCRIPCIONES.items(), strict=True):
        assert tarjeta.label == f"**{nombre}**  \n{descripcion}"


def test_el_encabezado_lleva_el_titulo_y_la_institucion() -> None:
    """«House Pricing» arriba y «UNIVERSIDAD GALILEO» debajo."""
    marcado = "".join(_bloques_html(_aplicacion()))
    assert TITULO == "House Pricing"
    assert INSTITUCION == "UNIVERSIDAD GALILEO"
    assert marcado.index(TITULO) < marcado.index(INSTITUCION)


def test_la_pestana_activa_esta_resaltada() -> None:
    """La activa se marca de dos formas, para que sobreviva a que el CSS no cargue."""
    aplicacion = _aplicacion()
    tipos = [tarjeta.proto.type for tarjeta in aplicacion.sidebar.button]
    assert tipos == ["primary", "secondary", "secondary"]

    # Y el CSS apunta a la clase de esa tarjeta en concreto.
    clave = aplicacion.sidebar.button[0].key
    estilos = "".join(bloque for bloque in _bloques_html(aplicacion) if "<style>" in bloque)
    assert f".st-key-{clave}" in estilos


def test_el_menu_usa_el_dorado_de_galileo() -> None:
    """Los acentos del menú salen del mismo dorado que las gráficas."""
    estilos = "".join(bloque for bloque in _bloques_html(_aplicacion()) if "<style>" in bloque)
    assert DORADO in estilos


def test_la_tarjeta_activa_no_pinta_texto_blanco_sobre_dorado() -> None:
    """El dorado da 3.19:1 y un texto necesita 4.5:1.

    Pintar la opción activa con dorado sólido y texto blanco encima dejaría por debajo
    del mínimo legible justo al elemento que dice dónde estás. Se resalta con un
    relleno dorado tenue y el texto en la tinta normal.
    """
    estilos = "".join(bloque for bloque in _bloques_html(_aplicacion()) if "<style>" in bloque)
    activa = estilos[estilos.index(".st-key-menu_") :]
    assert "rgba(167, 141, 87, 0.16)" in activa
    assert "color: #ffffff" not in activa.lower()


def test_pulsar_otra_pestana_navega() -> None:
    """La segunda tarjeta lleva a Predicción."""
    aplicacion = _aplicacion()
    aplicacion.sidebar.button[1].click().run()
    assert not aplicacion.exception, [error.value for error in aplicacion.exception]
    assert [titulo.value for titulo in aplicacion.title] == ["Predicción"]
    tipos = [tarjeta.proto.type for tarjeta in aplicacion.sidebar.button]
    assert tipos == ["secondary", "primary", "secondary"]


def test_sin_navegador_detras_el_tema_es_el_claro() -> None:
    """`st.context.theme` viene vacío bajo pruebas, y eso no puede romper nada.

    El claro es el que corresponde: es el fondo sobre el que arranca la aplicación.
    """
    assert tema_activo() == TEMA_CLARO


@pytest.mark.parametrize("indice", [0, 1, 2])
def test_cada_tarjeta_lleva_su_icono(indice: int) -> None:
    """Sin icono la tarjeta pierde la mitad de lo que la hace reconocible de un vistazo."""
    tarjeta = _aplicacion().sidebar.button[indice]
    assert tarjeta.proto.icon.startswith(":material/")
