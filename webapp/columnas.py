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
