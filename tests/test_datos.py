"""Pruebas de la carga de datos.

Cubren lo que de verdad puede romperse en silencio: la interpretación de los nulos. Un
fallo ahí no lanza una excepción, solo produce un dashboard que miente.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from webapp.columnas import ETIQUETA_AUSENCIA
from webapp.datos import (
    DatosNoDisponibles,
    Filtros,
    aplicar_filtros,
    correlaciones_con_precio,
    faltantes_reales,
    leer_entrenamiento,
    opciones_de_filtro,
    orden_de_barrios,
    precio_por_calidad,
    precio_por_pie2,
    resumen,
    sin_atipicos,
    tendencia_precio_area,
    ventas_por_mes,
)


def test_ausencia_categorica_se_etiqueta(csv_minimo: Path) -> None:
    """Un `PoolQC` vacío se lee como «No tiene», no como un dato faltante."""
    datos = leer_entrenamiento(csv_minimo)
    assert list(datos["PoolQC"]) == [ETIQUETA_AUSENCIA, ETIQUETA_AUSENCIA, "Ex"]
    assert datos["PoolQC"].isna().sum() == 0


def test_ausencia_numerica_vale_cero(csv_minimo: Path) -> None:
    """Una casa sin sótano tiene 0 pies cuadrados de sótano, no un hueco."""
    datos = leer_entrenamiento(csv_minimo)
    assert datos.loc[1, "TotalBsmtSF"] == 0


def test_faltante_real_sigue_faltando(csv_minimo: Path) -> None:
    """`LotFrontage` no se imputa: el dashboard debe poder mostrar el hueco."""
    datos = leer_entrenamiento(csv_minimo)
    assert datos["LotFrontage"].isna().sum() == 1


def test_tabla_de_faltantes_marca_lo_previsto(csv_minimo: Path) -> None:
    """La tabla de calidad del dato lista `LotFrontage` y la marca como prevista."""
    huecos = faltantes_reales(leer_entrenamiento(csv_minimo))
    assert list(huecos["Columna"]) == ["LotFrontage"]
    assert bool(huecos.loc[0, "Previsto"]) is True


def test_tabla_de_faltantes_delata_una_columna_no_prevista(csv_minimo: Path) -> None:
    """Un hueco en una columna no declarada aparece marcado como no previsto."""
    datos = leer_entrenamiento(csv_minimo)
    datos.loc[0, "Neighborhood"] = None
    huecos = faltantes_reales(datos)
    fila = huecos[huecos["Columna"] == "Neighborhood"]
    assert not fila.empty
    assert bool(fila["Previsto"].iloc[0]) is False


def test_sin_atipicos_quita_solo_los_conocidos(csv_minimo: Path) -> None:
    """La vivienda 524 sale; las otras dos se quedan."""
    datos = sin_atipicos(leer_entrenamiento(csv_minimo))
    assert list(datos["Id"]) == [1, 3]


def test_resumen_calcula_las_cifras_de_encabezado(csv_minimo: Path) -> None:
    """El resumen cuenta filas, barrios, años y el precio mediano."""
    cifras = resumen(leer_entrenamiento(csv_minimo))
    assert cifras.filas == 3
    assert cifras.barrios == 3
    assert cifras.precio_mediano == 208500
    assert (cifras.primer_anio_venta, cifras.ultimo_anio_venta) == (2007, 2010)
    assert cifras.celdas_faltantes == 1


def test_archivo_inexistente_explica_que_hacer(tmp_path: Path) -> None:
    """El error nombra la variable de entorno que hay que ajustar."""
    with pytest.raises(DatosNoDisponibles, match="RUTA_CSV_ENTRENAMIENTO"):
        leer_entrenamiento(tmp_path / "no_existe.csv")


def test_csv_sin_precio_se_rechaza(tmp_path: Path, datos_minimos: pd.DataFrame) -> None:
    """Apuntar la configuración a `test.csv` da un error claro, no un dashboard vacío."""
    ruta = tmp_path / "test.csv"
    datos_minimos.drop(columns=["SalePrice"]).to_csv(ruta, index=False)
    with pytest.raises(DatosNoDisponibles, match="SalePrice"):
        leer_entrenamiento(ruta)


# --- El KPI de precio por pie cuadrado ----------------------------------------------


def test_precio_por_pie2_es_la_mediana_de_los_cocientes(csv_minimo: Path) -> None:
    """La mediana de los cocientes, no el cociente de las sumas.

    Es la diferencia entre describir la vivienda típica y describir el portafolio: el
    cociente de las sumas pondera por tamaño y lo dominan las casas grandes.
    """
    datos = leer_entrenamiento(csv_minimo)
    cocientes = sorted(precio_por_pie2(datos))
    assert cocientes[1] == pytest.approx(208500 / 1710)
    assert resumen(datos).precio_por_pie2 == pytest.approx(208500 / 1710)

    cociente_de_las_sumas = datos["SalePrice"].sum() / datos["GrLivArea"].sum()
    assert resumen(datos).precio_por_pie2 != pytest.approx(cociente_de_las_sumas)


def test_precio_por_pie2_no_divide_entre_cero() -> None:
    """Un área de cero da un hueco, no un infinito que rompería la mediana."""
    datos = pd.DataFrame({"SalePrice": [200000, 300000], "GrLivArea": [0, 1500]})
    cocientes = precio_por_pie2(datos)
    assert cocientes.isna().sum() == 1
    assert cocientes.iloc[1] == pytest.approx(200.0)


# --- Los cuatro filtros -------------------------------------------------------------


def test_filtros_vacios_no_filtran(csv_minimo: Path) -> None:
    """`Filtros()` en su valor por defecto devuelve todo el dato."""
    datos = leer_entrenamiento(csv_minimo)
    assert len(aplicar_filtros(datos, Filtros())) == 3


def test_cada_filtro_recorta_lo_suyo(csv_minimo: Path) -> None:
    """Barrio, año, calidad y precio seleccionan cada uno su dimensión."""
    datos = leer_entrenamiento(csv_minimo)
    assert list(aplicar_filtros(datos, Filtros(barrios=("NAmes",)))["Id"]) == [3]
    assert list(aplicar_filtros(datos, Filtros(anios=(2008, 2010)))["Id"]) == [1, 3]
    assert list(aplicar_filtros(datos, Filtros(calidad=(10, 10)))["Id"]) == [524]
    assert list(aplicar_filtros(datos, Filtros(precio=(200000, 260000)))["Id"]) == [1, 3]


def test_los_filtros_se_combinan_con_y(csv_minimo: Path) -> None:
    """Una vivienda sobrevive solo si cumple los cuatro a la vez."""
    datos = leer_entrenamiento(csv_minimo)
    filtros = Filtros(
        barrios=("CollgCr", "NAmes"), anios=(2008, 2008), calidad=(7, 7), precio=(0, 300000)
    )
    assert list(aplicar_filtros(datos, filtros)["Id"]) == [1]


def test_un_filtro_imposible_devuelve_vacio_sin_romperse(csv_minimo: Path) -> None:
    """Combinar filtros incompatibles da un DataFrame vacío, no una excepción."""
    datos = leer_entrenamiento(csv_minimo)
    vacio = aplicar_filtros(datos, Filtros(barrios=("NAmes",), calidad=(10, 10)))
    assert vacio.empty


def test_los_rangos_de_los_filtros_salen_del_dato(csv_minimo: Path) -> None:
    """Las opciones se calculan, así que un barrio o un año nuevo aparece solo."""
    opciones = opciones_de_filtro(leer_entrenamiento(csv_minimo))
    assert opciones.barrios == ("CollgCr", "Edwards", "NAmes")
    assert opciones.anios == (2007, 2008, 2010)
    assert (opciones.calidad_minima, opciones.calidad_maxima) == (7, 10)
    assert (opciones.precio_minimo, opciones.precio_maximo) == (160000, 250000)


# --- Las agregaciones de las gráficas -----------------------------------------------


def test_los_barrios_se_ordenan_por_precio_mediano(csv_minimo: Path) -> None:
    """De menor a mayor, para que el gráfico de cajas se lea de barato a caro."""
    datos = leer_entrenamiento(csv_minimo)
    assert orden_de_barrios(datos) == ["Edwards", "CollgCr", "NAmes"]


def test_la_tabla_por_calidad_lleva_el_numero_de_ventas(csv_minimo: Path) -> None:
    """Sin el `n`, una caja sobre dos viviendas parece describir un mercado."""
    tabla = precio_por_calidad(leer_entrenamiento(csv_minimo))
    assert list(tabla["Calidad"]) == [7, 10]
    assert list(tabla["Ventas"]) == [2, 1]


def test_las_ventas_se_agrupan_por_mes_real(csv_minimo: Path) -> None:
    """Año y mes se combinan en una fecha, y la serie sale en orden cronológico."""
    serie = ventas_por_mes(leer_entrenamiento(csv_minimo))
    assert list(serie["Mes"]) == [
        pd.Timestamp("2007-10-01"),
        pd.Timestamp("2008-02-01"),
        pd.Timestamp("2010-09-01"),
    ]
    assert list(serie["Ventas"]) == [1, 1, 1]
    assert list(serie["Precio mediano"]) == [160000, 208500, 250000]


def test_la_correlacion_excluye_los_codigos_numericos() -> None:
    """`MSSubClass` y `MoSold` son códigos: su correlación no significa nada.

    Es la trampa más fácil de este dataset. Ambas columnas son enteros, así que
    `corr()` las acepta sin protestar y producen un coeficiente que en un gráfico
    parece un hallazgo.
    """
    datos = pd.DataFrame(
        {
            "Id": [1, 2, 3, 4],
            "MSSubClass": [20, 60, 70, 120],
            "MoSold": [1, 4, 7, 12],
            "GrLivArea": [1000, 1500, 2000, 2500],
            "OverallQual": [5, 6, 7, 8],
            "SalePrice": [100000, 150000, 200000, 260000],
        }
    )
    tabla = correlaciones_con_precio(datos)
    assert "MSSubClass" not in list(tabla["columna"])
    assert "MoSold" not in list(tabla["columna"])
    assert "Id" not in list(tabla["columna"])
    assert set(tabla["columna"]) == {"GrLivArea", "OverallQual"}


def test_la_correlacion_se_ordena_por_valor_absoluto() -> None:
    """Una relación inversa fuerte no queda fuera por tener signo negativo."""
    datos = pd.DataFrame(
        {
            "Id": [1, 2, 3, 4, 5],
            "GrLivArea": [1000, 1100, 1200, 1300, 1400],
            "OverallQual": [5, 5, 6, 6, 7],
            "Ruido": [1, 2, 1, 2, 1],
            "Inversa": [500, 400, 300, 200, 100],
            "SalePrice": [100000, 150000, 200000, 250000, 300000],
        }
    )
    tabla = correlaciones_con_precio(datos, cuantas=2)
    assert list(tabla["columna"]) == ["GrLivArea", "Inversa"]
    assert tabla.loc[1, "Correlación"] == pytest.approx(-1.0)


def test_la_correlacion_dice_cuantas_observaciones_uso() -> None:
    """Una columna con faltantes reales usa menos filas, y la tabla lo muestra."""
    datos = pd.DataFrame(
        {
            "Id": [1, 2, 3, 4],
            "GrLivArea": [1000, 1500, 2000, 2500],
            "OverallQual": [5, 6, 7, 8],
            "LotFrontage": [60.0, 70.0, None, None],
            "SalePrice": [100000, 150000, 200000, 260000],
        }
    )
    tabla = correlaciones_con_precio(datos)
    observaciones = dict(zip(tabla["columna"], tabla["Observaciones"], strict=True))
    assert observaciones["GrLivArea"] == 4
    assert observaciones["LotFrontage"] == 2


def test_la_correlacion_no_se_calcula_con_dos_filas() -> None:
    """Con dos puntos la correlación es siempre 1 o -1: no informa de nada."""
    datos = pd.DataFrame(
        {
            "Id": [1, 2],
            "GrLivArea": [1000, 2000],
            "OverallQual": [5, 8],
            "SalePrice": [100000, 200000],
        }
    )
    assert correlaciones_con_precio(datos).empty


def test_la_tendencia_da_la_pendiente_en_dolares_por_pie() -> None:
    """Sobre una recta exacta, la pendiente recuperada es la de la recta."""
    datos = pd.DataFrame(
        {
            "GrLivArea": [1000, 1500, 2000],
            "SalePrice": [150000, 200000, 250000],
        }
    )
    tendencia = tendencia_precio_area(datos)
    assert tendencia is not None
    pendiente, ordenada = tendencia
    assert pendiente == pytest.approx(100.0)
    assert ordenada == pytest.approx(50000.0)


def test_la_tendencia_no_existe_sin_variacion_en_el_area() -> None:
    """Si todas las casas miden lo mismo, no hay recta que ajustar."""
    datos = pd.DataFrame({"GrLivArea": [1500, 1500, 1500], "SalePrice": [100000, 200000, 300000]})
    assert tendencia_precio_area(datos) is None


def test_un_csv_sin_las_columnas_del_dashboard_se_rechaza(
    tmp_path: Path, datos_minimos: pd.DataFrame
) -> None:
    """Falta `GrLivArea`: mejor un mensaje accionable que un KeyError en una gráfica."""
    ruta = tmp_path / "incompleto.csv"
    datos_minimos.drop(columns=["GrLivArea"]).to_csv(ruta, index=False)
    with pytest.raises(DatosNoDisponibles, match="GrLivArea"):
        leer_entrenamiento(ruta)
