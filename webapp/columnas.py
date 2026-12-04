"""Semántica de las columnas del dataset de Ames, para presentarlas al negocio.

El origen de estas listas es el notebook `2.0-dg-limpieza-datos.ipynb` del repositorio
de modelado, donde se decidió qué nulos significan «la casa no tiene eso» y cuáles son
datos que de verdad faltan. **Están copiadas a propósito**: esta webapp no importa el
paquete `house_pricing` para no arrastrar `mlflow` ni el modelo, así que el precio de
esa independencia es mantener las dos copias sincronizadas a mano. Si el notebook 2.0
cambia de criterio, hay que cambiarlo aquí.

La diferencia con el notebook es la etiqueta: allí los nulos estructurales se rellenan
con `"None"` porque van a un codificador ordinal; aquí se rellenan con `"No tiene"`,
que es lo que el negocio debe leer en un gráfico. Estos datos no alimentan al modelo en
ningún momento.
"""

from __future__ import annotations

#: Variable objetivo del dataset.
OBJETIVO = "SalePrice"

#: Identificador de cada vivienda.
ID = "Id"

#: Lo que se muestra donde un nulo significa ausencia de la característica.
ETIQUETA_AUSENCIA = "No tiene"

#: Categóricas donde el nulo es ausencia: no hay callejón, ni sótano, ni chimenea...
NA_ES_AUSENCIA_CATEGORICA = (
    "Alley",
    "BsmtQual",
    "BsmtCond",
    "BsmtExposure",
    "BsmtFinType1",
    "BsmtFinType2",
    "FireplaceQu",
    "GarageType",
    "GarageFinish",
    "GarageQual",
    "GarageCond",
    "PoolQC",
    "Fence",
    "MiscFeature",
    "MasVnrType",
)

#: Numéricas donde el nulo es ausencia y por tanto vale 0 metros, 0 plazas o 0 baños.
NA_ES_AUSENCIA_NUMERICA = (
    "MasVnrArea",
    "BsmtFinSF1",
    "BsmtFinSF2",
    "BsmtUnfSF",
    "TotalBsmtSF",
    "BsmtFullBath",
    "BsmtHalfBath",
    "GarageCars",
    "GarageArea",
)

#: Columnas donde un nulo es un dato que falta de verdad y debe seguir visible como tal.
#: El negocio tiene que ver estos huecos; taparlos con una imputación en un dashboard
#: sería presentar un dato inventado como si fuera medido.
NA_ES_FALTANTE_REAL = (
    "LotFrontage",
    "Electrical",
    "MSZoning",
    "Functional",
    "KitchenQual",
    "Exterior1st",
    "Exterior2nd",
    "SaleType",
    "Utilities",
)

#: Caso aparte: un `GarageYrBlt` nulo significa que no hay garaje, pero no se puede
#: rellenar con 0 (sería el año 0) ni con una etiqueta (es numérica). Se deja nulo y se
#: cruza con `GarageType` cuando hace falta distinguir «sin garaje» de «año desconocido».
ANIO_GARAJE = "GarageYrBlt"

#: Las dos viviendas que el notebook 2.0 identificó como atípicas: más de 4 000 pies
#: cuadrados vendidos muy por debajo de su tamaño (ventas parciales). El dashboard las
#: muestra por defecto —son casas reales— pero `datos.sin_atipicos` permite excluirlas
#: para que una media no quede arrastrada por dos registros.
IDS_ATIPICOS = (524, 1299)

#: Agrupación temática de las columnas que el dashboard usará para organizar las vistas.
#: **Provisional**: la escribió el asistente por analogía con el notebook 1.0, no la
#: validó el equipo de negocio. Confirmarla antes de construir gráficos sobre ella.
GRUPOS_DE_NEGOCIO: dict[str, tuple[str, ...]] = {
    "Precio": (OBJETIVO,),
    "Tamaño": (
        "GrLivArea",
        "TotalBsmtSF",
        "1stFlrSF",
        "2ndFlrSF",
        "LotArea",
        "LotFrontage",
        "TotRmsAbvGrd",
    ),
    "Calidad": ("OverallQual", "OverallCond", "ExterQual", "KitchenQual", "BsmtQual"),
    "Ubicación": ("Neighborhood", "MSZoning", "Condition1", "LotConfig"),
    "Antigüedad": ("YearBuilt", "YearRemodAdd", ANIO_GARAJE),
    "Extras": ("GarageCars", "GarageArea", "Fireplaces", "PoolArea", "Fence", "MiscFeature"),
    "Venta": ("YrSold", "MoSold", "SaleType", "SaleCondition"),
}

#: Barrio de Ames en el que está la vivienda.
BARRIO = "Neighborhood"

#: Área habitable sobre el nivel del suelo, en pies cuadrados. No incluye el sótano.
#: Es la base del KPI de precio por pie cuadrado y la segunda variable más importante
#: del modelo, después de la calidad general.
AREA_HABITABLE = "GrLivArea"

#: Calidad general de materiales y acabados, de 1 a 10. La variable más correlacionada
#: con el precio (0.79).
CALIDAD = "OverallQual"

#: Año y mes en que se cerró la venta.
ANIO_VENTA = "YrSold"
MES_VENTA = "MoSold"

#: Columnas sin las que el dashboard no se puede dibujar. `leer_entrenamiento` las
#: valida al cargar para que un CSV equivocado produzca un mensaje accionable en la
#: vista, y no un `KeyError` en las entrañas de una gráfica.
COLUMNAS_NECESARIAS = (ID, OBJETIVO, AREA_HABITABLE, CALIDAD, BARRIO, ANIO_VENTA, MES_VENTA)

#: Columnas que el CSV guarda como números pero que **no son magnitudes**: son códigos.
#: Se excluyen del gráfico de correlaciones porque correlacionar un código arbitrario
#: con el precio produce una cifra que parece un hallazgo y no significa nada.
#:
#: - `MSSubClass` es un código de tipo de vivienda (20, 30, 60...), no una cantidad.
#: - `MoSold` es el mes, una magnitud cíclica: diciembre (12) no está «once más lejos»
#:   de enero (1), está al lado.
NO_SON_MAGNITUDES = ("MSSubClass", MES_VENTA)

#: Nombre legible de cada columna numérica, para que el negocio no lea `TotRmsAbvGrd`
#: en el eje de un gráfico. Cubre todas las numéricas del dataset: así el gráfico de
#: correlaciones nunca cae en el nombre crudo, sea cual sea el orden que salga.
ETIQUETAS: dict[str, str] = {
    OBJETIVO: "Precio de venta",
    AREA_HABITABLE: "Área habitable",
    CALIDAD: "Calidad general",
    BARRIO: "Barrio",
    ANIO_VENTA: "Año de venta",
    MES_VENTA: "Mes de venta",
    "MSSubClass": "Código de tipo de vivienda",
    "LotFrontage": "Frente del lote",
    "LotArea": "Superficie del lote",
    "OverallCond": "Estado general",
    "YearBuilt": "Año de construcción",
    "YearRemodAdd": "Año de remodelación",
    "MasVnrArea": "Área de revestimiento",
    "BsmtFinSF1": "Sótano terminado (área 1)",
    "BsmtFinSF2": "Sótano terminado (área 2)",
    "BsmtUnfSF": "Sótano sin terminar",
    "TotalBsmtSF": "Área total del sótano",
    "1stFlrSF": "Área de la planta baja",
    "2ndFlrSF": "Área del segundo piso",
    "LowQualFinSF": "Área de acabado bajo",
    "BsmtFullBath": "Baños completos en sótano",
    "BsmtHalfBath": "Medios baños en sótano",
    "FullBath": "Baños completos",
    "HalfBath": "Medios baños",
    "BedroomAbvGr": "Dormitorios",
    "KitchenAbvGr": "Cocinas",
    "TotRmsAbvGrd": "Habitaciones (sin baños)",
    "Fireplaces": "Chimeneas",
    ANIO_GARAJE: "Año del garaje",
    "GarageCars": "Plazas de garaje",
    "GarageArea": "Área del garaje",
    "WoodDeckSF": "Área de terraza de madera",
    "OpenPorchSF": "Área de porche abierto",
    "EnclosedPorch": "Área de porche cerrado",
    "3SsnPorch": "Área de porche de 3 estaciones",
    "ScreenPorch": "Área de porche con mosquitero",
    "PoolArea": "Área de piscina",
    "MiscVal": "Valor de extras",
}


def etiqueta(columna: str) -> str:
    """Devuelve el nombre legible de una columna, o el nombre crudo si no está mapeado.

    Args:
        columna: Nombre de la columna tal como viene en el CSV.

    Returns:
        La etiqueta de `ETIQUETAS`, o `columna` tal cual si no aparece ahí. Se prefiere
        devolver el nombre crudo antes que fallar: un gráfico con una etiqueta fea es
        mejor que un dashboard caído.
    """
    return ETIQUETAS.get(columna, columna)
