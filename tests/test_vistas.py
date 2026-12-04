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
    assert etiquetas == ["Viviendas", "Precio mediano", "Barrios", "Años de venta"]
    assert all(metrica.value for metrica in aplicacion.metric)


@necesita_datos
def test_el_interruptor_de_atipicos_cambia_el_conteo() -> None:
    """Excluir las dos ventas atípicas baja en 2 el número de viviendas."""
    aplicacion = _ejecutar("dashboard")
    con_todas = aplicacion.metric[0].value
    aplicacion.sidebar.toggle[0].set_value(True).run()
    sin_las_dos = aplicacion.metric[0].value
    assert _a_numero(con_todas) - _a_numero(sin_las_dos) == 2
