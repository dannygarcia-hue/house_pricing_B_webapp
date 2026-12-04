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
    ANIO_VENTA,
    AREA_HABITABLE,
    BARRIO,
    CALIDAD,
    COLUMNAS_NECESARIAS,
    ETIQUETA_AUSENCIA,
    ID,
    IDS_ATIPICOS,
    MES_VENTA,
    NA_ES_AUSENCIA_CATEGORICA,
    NA_ES_AUSENCIA_NUMERICA,
    NA_ES_FALTANTE_REAL,
    NO_SON_MAGNITUDES,
    OBJETIVO,
    etiqueta,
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
    precio_por_pie2: float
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
        DatosNoDisponibles: Si el archivo no existe, no se puede leer, o le falta
            alguna de `COLUMNAS_NECESARIAS`. El caso típico es haber apuntado la
            configuración a `test.csv`, que no trae el precio.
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

    ausentes = [columna for columna in COLUMNAS_NECESARIAS if columna not in datos.columns]
    if ausentes:
        raise DatosNoDisponibles(
            f"El archivo «{ruta}» no sirve para el dashboard: le faltan las columnas "
            f"{', '.join(ausentes)}. El conjunto de prueba (test.csv) no trae "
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
        precio_por_pie2=float(precio_por_pie2(datos).median()),
        precio_minimo=float(precio.min()),
        precio_maximo=float(precio.max()),
        barrios=int(barrios),
        primer_anio_venta=int(anios.min()),
        ultimo_anio_venta=int(anios.max()),
        celdas_faltantes=int(datos.isna().sum().sum()),
    )


@dataclass(frozen=True)
class Opciones:
    """Lo que el dato permite elegir en cada filtro.

    Se calcula del DataFrame y no se declara a mano: si el CSV cambia y aparece un
    barrio nuevo o un año de venta más, los controles lo recogen sin tocar código.
    """

    barrios: tuple[str, ...]
    anios: tuple[int, ...]
    calidad_minima: int
    calidad_maxima: int
    precio_minimo: int
    precio_maximo: int


@dataclass(frozen=True)
class Filtros:
    """Selección activa del usuario en la barra lateral.

    Cada campo en su valor por defecto significa «no filtrar por esto». Así una vista
    puede construir el objeto por partes sin tener que conocer los rangos del dato.
    """

    barrios: tuple[str, ...] = ()
    anios: tuple[int, int] | None = None
    calidad: tuple[int, int] | None = None
    precio: tuple[float, float] | None = None


def precio_por_pie2(datos: pd.DataFrame) -> pd.Series:
    """Precio por pie cuadrado de área habitable, vivienda por vivienda.

    Se usa `GrLivArea` (área habitable sobre el nivel del suelo) y no el área total con
    sótano, porque un sótano terminado y uno sin terminar valen muy distinto y sumarlos
    mezcla dos cosas en una sola cifra.

    El KPI del dashboard es la **mediana de estos cocientes**, no el cociente de las
    sumas: la mediana describe la vivienda típica, mientras que dividir la suma de
    precios entre la suma de áreas pondera por tamaño y deja que las casas grandes
    dominen el resultado.

    Args:
        datos: DataFrame con las columnas de precio y área habitable.

    Returns:
        Una serie con el precio por pie cuadrado de cada fila. Las filas con área cero
        o nula quedan nulas en vez de infinitas.
    """
    area = datos[AREA_HABITABLE].replace(0, pd.NA)
    return datos[OBJETIVO] / area


def opciones_de_filtro(datos: pd.DataFrame) -> Opciones:
    """Calcula los valores que puede tomar cada filtro, a partir del dato real.

    Args:
        datos: DataFrame ya normalizado.

    Returns:
        Las opciones con las que construir los controles de la barra lateral.
    """
    precio = datos[OBJETIVO]
    return Opciones(
        barrios=tuple(sorted(datos[BARRIO].dropna().unique())),
        anios=tuple(sorted(int(anio) for anio in datos[ANIO_VENTA].dropna().unique())),
        calidad_minima=int(datos[CALIDAD].min()),
        calidad_maxima=int(datos[CALIDAD].max()),
        precio_minimo=int(precio.min()),
        precio_maximo=int(precio.max()),
    )


def aplicar_filtros(datos: pd.DataFrame, filtros: Filtros) -> pd.DataFrame:
    """Aplica la selección de la barra lateral a los datos.

    Los cuatro filtros se combinan con «y»: una vivienda sobrevive solo si cumple
    todos. Un filtro en su valor por defecto no interviene.

    Es una función pura a propósito: es lo que permite probar que el filtrado es
    correcto sin levantar Streamlit, y que los KPIs y las seis gráficas se dibujen
    todos sobre exactamente la misma rebanada del dato.

    Args:
        datos: DataFrame ya normalizado.
        filtros: Selección activa.

    Returns:
        El subconjunto de filas que cumple todos los filtros. Puede quedar vacío, y es
        responsabilidad de la vista avisarlo en vez de dibujar gráficas sin datos.
    """
    seleccion = datos
    if filtros.barrios:
        seleccion = seleccion[seleccion[BARRIO].isin(filtros.barrios)]
    if filtros.anios is not None:
        desde, hasta = filtros.anios
        seleccion = seleccion[seleccion[ANIO_VENTA].between(desde, hasta)]
    if filtros.calidad is not None:
        desde, hasta = filtros.calidad
        seleccion = seleccion[seleccion[CALIDAD].between(desde, hasta)]
    if filtros.precio is not None:
        desde, hasta = filtros.precio
        seleccion = seleccion[seleccion[OBJETIVO].between(desde, hasta)]
    return seleccion


def orden_de_barrios(datos: pd.DataFrame) -> list[str]:
    """Barrios ordenados de menor a mayor precio mediano.

    El orden lo fija el dato filtrado, no una lista fija: así el gráfico de cajas
    siempre se lee de abajo hacia arriba como «del barrio más barato al más caro» sea
    cual sea la rebanada que el usuario esté mirando.

    Args:
        datos: DataFrame ya filtrado.

    Returns:
        Los nombres de barrio en orden ascendente de precio mediano.
    """
    medianas = datos.groupby(BARRIO, observed=True)[OBJETIVO].median().sort_values()
    return [str(barrio) for barrio in medianas.index]


def precio_por_barrio(datos: pd.DataFrame) -> pd.DataFrame:
    """Tabla de precios por barrio: la versión legible del gráfico de cajas.

    Existe porque un diagrama de caja comunica la forma pero no deja leer una cifra
    exacta sin pasar el cursor por encima, y un valor al que solo se llega por hover es
    un valor inaccesible.

    Args:
        datos: DataFrame ya filtrado.

    Returns:
        Una fila por barrio, ordenada de mayor a menor precio mediano, con el número de
        ventas y los cuartiles.
    """
    agrupado = datos.groupby(BARRIO, observed=True)[OBJETIVO]
    tabla = pd.DataFrame(
        {
            "Barrio": agrupado.median().index,
            "Ventas": agrupado.size().to_numpy(),
            "Precio mínimo": agrupado.min().to_numpy(),
            "Precio mediano": agrupado.median().to_numpy(),
            "Precio máximo": agrupado.max().to_numpy(),
        }
    )
    return tabla.sort_values("Precio mediano", ascending=False).reset_index(drop=True)


def precio_por_calidad(datos: pd.DataFrame) -> pd.DataFrame:
    """Tabla de precios por nivel de calidad general, con el número de ventas.

    El número de ventas es la columna importante: en el dataset completo los niveles 1
    y 2 tienen 2 y 3 viviendas. Una caja dibujada sobre dos observaciones no describe
    nada, y el negocio tiene que poder ver que es así.

    Args:
        datos: DataFrame ya filtrado.

    Returns:
        Una fila por nivel de calidad presente, en orden ascendente.
    """
    agrupado = datos.groupby(CALIDAD, observed=True)[OBJETIVO]
    return pd.DataFrame(
        {
            "Calidad": agrupado.median().index,
            "Ventas": agrupado.size().to_numpy(),
            "Precio mediano": agrupado.median().to_numpy(),
            "Precio promedio": agrupado.mean().round(0).to_numpy(),
        }
    ).reset_index(drop=True)


def ventas_por_mes(datos: pd.DataFrame) -> pd.DataFrame:
    """Volumen de ventas y precio mediano por mes de cierre.

    `YrSold` y `MoSold` se combinan en una fecha real (el día 1 de cada mes) para que
    el eje temporal tenga escala de tiempo y no sea una lista de etiquetas: así un mes
    sin ventas se ve como un hueco y no desaparece del gráfico.

    Args:
        datos: DataFrame ya filtrado.

    Returns:
        Una fila por mes con ventas, ordenada cronológicamente, con el número de ventas
        y el precio mediano de ese mes.
    """
    fechas = pd.to_datetime(
        {
            "year": datos[ANIO_VENTA],
            "month": datos[MES_VENTA],
            "day": 1,
        }
    )
    agrupado = datos[OBJETIVO].groupby(fechas)
    return (
        pd.DataFrame(
            {
                "Mes": agrupado.median().index,
                "Ventas": agrupado.size().to_numpy(),
                "Precio mediano": agrupado.median().to_numpy(),
            }
        )
        .sort_values("Mes")
        .reset_index(drop=True)
    )


def correlaciones_con_precio(datos: pd.DataFrame, cuantas: int = 15) -> pd.DataFrame:
    """Las variables numéricas más relacionadas con el precio, por correlación de Pearson.

    Se ordenan por **valor absoluto** para que una relación inversa fuerte no quede
    fuera por tener signo negativo, pero se muestra el valor con su signo.

    Quedan fuera `Id` y las columnas de `NO_SON_MAGNITUDES`: son códigos guardados como
    números, y su correlación con el precio es una cifra sin significado que en un
    gráfico parecería un hallazgo.

    Cada correlación se calcula sobre las filas donde la columna tiene valor, así que
    las que tienen faltantes reales (`LotFrontage`, `GarageYrBlt`) usan menos
    observaciones que el resto. La columna `Observaciones` lo deja a la vista en vez de
    esconderlo.

    Args:
        datos: DataFrame ya filtrado.
        cuantas: Cuántas variables devolver.

    Returns:
        Una fila por variable, de mayor a menor correlación absoluta, con el nombre
        legible, el coeficiente y las observaciones usadas. Vacío si no hay suficientes
        filas para correlacionar.
    """
    descartables = {ID, OBJETIVO, *NO_SON_MAGNITUDES}
    numericas = [
        columna for columna in datos.select_dtypes("number").columns if columna not in descartables
    ]
    if len(datos) < 3 or not numericas:
        return pd.DataFrame(
            {"Variable": [], "Correlación": [], "Observaciones": [], "columna": []}
        )

    coeficientes = datos[[*numericas, OBJETIVO]].corr(numeric_only=True)[OBJETIVO]
    coeficientes = coeficientes.drop(OBJETIVO).dropna()
    orden = coeficientes.abs().sort_values(ascending=False).index[:cuantas]
    coeficientes = coeficientes.reindex(orden)
    observaciones = [int(datos[[columna, OBJETIVO]].dropna().shape[0]) for columna in orden]
    return pd.DataFrame(
        {
            "Variable": [etiqueta(str(columna)) for columna in orden],
            "Correlación": coeficientes.round(3).to_numpy(),
            "Observaciones": observaciones,
            "columna": [str(columna) for columna in orden],
        }
    )


def tendencia_precio_area(datos: pd.DataFrame) -> tuple[float, float] | None:
    """Recta de mínimos cuadrados del precio sobre el área habitable.

    Se calcula a mano con la covarianza y la varianza que ya da pandas, en vez de
    añadir `statsmodels` al entorno solo para dibujar una línea. La recta sirve para
    leer cuánto del precio explica el tamaño, y para que las dos ventas atípicas se
    vean cayendo por debajo de ella en vez de tener que creerlo.

    Args:
        datos: DataFrame ya filtrado.

    Returns:
        La pendiente (dólares por pie cuadrado) y la ordenada al origen, o `None` si no
        hay datos suficientes o el área no varía (en ese caso la recta no existe).
    """
    validos = datos[[AREA_HABITABLE, OBJETIVO]].dropna()
    if len(validos) < 3:
        return None
    area = validos[AREA_HABITABLE]
    varianza = float(area.var())
    if varianza == 0:
        return None
    pendiente = float(area.cov(validos[OBJETIVO])) / varianza
    ordenada = float(validos[OBJETIVO].mean()) - pendiente * float(area.mean())
    return pendiente, ordenada
