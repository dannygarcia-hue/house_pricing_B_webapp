"""Piezas compartidas por las pruebas.

Las pruebas no tocan el CSV real: ese archivo no está versionado y una suite que
dependa de él no distingue entre código roto y datos no descargados. Se usa un CSV
mínimo escrito en una carpeta temporal.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest


@pytest.fixture
def datos_minimos() -> pd.DataFrame:
    """Tres viviendas con un caso de cada tipo de nulo.

    Lleva las `COLUMNAS_NECESARIAS` del dashboard, porque `leer_entrenamiento` las
    exige: sin ellas no se puede dibujar ni un KPI.

    Returns:
        Un DataFrame con las columnas justas para ejercitar `webapp.datos`.
    """
    return pd.DataFrame(
        {
            "Id": [1, 524, 3],
            "Neighborhood": ["CollgCr", "Edwards", "NAmes"],
            "YrSold": [2008, 2007, 2010],
            "MoSold": [2, 10, 9],
            # La 524 es una de las dos atípicas reales: enorme y vendida barata.
            "GrLivArea": [1710, 4676, 1786],
            "OverallQual": [7, 10, 7],
            # Nulo que significa ausencia: no tiene piscina.
            "PoolQC": [None, None, "Ex"],
            # Nulo que significa ausencia: no tiene sótano, 0 pies cuadrados.
            "TotalBsmtSF": [856.0, None, 920.0],
            # Nulo que falta de verdad: nadie midió el frente del lote.
            "LotFrontage": [65.0, None, 68.0],
            "SalePrice": [208500, 160000, 250000],
        }
    )


@pytest.fixture
def csv_minimo(tmp_path: Path, datos_minimos: pd.DataFrame) -> Path:
    """Escribe `datos_minimos` como CSV y devuelve su ruta.

    Returns:
        La ruta al CSV temporal.
    """
    ruta = tmp_path / "train.csv"
    datos_minimos.to_csv(ruta, index=False)
    return ruta
