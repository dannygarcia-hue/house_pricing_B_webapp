"""Pruebas de humo de las tres vistas, con el motor de pruebas de Streamlit.

`AppTest` ejecuta el script de una vista como lo haría el servidor y deja ver las
excepciones. Es la única forma de detectar que una vista se rompió sin abrir el
navegador: un error dentro de un script de Streamlit no hace fallar a `pytest` por sí
solo.

Las que necesitan el CSV real **se saltan solas** si no está descargado, igual que en
el repositorio del API con el registro de MLflow: una suite que falle por datos
ausentes no distingue entre código roto y entorno incompleto.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from webapp.configuracion import obtener_configuracion
from webapp.formulario import MAXIMO_DE_CASAS

RAIZ = Path(__file__).resolve().parent.parent
VISTAS = RAIZ / "webapp" / "vistas"

#: El CSV de entrenamiento no se versiona; sin él, el dashboard no se puede ejercitar.
hay_datos = obtener_configuracion().csv_entrenamiento.exists()
necesita_datos = pytest.mark.skipif(
    not hay_datos, reason="El CSV de entrenamiento no está descargado en esta máquina."
)


def _a_numero(texto: str) -> int:
    """Convierte una métrica formateada para el negocio de vuelta a entero.

    Args:
        texto: El valor tal como lo muestra `st.metric`, con separadores de miles
            que pueden ser espacios finos, comas o puntos.

    Returns:
        El número que representa.
    """
    return int("".join(c for c in texto if c.isdigit()))


def _ejecutar(nombre: str) -> AppTest:
    """Ejecuta una vista y devuelve el resultado.

    Args:
        nombre: Nombre del módulo de la vista, sin extensión.

    Returns:
        La aplicación ya ejecutada, para interrogar su contenido.
    """
    return AppTest.from_file(str(VISTAS / f"{nombre}.py"), default_timeout=90).run()


@pytest.mark.parametrize(
    ("vista", "titulo"),
    [("dashboard", "Dashboard"), ("prediccion", "Predicción"), ("usuario", "Usuario")],
)
def test_la_vista_se_ejecuta_sin_excepciones(vista: str, titulo: str) -> None:
    """Cada pestaña se renderiza y pone su título."""
    if vista == "dashboard" and not hay_datos:
        pytest.skip("El CSV de entrenamiento no está descargado en esta máquina.")
    aplicacion = _ejecutar(vista)
    assert not aplicacion.exception, [error.value for error in aplicacion.exception]
    assert [elemento.value for elemento in aplicacion.title] == [titulo]


@necesita_datos
def test_el_dashboard_publica_sus_cifras() -> None:
    """Las cuatro métricas de encabezado están y ninguna viene vacía."""
    aplicacion = _ejecutar("dashboard")
    assert not aplicacion.error, [error.value for error in aplicacion.error]
    etiquetas = [metrica.label for metrica in aplicacion.metric]
    assert etiquetas == ["Viviendas", "Precio mediano", "Precio promedio", "Precio por pie²"]
    assert all(metrica.value for metrica in aplicacion.metric)


@necesita_datos
def test_el_dashboard_dibuja_las_seis_graficas() -> None:
    """Las seis gráficas se renderizan, que es lo que `AppTest` sí puede comprobar.

    `AppTest` no tiene un atributo `plotly_chart`, así que los elementos se piden por
    su nombre con `get`. Y lo que confirma es que no hubo excepción al construirlas:
    que cada gráfica diga algo cierto no lo puede comprobar ninguna prueba.
    """
    aplicacion = _ejecutar("dashboard")
    assert not aplicacion.exception, [error.value for error in aplicacion.exception]
    assert len(aplicacion.get("plotly_chart")) == 6


@necesita_datos
def test_los_cuatro_filtros_estan_arriba_y_no_en_la_barra_lateral() -> None:
    """Un filtro por barrio y tres rangos, todos en el cuerpo de la página.

    La barra lateral queda vacía a propósito: los filtros recortan todo lo que viene
    debajo, así que estar a la vista es parte de lo que comunican.
    """
    aplicacion = _ejecutar("dashboard")
    assert [control.label for control in aplicacion.multiselect] == ["Barrio"]
    assert [control.label for control in aplicacion.slider] == [
        "Año de venta",
        "Calidad general",
        "Rango de precio (USD)",
    ]
    assert not aplicacion.sidebar.multiselect
    assert not aplicacion.sidebar.slider
    assert not aplicacion.sidebar.toggle


@necesita_datos
def test_filtrar_por_barrio_reduce_el_conteo() -> None:
    """Elegir un solo barrio deja menos viviendas que el conjunto completo."""
    aplicacion = _ejecutar("dashboard")
    todas = _a_numero(aplicacion.metric[0].value)
    aplicacion.multiselect[0].set_value(["NAmes"]).run()
    assert not aplicacion.exception, [error.value for error in aplicacion.exception]
    solo_un_barrio = _a_numero(aplicacion.metric[0].value)
    assert 0 < solo_un_barrio < todas


@necesita_datos
def test_un_filtro_sin_resultados_avisa_y_no_se_rompe() -> None:
    """Un rango de calidad imposible de cumplir da un aviso, no una excepción."""
    aplicacion = _ejecutar("dashboard")
    aplicacion.multiselect[0].set_value(["MeadowV"]).run()
    aplicacion.slider[1].set_value((9, 10)).run()
    assert not aplicacion.exception, [error.value for error in aplicacion.exception]
    assert aplicacion.warning
    assert not aplicacion.get("plotly_chart")


@necesita_datos
def test_el_interruptor_de_atipicos_cambia_el_conteo() -> None:
    """Excluir las dos ventas atípicas baja en 2 el número de viviendas."""
    aplicacion = _ejecutar("dashboard")
    con_todas = aplicacion.metric[0].value
    aplicacion.toggle[0].set_value(True).run()
    sin_las_dos = aplicacion.metric[0].value
    assert _a_numero(con_todas) - _a_numero(sin_las_dos) == 2


# --- La pestaña de predicción -------------------------------------------------------
#
# Estas pruebas **no necesitan que el API esté levantado**, y ejercitan justamente eso:
# que con el servicio caído la vista explique qué hacer en vez de romperse. El camino
# feliz se cubre en `test_api.py` con la respuesta simulada.


def _prediccion_contra(monkeypatch: pytest.MonkeyPatch, vivo: bool) -> AppTest:
    """Ejecuta la vista de predicción fingiendo que el API está vivo o caído.

    Args:
        monkeypatch: El parcheador de pytest.
        vivo: Si el API debe contestar su prueba de vida.

    Returns:
        La vista ya ejecutada.
    """
    import streamlit as st

    from webapp import api

    monkeypatch.setattr(api, "esta_disponible", lambda *_args, **_kwargs: vivo)
    st.cache_data.clear()
    return _ejecutar("prediccion")


def test_prediccion_pide_las_treinta_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    """Veinte listas y diez deslizadores: las 30 que el modelo usa, ni una más."""
    aplicacion = _prediccion_contra(monkeypatch, vivo=True)
    assert not aplicacion.exception, [error.value for error in aplicacion.exception]
    assert len(aplicacion.selectbox) + len(aplicacion.slider) == 30
    assert len(aplicacion.slider) == 10


def test_prediccion_agrupa_los_campos_en_secciones_plegables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Quien llena esto piensa en «cómo es la casa», no en qué columnas hay.

    Son `st.expander`, que traen su propia flecha para plegarse, y arrancan **todas
    abiertas**: plegar tiene que ser una decisión de quien llena el formulario, no una
    sorpresa que le esconda campos cuya existencia no sospecha.
    """
    aplicacion = _prediccion_contra(monkeypatch, vivo=True)
    secciones = [elemento.label for elemento in aplicacion.expander]
    assert secciones == [
        "Ubicación y tipo",
        "Calidad",
        "Áreas",
        "Habitaciones",
        "Garaje",
        "Antigüedad",
        "Exterior",
        "Venta",
    ]
    assert all(elemento.proto.expanded for elemento in aplicacion.expander)


def test_prediccion_tiene_un_unico_boton(monkeypatch: pytest.MonkeyPatch) -> None:
    """Solo «Predecir»: ni reset, ni limpiar, ni nada que el usuario no haya pedido.

    La prueba fija el conteo y no solo la presencia, para que un botón añadido de paso
    aparezca aquí en vez de en la pantalla de quien usa la aplicación.
    """
    aplicacion = _prediccion_contra(monkeypatch, vivo=True)
    assert [boton.label for boton in aplicacion.get("form_submit_button")] == ["Predecir"]
    assert len(aplicacion.button) == 1


def test_sin_api_la_vista_explica_como_levantarlo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El mensaje tiene que ser accionable, no un «error de conexión» a secas."""
    aplicacion = _prediccion_contra(monkeypatch, vivo=False)
    assert not aplicacion.exception, [error.value for error in aplicacion.exception]
    assert aplicacion.error
    mensaje = aplicacion.error[0].value
    assert "no responde" in mensaje
    assert "make servir" in mensaje
    assert "URL_API" in mensaje


def test_sin_api_no_se_dibuja_el_formulario(monkeypatch: pytest.MonkeyPatch) -> None:
    """No tiene sentido llenar treinta campos para descubrir después que no hay servicio."""
    aplicacion = _prediccion_contra(monkeypatch, vivo=False)
    assert not aplicacion.selectbox
    assert not aplicacion.slider


# --- La predicción de varias casas --------------------------------------------------


def _modo_varias(monkeypatch: pytest.MonkeyPatch) -> AppTest:
    """Abre la pestaña de predicción y cambia al modo de varias casas.

    Args:
        monkeypatch: El parcheador de pytest.

    Returns:
        La vista ya en modo matriz.
    """
    aplicacion = _prediccion_contra(monkeypatch, vivo=True)
    aplicacion.get("segmented_control")[0].set_value("Varias casas").run()
    return aplicacion


def test_la_pestania_arranca_en_una_casa(monkeypatch: pytest.MonkeyPatch) -> None:
    """El modo por defecto es el sencillo: estimar una vivienda."""
    aplicacion = _prediccion_contra(monkeypatch, vivo=True)
    assert [control.value for control in aplicacion.get("segmented_control")] == ["Una casa"]


def test_la_matriz_tiene_una_columna_por_casa(monkeypatch: pytest.MonkeyPatch) -> None:
    """Treinta variables por vivienda: 10 continuas y 20 de lista.

    En la matriz lo continuo se pide con casilla numérica y no con deslizador: en una
    columna estrecha un deslizador no se puede ajustar.
    """
    aplicacion = _modo_varias(monkeypatch)
    assert not aplicacion.exception, [error.value for error in aplicacion.exception]
    assert len(aplicacion.number_input) == 10 * 3
    assert len(aplicacion.selectbox) == 20 * 3
    assert not aplicacion.slider


def test_anadir_y_quitar_casas_cambia_la_matriz(monkeypatch: pytest.MonkeyPatch) -> None:
    """Los botones están fuera del formulario, así que surten efecto en el momento."""
    aplicacion = _modo_varias(monkeypatch)
    aplicacion.button(key="anadir_casa").click().run()
    assert len(aplicacion.number_input) == 10 * 4

    aplicacion.button(key="quitar_casa").click().run()
    aplicacion.button(key="quitar_casa").click().run()
    assert len(aplicacion.number_input) == 10 * 2


def test_el_boton_dice_cuantas_casas_va_a_predecir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """«Predecir 3 casas», y en singular cuando queda una."""
    aplicacion = _modo_varias(monkeypatch)
    assert aplicacion.get("form_submit_button")[0].label == "Predecir 3 casas"

    for _ in range(2):
        aplicacion.button(key="quitar_casa").click().run()
    assert aplicacion.get("form_submit_button")[0].label == "Predecir 1 casa"


def test_no_se_puede_bajar_de_una_casa(monkeypatch: pytest.MonkeyPatch) -> None:
    """Un lote vacío no tiene sentido, y el botón se deshabilita en vez de fallar."""
    aplicacion = _modo_varias(monkeypatch)
    for _ in range(2):
        aplicacion.button(key="quitar_casa").click().run()
    assert aplicacion.button(key="quitar_casa").proto.disabled is True
    assert len(aplicacion.number_input) == 10


def test_no_se_puede_pasar_del_maximo_de_pantalla(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El tope es de pantalla, no del servicio: el API admite 500 por petición."""
    aplicacion = _modo_varias(monkeypatch)
    for _ in range(MAXIMO_DE_CASAS):
        boton = aplicacion.button(key="anadir_casa")
        if boton.proto.disabled:
            break
        boton.click().run()
    assert len(aplicacion.number_input) == 10 * MAXIMO_DE_CASAS
    assert aplicacion.button(key="anadir_casa").proto.disabled is True
