"""Carga de los datos de entrenamiento para el dashboard.

Separa a propósito la lectura pura de la lectura memorizada:

- `leer_entrenamiento` no sabe nada de Streamlit y es la que se prueba.
- `obtener_entrenamiento` la envuelve en `st.cache_data`, porque Streamlit vuelve a
  ejecutar el script entero en cada interacción y leer el CSV en cada clic sería
  absurdo.

La webapp **no copia ni modifica** el CSV del proyecto de modelado: lo lee y normaliza
en memoria. `data/raw` es inmutable.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import streamlit as st

from webapp.columnas import (
    ANIO_GARAJE,
    ETIQUETA_AUSENCIA,
    ID,
    IDS_ATIPICOS,
    NA_ES_AUSENCIA_CATEGORICA,
    NA_ES_AUSENCIA_NUMERICA,
    NA_ES_FALTANTE_REAL,
    OBJETIVO,
)


class DatosNoDisponibles(RuntimeError):
    """El CSV de entrenamiento no se pudo leer o no es el archivo esperado.

    Existe para que la vista muestre un mensaje accionable en vez de un traceback: el
    caso más probable no es un error de código, sino que el CSV no está descargado en
    esta máquina.
    """


@dataclass(frozen=True)
class Resumen:
    """Cifras de encabezado del dashboard."""

    filas: int
    columnas: int
    precio_mediano: float
    precio_medio: float
    precio_minimo: float
    precio_maximo: float
    barrios: int
    primer_anio_venta: int
    ultimo_anio_venta: int
    celdas_faltantes: int


def _normalizar_ausencias(datos: pd.DataFrame) -> pd.DataFrame:
    """Convierte los nulos que significan ausencia, y deja intactos los que faltan.

    Es la decisión central de este módulo. En Ames, la mayoría de los nulos no son
    datos perdidos: `PoolQC` vacío significa que la casa no tiene piscina. Contarlos
    como «faltantes» le diría al negocio que el 99 % del dato de piscina está roto,
    cuando en realidad el 99 % de las casas no tiene piscina.

    Los nulos de `NA_ES_FALTANTE_REAL` y de `ANIO_GARAJE` se dejan como están: esos sí
    son huecos, y el dashboard debe mostrarlos.

    Args:
        datos: DataFrame recién leído del CSV.

    Returns:
        Una copia con las ausencias etiquetadas o puestas a cero.
    """
    normalizados = datos.copy()
    for columna in NA_ES_AUSENCIA_CATEGORICA:
        if columna in normalizados.columns:
            normalizados[columna] = normalizados[columna].fillna(ETIQUETA_AUSENCIA)
    for columna in NA_ES_AUSENCIA_NUMERICA:
        if columna in normalizados.columns:
            normalizados[columna] = normalizados[columna].fillna(0)
    return normalizados


def leer_entrenamiento(ruta: Path) -> pd.DataFrame:
    """Lee el CSV de entrenamiento y normaliza las ausencias.

    Args:
        ruta: Ruta al CSV (por defecto, el `train.csv` del repositorio de modelado).

    Returns:
        Los datos listos para presentar, con las ausencias ya interpretadas.

    Raises:
        DatosNoDisponibles: Si el archivo no existe, no se puede leer, o no tiene las
            columnas `Id` y `SalePrice` —el caso típico es haber apuntado la
            configuración a `test.csv`, que no trae el precio—.
    """
    if not ruta.exists():
        raise DatosNoDisponibles(
            f"No se encontró el CSV de entrenamiento en «{ruta}». Ese archivo no se "
            "versiona: se descarga de Kaggle al proyecto de modelado. Ajusta "
            "RUTA_CSV_ENTRENAMIENTO en el archivo .env si está en otro sitio."
        )
    try:
        datos = pd.read_csv(ruta)
    except (OSError, UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise DatosNoDisponibles(f"El archivo «{ruta}» no se pudo leer como CSV: {exc}") from exc

    ausentes = [columna for columna in (ID, OBJETIVO) if columna not in datos.columns]
    if ausentes:
        raise DatosNoDisponibles(
            f"El archivo «{ruta}» no parece ser el conjunto de entrenamiento: le faltan "
            f"las columnas {', '.join(ausentes)}. El de prueba (test.csv) no trae "
            f"{OBJETIVO}."
        )
    return _normalizar_ausencias(datos)


def obtener_entrenamiento(ruta: Path) -> pd.DataFrame:
    """Devuelve los datos de entrenamiento, memorizados mientras el CSV no cambie.

    La marca de tiempo del archivo entra en la clave de la caché: si alguien reemplaza
    el CSV, la siguiente ejecución lo vuelve a leer en vez de servir datos viejos.

    `st.cache_data` entrega una copia en cada llamada, así que una vista puede filtrar
    el DataFrame sin contaminar al resto de la aplicación.

    Args:
        ruta: Ruta al CSV de entrenamiento.

    Returns:
        Los datos listos para presentar.

    Raises:
        DatosNoDisponibles: Igual que `leer_entrenamiento`.
    """
    marca_de_tiempo = ruta.stat().st_mtime if ruta.exists() else 0.0
    return _entrenamiento_memorizado(str(ruta), marca_de_tiempo)


@st.cache_data(show_spinner="Cargando los datos de entrenamiento…")
def _entrenamiento_memorizado(ruta: str, marca_de_tiempo: float) -> pd.DataFrame:
    """Envoltura memorizada de `leer_entrenamiento`.

    Args:
        ruta: Ruta al CSV, como texto para que la clave de la caché sea estable.
        marca_de_tiempo: `st_mtime` del archivo; solo participa en la clave.

    Returns:
        Los datos leídos y normalizados.
    """
    del marca_de_tiempo  # solo forma parte de la clave de la caché
    return leer_entrenamiento(Path(ruta))


def sin_atipicos(datos: pd.DataFrame) -> pd.DataFrame:
    """Devuelve los datos sin las dos viviendas atípicas conocidas.

    No se aplica por defecto: son casas reales y ocultarlas sin decirlo sería maquillar
    el dato. Se ofrece como interruptor para que el negocio vea el efecto que tienen
    sobre una media.

    Args:
        datos: DataFrame con la columna `Id`.

    Returns:
        El DataFrame sin las filas de `IDS_ATIPICOS`.
    """
    return datos[~datos[ID].isin(IDS_ATIPICOS)]


def faltantes_reales(datos: pd.DataFrame) -> pd.DataFrame:
    """Tabla de huecos verdaderos, ya descontadas las ausencias con significado.

    Se calcula sobre lo que de verdad quedó nulo, no sobre la lista declarada en
    `columnas.py`: así una columna que empiece a faltar sin estar prevista aparece en
    la tabla marcada como no esperada, en vez de pasar inadvertida.

    Args:
        datos: DataFrame ya normalizado por `leer_entrenamiento`.

    Returns:
        Un DataFrame con una fila por columna que tenga nulos, con el conteo, el
        porcentaje sobre el total de filas y si el hueco estaba previsto. Vacío si no
        queda ninguno.
    """
    conteo = datos.isna().sum()
    conteo = conteo[conteo > 0].sort_values(ascending=False)
    previstas = set(NA_ES_FALTANTE_REAL) | {ANIO_GARAJE}
    return pd.DataFrame(
        {
            "Columna": conteo.index,
            "Faltantes": conteo.to_numpy(),
            "% del total": (conteo.to_numpy() / len(datos) * 100).round(1),
            "Previsto": [columna in previstas for columna in conteo.index],
        }
    )


def resumen(datos: pd.DataFrame) -> Resumen:
    """Calcula las cifras de encabezado del dashboard.

    Args:
        datos: DataFrame ya normalizado por `leer_entrenamiento`.

    Returns:
        El resumen de las ventas contenidas en los datos.
    """
    precio = datos[OBJETIVO]
    anios = datos["YrSold"] if "YrSold" in datos.columns else pd.Series([0])
    barrios = datos["Neighborhood"].nunique() if "Neighborhood" in datos.columns else 0
    return Resumen(
        filas=len(datos),
        columnas=datos.shape[1],
        precio_mediano=float(precio.median()),
        precio_medio=float(precio.mean()),
        precio_minimo=float(precio.min()),
        precio_maximo=float(precio.max()),
        barrios=int(barrios),
        primer_anio_venta=int(anios.min()),
        ultimo_anio_venta=int(anios.max()),
        celdas_faltantes=int(datos.isna().sum().sum()),
    )
