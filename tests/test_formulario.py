"""Pruebas del formulario de predicción.

Lo que de verdad puede romperse aquí es silencioso: una fila que no cuadra con el
contrato produce un 422 que el usuario lee como «el servicio rechazó los datos», y una
combinación incoherente produce una estimación que nadie detecta porque sale un número
perfectamente plausible.
"""

from __future__ import annotations

import pytest

from webapp.formulario import (
    CAMPOS,
    COLUMNAS_DEL_CONTRATO,
    SECCIONES,
    VALORES_TIPICOS,
    coherencia,
    construir_fila,
    valores_por_defecto,
)

#: Las columnas donde la mayoría de las casas de Ames no tienen nada, y donde por tanto
#: el valor típico es la ausencia.
AUSENCIAS_TIPICAS = ("Alley", "PoolQC", "Fence", "MiscFeature")


def test_el_formulario_pide_las_treinta_del_modelo() -> None:
    """Ni una más ni una menos: las que el modelo usa."""
    assert len(CAMPOS) == 30
    assert len({campo.nombre for campo in CAMPOS}) == 30


def test_las_secciones_cubren_todos_los_campos() -> None:
    """Ningún campo se queda fuera de una sección y por tanto sin dibujarse."""
    de_secciones = [campo for campos in SECCIONES.values() for campo in campos]
    assert de_secciones == list(CAMPOS)
    assert len(SECCIONES) == 8


def test_la_fila_armada_cumple_el_contrato() -> None:
    """79 columnas: 30 respondidas más 49 rellenadas."""
    fila = construir_fila(valores_por_defecto())
    assert len(fila) == COLUMNAS_DEL_CONTRATO
    assert len(VALORES_TIPICOS) == COLUMNAS_DEL_CONTRATO - len(CAMPOS)


def test_las_respuestas_pisan_a_los_valores_tipicos() -> None:
    """Lo que contesta el usuario manda sobre el relleno."""
    respuestas = valores_por_defecto()
    respuestas["GrLivArea"] = 3000
    respuestas["Neighborhood"] = "StoneBr"
    fila = construir_fila(respuestas)
    assert fila["GrLivArea"] == 3000
    assert fila["Neighborhood"] == "StoneBr"
    # Y una rellenada sigue en su sitio.
    assert fila["Heating"] == "GasA"


def test_el_valor_tipico_de_lo_que_casi_nadie_tiene_es_la_ausencia() -> None:
    """La moda ingenua describiría una casa con callejón, piscina, cerca y cobertizo.

    En Ames 1 369 de 1 460 casas no tienen callejón y 1 453 no tienen piscina. La moda
    de los valores no nulos diría lo contrario, y el API acepta nulos.
    """
    for columna in AUSENCIAS_TIPICAS:
        assert VALORES_TIPICOS[columna] is None, columna


def test_los_dos_revestimientos_no_comparten_ortografia() -> None:
    """`Exterior1st` escribe `BrkComm` donde `Exterior2nd` escribe `Brk Cmn`.

    Es como viene el dataset de Ames, no un error de transcripción. Mandar la
    ortografía de una columna en la otra produciría una categoría que el modelo nunca
    vio, y la estimación saldría de una combinación que nadie ajustó.
    """
    por_nombre = {campo.nombre: campo for campo in CAMPOS}
    primero = {valor for valor, _ in por_nombre["Exterior1st"].opciones}
    segundo = {valor for valor, _ in por_nombre["Exterior2nd"].opciones}
    assert "BrkComm" in primero and "BrkComm" not in segundo
    assert "Brk Cmn" in segundo and "Brk Cmn" not in primero
    assert "CemntBd" in primero and "CmentBd" in segundo


def test_un_formulario_incompleto_explota_aqui_y_no_en_el_api() -> None:
    """Vale más un error con nombre que un 422 que el usuario no puede interpretar."""
    respuestas = valores_por_defecto()
    del respuestas["GrLivArea"]
    with pytest.raises(ValueError, match="GrLivArea"):
        construir_fila(respuestas)


def test_una_clave_que_el_contrato_no_conoce_tambien_explota() -> None:
    """Un nombre mal escrito se detecta al armar la fila, no en el servidor."""
    respuestas = valores_por_defecto()
    respuestas["GrLivAreaa"] = 1500
    with pytest.raises(ValueError, match="GrLivAreaa"):
        construir_fila(respuestas)


# --- Coherencia: lo que no existe no tiene medidas ----------------------------------


def test_sin_garaje_no_hay_anio_acabado_ni_superficie() -> None:
    """`GarageYrBlt` y `GarageFinish` son de las 30 que el modelo usa.

    Mandar «no tiene garaje» junto a «el garaje se construyó en 1980» mueve la
    estimación hacia una combinación que no existe en los datos de entrenamiento.
    """
    fila = coherencia(
        {
            "GarageType": None,
            "GarageYrBlt": 1980,
            "GarageFinish": "Unf",
            "GarageCars": 2,
            "GarageArea": 480,
        }
    )
    assert fila["GarageYrBlt"] is None
    assert fila["GarageFinish"] is None
    assert fila["GarageCars"] == 0
    assert fila["GarageArea"] == 0


def test_con_garaje_no_se_toca_nada() -> None:
    """La regla solo actúa cuando hay una contradicción."""
    original = {
        "GarageType": "Attchd",
        "GarageYrBlt": 1980,
        "GarageFinish": "Unf",
        "GarageCars": 2,
        "GarageArea": 480,
    }
    assert coherencia(original) == original


def test_sin_chimeneas_no_hay_calidad_de_chimenea() -> None:
    """Cero chimeneas y una chimenea excelente no pueden ser la misma casa."""
    assert coherencia({"Fireplaces": 0, "FireplaceQu": "Ex"})["FireplaceQu"] is None
    assert coherencia({"Fireplaces": 2, "FireplaceQu": "Ex"})["FireplaceQu"] == "Ex"


def test_sin_revestimiento_el_area_es_cero() -> None:
    """No se puede tener 200 pies cuadrados de un material que no está."""
    assert coherencia({"MasVnrType": None, "MasVnrArea": 200})["MasVnrArea"] == 0


def test_sin_sotano_no_hay_calidad_ni_area_terminada() -> None:
    """`BsmtQual` mide la altura del sótano: sin sótano no hay altura que medir."""
    fila = coherencia({"TotalBsmtSF": 0, "BsmtQual": "Gd", "BsmtFinSF1": 300})
    assert fila["BsmtQual"] is None
    assert fila["BsmtFinSF1"] == 0


def test_la_coherencia_no_modifica_lo_que_recibe() -> None:
    """Devuelve una copia: quien llama conserva lo que el usuario contestó."""
    original = {"GarageType": None, "GarageYrBlt": 1980}
    copia = dict(original)
    coherencia(original)
    assert original == copia


# --- Los controles ------------------------------------------------------------------


def test_cada_campo_arranca_en_un_valor_que_puede_tomar() -> None:
    """Un valor por defecto fuera de las opciones rompería el control al dibujarse."""
    for campo in CAMPOS:
        if campo.es_continua:
            assert campo.minimo <= campo.por_defecto <= campo.maximo, campo.nombre
        else:
            assert campo.por_defecto in [valor for valor, _ in campo.opciones], campo.nombre


def test_las_leyendas_estan_en_espaniol_y_llevan_el_codigo() -> None:
    """«5 · Promedio», no «5»: el código viaja al API y la leyenda la lee la persona."""
    por_nombre = {campo.nombre: campo for campo in CAMPOS}
    leyendas = dict(por_nombre["OverallQual"].opciones)
    assert leyendas[5] == "5 · Promedio"
    assert leyendas[10] == "10 · Excepcional"
    assert dict(por_nombre["ExterQual"].opciones)["TA"] == "TA · Promedio"


def test_ninguna_leyenda_queda_vacia() -> None:
    """Una opción sin texto sería una fila en blanco en el desplegable."""
    for campo in CAMPOS:
        for valor, leyenda in campo.opciones:
            assert leyenda.strip(), f"{campo.nombre} -> {valor!r}"
