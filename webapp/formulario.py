"""Las 30 variables que el formulario de predicción pide, y las 49 que rellena solo.

El API exige las **79 columnas crudas** de Ames en cada petición, pero el modelo usa
solo 30: el pipeline (`validar_entrada`) descarta el resto antes de predecir. Así que
pedirle al usuario las 79 sería pedirle 49 datos que no cambian el resultado.

Este módulo resuelve esa diferencia: define las 30 que se preguntan y guarda un valor
típico para las otras 49, de modo que `construir_fila` arme la fila completa que el
contrato pide.

**Las 49 rellenadas no llegan al modelo.** Es importante entenderlo antes de juzgar el
atajo: no es que se inventen datos que empujen la estimación en alguna dirección, es
que se rellena un formulario que el pipeline va a tirar a la basura. Lo que sí llega al
modelo son las 30 que el usuario responde.

De dónde salen estas listas
---------------------------

Las 30 están copiadas de `data/processed/features_seleccionadas.yaml` del repositorio
de modelado, igual que las listas de nulos de `columnas.py` están copiadas del notebook
2.0. **Es el precio de la independencia del §5.1 de CLAUDE.md**: esta webapp no importa
el paquete `house_pricing`. El API tampoco las expone (`/version` da el nombre y el
alias del modelo, no su firma), así que no hay forma de pedirlas en caliente. Si se
promueve un champion ajustado con otras features, hay que cambiar este archivo a mano.

Los valores típicos se calcularon del `train.csv` real el 2026-12-03: mediana para las
numéricas y moda para las categóricas. Están escritos aquí y no se calculan al vuelo a
propósito, por el mismo motivo que el API escribe sus 79 columnas en vez de leerlas del
CSV: la pestaña de predicción tiene que funcionar en una máquina donde el CSV no esté
descargado, y dentro de un contenedor que no tenga al repositorio vecino al lado.

La moda se calculó **contando la ausencia como una categoría más**, que es lo que
cambia cinco columnas respecto de una moda ingenua. En Ames 1 369 de 1 460 casas no
tienen callejón, 1 453 no tienen piscina, 1 406 no tienen un cobertizo: la moda de los
valores no nulos diría que la casa típica tiene callejón, piscina, cerca y cobertizo.
La casa típica no tiene ninguna de las cuatro, y el API acepta nulos.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

#: Etiqueta de la opción que representa la ausencia de algo. Se manda como `null`.
SIN_DATO = "No tiene"


@dataclass(frozen=True)
class Campo:
    """Una de las 30 variables que el formulario pregunta.

    Attributes:
        nombre: El nombre exacto de la columna en el contrato del API.
        etiqueta: Lo que lee el usuario. En español y sin jerga del dataset.
        ayuda: Una línea de contexto para el signo de interrogación del control.
        opciones: Para las categóricas y discretas, los pares `(valor, leyenda)` en el
            orden en que deben aparecer. El valor es lo que viaja al API; `None`
            significa ausencia y viaja como `null`. Vacío para las continuas.
        minimo, maximo, paso: Para las continuas, los límites del deslizador.
        por_defecto: El valor con el que arranca el control.
        sufijo: Unidad que se muestra junto al número en un deslizador.
    """

    nombre: str
    etiqueta: str
    ayuda: str = ""
    opciones: tuple[tuple[Any, str], ...] = ()
    minimo: int = 0
    maximo: int = 0
    paso: int = 1
    por_defecto: Any = None
    sufijo: str = ""

    @property
    def es_continua(self) -> bool:
        """Si el campo se pide con un deslizador en vez de una lista.

        Returns:
            `True` cuando no tiene opciones enumeradas.
        """
        return not self.opciones


def _calidad(nombre: str, etiqueta: str, ayuda: str, con_ausencia: str = "") -> Campo:
    """Declara una escala de calidad de Ames (Ex, Gd, TA, Fa, Po).

    Solo se ofrecen los niveles que **aparecen en el entrenamiento**. Ofrecer uno que
    el modelo nunca vio obligaría al codificador a tratarlo como desconocido, y la
    estimación saldría de una combinación que nadie ajustó.

    Args:
        nombre: Nombre de la columna.
        etiqueta: Lo que lee el usuario.
        ayuda: Línea de contexto.
        con_ausencia: Si se pasa, se añade esa leyenda como opción que manda `null`.

    Returns:
        El campo con sus opciones.
    """
    niveles = [
        ("Ex", "Ex · Excelente"),
        ("Gd", "Gd · Buena"),
        ("TA", "TA · Promedio"),
        ("Fa", "Fa · Regular"),
    ]
    if nombre == "FireplaceQu":
        niveles.append(("Po", "Po · Mala"))
    if con_ausencia:
        niveles.append((None, con_ausencia))
    return Campo(
        nombre=nombre,
        etiqueta=etiqueta,
        ayuda=ayuda,
        opciones=tuple(niveles),
        por_defecto="TA",
    )


# --- Ubicación y tipo ---------------------------------------------------------------

#: Los 25 barrios de Ames. El código es el que viaja al API; el nombre es el real del
#: barrio, que es un nombre propio y por tanto no se traduce.
BARRIOS = (
    ("Blmngtn", "Blmngtn · Bloomington Heights"),
    ("Blueste", "Blueste · Bluestem"),
    ("BrDale", "BrDale · Briardale"),
    ("BrkSide", "BrkSide · Brookside"),
    ("ClearCr", "ClearCr · Clear Creek"),
    ("CollgCr", "CollgCr · College Creek"),
    ("Crawfor", "Crawfor · Crawford"),
    ("Edwards", "Edwards · Edwards"),
    ("Gilbert", "Gilbert · Gilbert"),
    ("IDOTRR", "IDOTRR · Iowa DOT y ferrocarril"),
    ("MeadowV", "MeadowV · Meadow Village"),
    ("Mitchel", "Mitchel · Mitchell"),
    ("NAmes", "NAmes · North Ames"),
    ("NPkVill", "NPkVill · Northpark Villa"),
    ("NWAmes", "NWAmes · Northwest Ames"),
    ("NoRidge", "NoRidge · Northridge"),
    ("NridgHt", "NridgHt · Northridge Heights"),
    ("OldTown", "OldTown · Casco antiguo"),
    ("SWISU", "SWISU · Sur y oeste de la universidad"),
    ("Sawyer", "Sawyer · Sawyer"),
    ("SawyerW", "SawyerW · Sawyer West"),
    ("Somerst", "Somerst · Somerset"),
    ("StoneBr", "StoneBr · Stone Brook"),
    ("Timber", "Timber · Timberland"),
    ("Veenker", "Veenker · Veenker"),
)

#: Revestimientos exteriores. `Exterior1st` y `Exterior2nd` **no comparten ortografía**
#: en el CSV de Ames: lo que en la primera es `BrkComm`, en la segunda es `Brk Cmn`, y
#: lo mismo pasa con `CemntBd`/`CmentBd` y `WdShing`/`Wd Shng`. No es un error de
#: transcripción, es como viene el dataset, y mandar la ortografía de una columna en la
#: otra produciría una categoría que el modelo nunca vio. Por eso hay dos listas.
EXTERIOR_PRIMERO = (
    ("VinylSd", "VinylSd · Vinilo"),
    ("HdBoard", "HdBoard · Tablero duro"),
    ("MetalSd", "MetalSd · Lámina metálica"),
    ("Wd Sdng", "Wd Sdng · Tablilla de madera"),
    ("Plywood", "Plywood · Contrachapado"),
    ("CemntBd", "CemntBd · Fibrocemento"),
    ("BrkFace", "BrkFace · Cara de ladrillo"),
    ("WdShing", "WdShing · Teja de madera"),
    ("Stucco", "Stucco · Estuco"),
    ("AsbShng", "AsbShng · Teja de asbesto"),
    ("Stone", "Stone · Piedra"),
    ("BrkComm", "BrkComm · Ladrillo común"),
    ("ImStucc", "ImStucc · Estuco imitación"),
    ("CBlock", "CBlock · Bloque de concreto"),
    ("AsphShn", "AsphShn · Teja asfáltica"),
)

EXTERIOR_SEGUNDO = (
    ("VinylSd", "VinylSd · Vinilo"),
    ("HdBoard", "HdBoard · Tablero duro"),
    ("MetalSd", "MetalSd · Lámina metálica"),
    ("Wd Sdng", "Wd Sdng · Tablilla de madera"),
    ("Plywood", "Plywood · Contrachapado"),
    ("CmentBd", "CmentBd · Fibrocemento"),
    ("Wd Shng", "Wd Shng · Teja de madera"),
    ("BrkFace", "BrkFace · Cara de ladrillo"),
    ("Stucco", "Stucco · Estuco"),
    ("AsbShng", "AsbShng · Teja de asbesto"),
    ("Brk Cmn", "Brk Cmn · Ladrillo común"),
    ("ImStucc", "ImStucc · Estuco imitación"),
    ("Stone", "Stone · Piedra"),
    ("AsphShn", "AsphShn · Teja asfáltica"),
    ("CBlock", "CBlock · Bloque de concreto"),
    ("Other", "Other · Otro"),
)

#: Las ocho secciones del formulario, en el orden en que se presentan. Agrupan las 30
#: variables por el tipo de pregunta que responden, no por el tipo de dato que son:
#: quien llena esto piensa en «cómo es la casa», no en «qué columnas son categóricas».
SECCIONES: dict[str, tuple[Campo, ...]] = {
    "Ubicación y tipo": (
        Campo(
            nombre="Neighborhood",
            etiqueta="Barrio",
            ayuda="Dónde está la vivienda dentro de Ames. Es la variable de ubicación "
            "que más mueve el precio.",
            opciones=BARRIOS,
            por_defecto="NAmes",
        ),
        Campo(
            nombre="MSZoning",
            etiqueta="Zonificación",
            ayuda="Clasificación urbanística general del terreno.",
            opciones=(
                ("RL", "RL · Residencial de baja densidad"),
                ("RM", "RM · Residencial de densidad media"),
                ("FV", "FV · Residencial Floating Village"),
                ("RH", "RH · Residencial de alta densidad"),
                ("C (all)", "C (all) · Comercial"),
            ),
            por_defecto="RL",
        ),
        Campo(
            nombre="HouseStyle",
            etiqueta="Estilo de la vivienda",
            ayuda="Cuántas plantas tiene y si el nivel superior está terminado.",
            opciones=(
                ("1Story", "1Story · Una planta"),
                ("2Story", "2Story · Dos plantas"),
                ("1.5Fin", "1.5Fin · Planta y media, nivel superior terminado"),
                ("1.5Unf", "1.5Unf · Planta y media, nivel superior sin terminar"),
                ("2.5Fin", "2.5Fin · Dos plantas y media, terminado"),
                ("2.5Unf", "2.5Unf · Dos plantas y media, sin terminar"),
                ("SFoyer", "SFoyer · Vestíbulo a desnivel"),
                ("SLvl", "SLvl · Niveles escalonados"),
            ),
            por_defecto="1Story",
        ),
        Campo(
            nombre="Foundation",
            etiqueta="Cimentación",
            ayuda="De qué está hecha la base de la casa.",
            opciones=(
                ("PConc", "PConc · Concreto vertido"),
                ("CBlock", "CBlock · Bloque de concreto"),
                ("BrkTil", "BrkTil · Ladrillo y teja"),
                ("Slab", "Slab · Losa"),
                ("Stone", "Stone · Piedra"),
                ("Wood", "Wood · Madera"),
            ),
            por_defecto="PConc",
        ),
    ),
    "Calidad": (
        Campo(
            nombre="OverallQual",
            etiqueta="Calidad general",
            ayuda="Calidad de materiales y acabados del conjunto. Es la variable más "
            "relacionada con el precio de todo el dataset.",
            opciones=(
                (10, "10 · Excepcional"),
                (9, "9 · Excelente"),
                (8, "8 · Muy buena"),
                (7, "7 · Buena"),
                (6, "6 · Sobre el promedio"),
                (5, "5 · Promedio"),
                (4, "4 · Bajo el promedio"),
                (3, "3 · Regular"),
                (2, "2 · Mala"),
                (1, "1 · Muy mala"),
            ),
            por_defecto=6,
        ),
        _calidad("ExterQual", "Calidad del exterior", "Estado del material que recubre la casa."),
        _calidad("KitchenQual", "Calidad de la cocina", "Acabados y equipamiento de la cocina."),
        _calidad(
            "BsmtQual",
            "Calidad del sótano",
            "En Ames esta escala mide la altura del sótano: excelente son más de 2.5 m, "
            "promedio entre 2.0 y 2.3 m.",
            con_ausencia=f"{SIN_DATO} sótano",
        ),
    ),
    "Áreas": (
        Campo(
            nombre="GrLivArea",
            etiqueta="Área habitable",
            ayuda="Superficie sobre el nivel del suelo. No incluye el sótano.",
            minimo=334,
            maximo=5642,
            paso=10,
            por_defecto=1464,
            sufijo="pies²",
        ),
        Campo(
            nombre="1stFlrSF",
            etiqueta="Área de la planta baja",
            minimo=334,
            maximo=4692,
            paso=10,
            por_defecto=1087,
            sufijo="pies²",
        ),
        Campo(
            nombre="TotalBsmtSF",
            etiqueta="Área total del sótano",
            ayuda="Cero si la casa no tiene sótano.",
            minimo=0,
            maximo=6110,
            paso=10,
            por_defecto=991,
            sufijo="pies²",
        ),
        Campo(
            nombre="BsmtFinSF1",
            etiqueta="Área terminada del sótano",
            ayuda="La parte del sótano que está habilitada para vivir.",
            minimo=0,
            maximo=5644,
            paso=10,
            por_defecto=383,
            sufijo="pies²",
        ),
        Campo(
            nombre="LotFrontage",
            etiqueta="Frente del lote",
            ayuda="Pies lineales de calle que colindan con la propiedad.",
            minimo=21,
            maximo=313,
            paso=1,
            por_defecto=69,
            sufijo="pies",
        ),
        Campo(
            nombre="MasVnrArea",
            etiqueta="Área de revestimiento",
            ayuda="Superficie cubierta de mampostería decorativa. Cero si no tiene.",
            minimo=0,
            maximo=1600,
            paso=10,
            por_defecto=0,
            sufijo="pies²",
        ),
    ),
    "Habitaciones": (
        Campo(
            nombre="TotRmsAbvGrd",
            etiqueta="Habitaciones",
            ayuda="Sobre el nivel del suelo, sin contar los baños.",
            opciones=tuple(
                (n, f"{n} · {n} habitaciones") for n in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14)
            ),
            por_defecto=6,
        ),
        Campo(
            nombre="FullBath",
            etiqueta="Baños completos",
            ayuda="Sobre el nivel del suelo.",
            opciones=(
                (0, "0 · Ninguno"),
                (1, "1 · Un baño"),
                (2, "2 · Dos baños"),
                (3, "3 · Tres baños"),
            ),
            por_defecto=2,
        ),
        Campo(
            nombre="Fireplaces",
            etiqueta="Chimeneas",
            opciones=(
                (0, "0 · Ninguna"),
                (1, "1 · Una chimenea"),
                (2, "2 · Dos chimeneas"),
                (3, "3 · Tres chimeneas"),
            ),
            por_defecto=1,
        ),
        _calidad(
            "FireplaceQu",
            "Calidad de la chimenea",
            "Se ignora si la casa no tiene chimeneas.",
            con_ausencia=f"{SIN_DATO} chimenea",
        ),
    ),
    "Garaje": (
        Campo(
            nombre="GarageType",
            etiqueta="Tipo de garaje",
            ayuda="Dónde está el garaje respecto de la casa.",
            opciones=(
                ("Attchd", "Attchd · Adosado a la casa"),
                ("Detchd", "Detchd · Separado de la casa"),
                ("BuiltIn", "BuiltIn · Integrado en la casa"),
                ("Basment", "Basment · En el sótano"),
                ("CarPort", "CarPort · Cochera techada"),
                ("2Types", "2Types · Más de un tipo"),
                (None, f"{SIN_DATO} garaje"),
            ),
            por_defecto="Attchd",
        ),
        Campo(
            nombre="GarageCars",
            etiqueta="Capacidad del garaje",
            opciones=(
                (0, "0 · Sin garaje"),
                (1, "1 · Un auto"),
                (2, "2 · Dos autos"),
                (3, "3 · Tres autos"),
                (4, "4 · Cuatro autos"),
            ),
            por_defecto=2,
        ),
        Campo(
            nombre="GarageFinish",
            etiqueta="Acabado del garaje",
            opciones=(
                ("Fin", "Fin · Terminado"),
                ("RFn", "RFn · Parcialmente terminado"),
                ("Unf", "Unf · Sin terminar"),
                (None, f"{SIN_DATO} garaje"),
            ),
            por_defecto="Unf",
        ),
        Campo(
            nombre="GarageArea",
            etiqueta="Área del garaje",
            minimo=0,
            maximo=1418,
            paso=10,
            por_defecto=480,
            sufijo="pies²",
        ),
        Campo(
            nombre="GarageYrBlt",
            etiqueta="Año del garaje",
            ayuda="Se ignora si la casa no tiene garaje.",
            minimo=1900,
            maximo=2010,
            paso=1,
            por_defecto=1980,
            sufijo="",
        ),
    ),
    "Antigüedad": (
        Campo(
            nombre="YearBuilt",
            etiqueta="Año de construcción",
            minimo=1872,
            maximo=2010,
            paso=1,
            por_defecto=1973,
        ),
        Campo(
            nombre="YearRemodAdd",
            etiqueta="Año de remodelación",
            ayuda="Igual al de construcción si nunca se remodeló.",
            minimo=1950,
            maximo=2010,
            paso=1,
            por_defecto=1994,
        ),
    ),
    "Exterior": (
        Campo(
            nombre="Exterior1st",
            etiqueta="Revestimiento principal",
            opciones=EXTERIOR_PRIMERO,
            por_defecto="VinylSd",
        ),
        Campo(
            nombre="Exterior2nd",
            etiqueta="Revestimiento secundario",
            ayuda="El mismo que el principal si la casa tiene un solo material.",
            opciones=EXTERIOR_SEGUNDO,
            por_defecto="VinylSd",
        ),
        Campo(
            nombre="MasVnrType",
            etiqueta="Tipo de revestimiento decorativo",
            opciones=(
                ("BrkFace", "BrkFace · Cara de ladrillo"),
                ("Stone", "Stone · Piedra"),
                ("BrkCmn", "BrkCmn · Ladrillo común"),
                (None, SIN_DATO),
            ),
            por_defecto=None,
        ),
    ),
    "Venta": (
        Campo(
            nombre="SaleType",
            etiqueta="Tipo de venta",
            opciones=(
                ("WD", "WD · Escritura de garantía convencional"),
                ("New", "New · Casa recién construida y vendida"),
                ("COD", "COD · Escritura de funcionario judicial"),
                ("CWD", "CWD · Escritura de garantía al contado"),
                ("Con", "Con · Contrato con 15 % de enganche"),
                ("ConLD", "ConLD · Contrato con enganche bajo"),
                ("ConLI", "ConLI · Contrato con interés bajo"),
                ("ConLw", "ConLw · Contrato con enganche e interés bajos"),
                ("Oth", "Oth · Otro"),
            ),
            por_defecto="WD",
        ),
        Campo(
            nombre="SaleCondition",
            etiqueta="Condición de la venta",
            opciones=(
                ("Normal", "Normal · Venta normal"),
                ("Partial", "Partial · Casa sin terminar al tasarse"),
                ("Abnorml", "Abnorml · Venta anormal, traspaso o ejecución"),
                ("Family", "Family · Venta entre familiares"),
                ("Alloca", "Alloca · Dos propiedades ligadas"),
                ("AdjLand", "AdjLand · Compra de terreno colindante"),
            ),
            por_defecto="Normal",
        ),
    ),
}

#: Las 30 en una sola secuencia, para recorrerlas sin pasar por las secciones.
CAMPOS: tuple[Campo, ...] = tuple(campo for campos in SECCIONES.values() for campo in campos)

#: Las otras 49 columnas del contrato, con su valor típico en el entrenamiento.
#: Mediana para las numéricas, moda para las categóricas, contando la ausencia como una
#: categoría más (ver la cabecera del módulo). **Ninguna llega al modelo.**
VALORES_TIPICOS: dict[str, Any] = {
    "MSSubClass": 50.0,
    "LotArea": 9478.5,
    "Street": "Pave",
    "Alley": None,
    "LotShape": "Reg",
    "LandContour": "Lvl",
    "Utilities": "AllPub",
    "LotConfig": "Inside",
    "LandSlope": "Gtl",
    "Condition1": "Norm",
    "Condition2": "Norm",
    "BldgType": "1Fam",
    "OverallCond": 5.0,
    "RoofStyle": "Gable",
    "RoofMatl": "CompShg",
    "ExterCond": "TA",
    "BsmtCond": "TA",
    "BsmtExposure": "No",
    "BsmtFinType1": "Unf",
    "BsmtFinType2": "Unf",
    "BsmtFinSF2": 0.0,
    "BsmtUnfSF": 477.5,
    "Heating": "GasA",
    "HeatingQC": "Ex",
    "CentralAir": "Y",
    "Electrical": "SBrkr",
    "2ndFlrSF": 0.0,
    "LowQualFinSF": 0.0,
    "BsmtFullBath": 0.0,
    "BsmtHalfBath": 0.0,
    "HalfBath": 0.0,
    "BedroomAbvGr": 3.0,
    "KitchenAbvGr": 1.0,
    "Functional": "Typ",
    "GarageQual": "TA",
    "GarageCond": "TA",
    "PavedDrive": "Y",
    "WoodDeckSF": 0.0,
    "OpenPorchSF": 25.0,
    "EnclosedPorch": 0.0,
    "3SsnPorch": 0.0,
    "ScreenPorch": 0.0,
    "PoolArea": 0.0,
    "PoolQC": None,
    "Fence": None,
    "MiscFeature": None,
    "MiscVal": 0.0,
    "MoSold": 6.0,
    "YrSold": 2008.0,
}

#: Cuántas columnas tiene que llevar la petición, según el contrato del API.
COLUMNAS_DEL_CONTRATO = 79

#: Cuántas viviendas caben en la matriz del modo de varias casas sin que las columnas
#: queden ilegibles. **Es un tope de pantalla, no del servicio**: el API admite 500
#: filas por petición, así que nunca se acerca a su límite y no hace falta trocear el
#: lote.
#:
#: Vive aquí y no en la vista porque es un hecho del formulario, y porque un módulo
#: plano se puede importar desde una prueba; importar la vista ejecutaría su script.
MAXIMO_DE_CASAS = 10

#: Con cuántas viviendas arranca la matriz.
CASAS_INICIALES = 3


def coherencia(fila: dict[str, Any]) -> dict[str, Any]:
    """Arregla las combinaciones que no pueden existir en una casa de verdad.

    Un formulario con controles independientes deja construir cosas imposibles: una
    casa sin garaje cuyo garaje se construyó en 1980, o una casa sin chimeneas con una
    chimenea de calidad excelente. **Esto no es cosmética**: `GarageYrBlt`,
    `GarageFinish`, `GarageArea`, `GarageCars`, `BsmtQual`, `BsmtFinSF1` y
    `FireplaceQu` son de las 30 que el modelo sí usa, así que una contradicción ahí
    mueve la estimación hacia una combinación que no existe en los datos con los que se
    entrenó.

    Las reglas son deducciones, no criterio: lo que no existe no tiene año, ni
    superficie, ni acabado, ni calidad.

    **Solo toca columnas que ya estaban en la fila.** Una función que añadiera claves
    al corregir sería una trampa para quien la llame con un subconjunto: devolvería un
    diccionario con campos que nadie puso.

    Args:
        fila: Las respuestas del usuario, con los nombres de columna del contrato.

    Returns:
        Una copia con las contradicciones resueltas.
    """
    coherente = dict(fila)

    def ausente(columna: str) -> bool:
        """Si esa columna está presente en la fila y vale «nada»."""
        return columna in coherente and not coherente[columna]

    def anular(columna: str, valor: Any) -> None:
        """Fija el valor solo si la columna ya estaba: no se inventan claves."""
        if columna in coherente:
            coherente[columna] = valor

    if "GarageType" in coherente and coherente["GarageType"] is None:
        anular("GarageYrBlt", None)
        anular("GarageFinish", None)
        anular("GarageCars", 0)
        anular("GarageArea", 0)

    if ausente("Fireplaces"):
        anular("FireplaceQu", None)

    if "MasVnrType" in coherente and coherente["MasVnrType"] is None:
        anular("MasVnrArea", 0)

    if ausente("TotalBsmtSF"):
        anular("BsmtQual", None)
        anular("BsmtFinSF1", 0)

    return coherente


def construir_fila(respuestas: dict[str, Any]) -> dict[str, Any]:
    """Arma la fila de 79 columnas que el API exige, a partir de las 30 respondidas.

    Args:
        respuestas: Lo que el usuario contestó, con los nombres de columna del
            contrato como claves.

    Returns:
        La fila completa, con las 49 columnas restantes en su valor típico y las
        contradicciones ya resueltas por `coherencia`.

    Raises:
        ValueError: Si faltan respuestas o sobran claves que el contrato no conoce. Es
            un error de programación, no del usuario, y vale más que explote aquí que
            recibir un 422 del API sin saber por qué.
    """
    esperadas = {campo.nombre for campo in CAMPOS}
    recibidas = set(respuestas)
    if recibidas != esperadas:
        faltan = sorted(esperadas - recibidas)
        sobran = sorted(recibidas - esperadas)
        raise ValueError(
            f"Las respuestas no cuadran con el formulario. Faltan: {faltan or 'ninguna'}. "
            f"Sobran: {sobran or 'ninguna'}."
        )

    fila: dict[str, Any] = dict(VALORES_TIPICOS)
    fila.update(respuestas)
    return coherencia(fila)


def valores_por_defecto() -> dict[str, Any]:
    """Las 30 respuestas con las que arranca el formulario.

    Returns:
        Un diccionario listo para `construir_fila`, que describe una vivienda corriente
        de Ames.
    """
    return {campo.nombre: campo.por_defecto for campo in CAMPOS}
