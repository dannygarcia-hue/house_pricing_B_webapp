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
    faltantes_reales,
    leer_entrenamiento,
    resumen,
    sin_atipicos,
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
