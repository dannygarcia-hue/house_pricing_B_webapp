"""Pruebas del cliente del API de predicciones.

**No tocan el API de verdad.** Una suite que dependiera de que `house_pricing_api` esté
levantado no distinguiría entre código roto y servicio apagado, igual que las pruebas
del dashboard no dependen de que el CSV esté descargado.

Lo que se prueba es lo que de verdad decide la experiencia: que cada forma de fallar
produzca una excepción distinta, porque ante cada una el usuario puede hacer algo
distinto. Si el servicio está caído hay que levantarlo; si rechaza la fila hay que
corregir el formulario; si revienta por dentro no hay nada que el usuario pueda hacer.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest
import requests

from webapp import api

URL = "http://localhost:8000"


class _Respuesta:
    """Una respuesta HTTP de mentira, con lo justo que el cliente consulta."""

    def __init__(self, codigo: int, cuerpo: Any = None, texto: str = "") -> None:
        self.status_code = codigo
        self._cuerpo = cuerpo
        self.text = texto

    def json(self) -> Any:
        """Devuelve el cuerpo, o falla como lo haría `requests` ante algo que no es JSON.

        Returns:
            El cuerpo que se le dio al construirla.

        Raises:
            ValueError: Si se construyó sin cuerpo.
        """
        if self._cuerpo is None:
            raise ValueError("no es JSON")
        return self._cuerpo


def _responder(monkeypatch: pytest.MonkeyPatch, respuesta: Any) -> dict[str, Any]:
    """Sustituye `requests.post` por algo que devuelve lo que se le diga.

    Args:
        monkeypatch: El parcheador de pytest.
        respuesta: Lo que debe devolver, o una excepción que debe lanzar.

    Returns:
        Un diccionario que se llena con los argumentos de la llamada, para poder
        comprobar qué se mandó.
    """
    capturado: dict[str, Any] = {}

    def falso_post(url: str, **kwargs: Any) -> Any:
        capturado["url"] = url
        capturado.update(kwargs)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta

    monkeypatch.setattr(api.requests, "post", falso_post)
    return capturado


CUERPO_BUENO = {
    "uuid": "6f1d4b2e-0000-4000-8000-000000000001",
    "Id": None,
    "SalePrice": 163759.9,
    "timestamp": "2026-12-04T05:41:34Z",
}


def test_una_prediccion_correcta_se_lee_entera(monkeypatch: pytest.MonkeyPatch) -> None:
    """Precio, identificador y momento salen de la respuesta del API."""
    _responder(monkeypatch, _Respuesta(200, CUERPO_BUENO))
    resultado = api.predecir_una({"GrLivArea": 1464}, URL)
    assert resultado.precio == pytest.approx(163759.9)
    assert resultado.uuid == CUERPO_BUENO["uuid"]
    assert resultado.momento == datetime(2026, 12, 4, 5, 41, 34, tzinfo=UTC)


def test_la_fila_viaja_tal_cual_a_la_ruta_del_contrato(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El cliente no reordena ni recorta: manda lo que le dan, donde toca."""
    capturado = _responder(monkeypatch, _Respuesta(200, CUERPO_BUENO))
    fila = {"GrLivArea": 1464, "Alley": None}
    api.predecir_una(fila, "http://localhost:8000/")
    assert capturado["url"] == "http://localhost:8000/api/v1/predict_one_row"
    assert capturado["json"] == fila


def test_sin_servicio_detras_se_distingue_del_resto(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Conexión rechazada: hay que levantar el API, y el mensaje lo dice."""
    _responder(monkeypatch, requests.ConnectionError("conexión rechazada"))
    with pytest.raises(api.ApiNoDisponible, match="No se pudo contactar"):
        api.predecir_una({}, URL)


def test_una_espera_agotada_tambien_es_servicio_no_disponible(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El mensaje nombra los segundos esperados, para que se sepa cuánto se aguantó."""
    _responder(monkeypatch, requests.Timeout())
    with pytest.raises(api.ApiNoDisponible, match="30 segundos"):
        api.predecir_una({}, URL)


def test_un_422_es_culpa_de_la_fila_y_no_del_servicio(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Se distingue porque aquí sí hay algo que el usuario puede corregir."""
    _responder(monkeypatch, _Respuesta(422, {"detail": "falta la columna GrLivArea"}))
    with pytest.raises(api.FilaRechazada, match="GrLivArea"):
        api.predecir_una({}, URL)


def test_un_500_es_un_fallo_del_servicio(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ante esto el usuario no puede hacer nada, y el mensaje no debe sugerir que sí."""
    _responder(monkeypatch, _Respuesta(500, {"mensaje": "el modelo no cargó"}))
    with pytest.raises(api.ApiFallo, match="500"):
        api.predecir_una({}, URL)


def test_una_respuesta_incompleta_no_pasa_por_buena(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sin `SalePrice` no hay predicción, por mucho que el código sea 200."""
    _responder(monkeypatch, _Respuesta(200, {"uuid": "x"}))
    with pytest.raises(api.ApiFallo, match="forma esperada"):
        api.predecir_una({}, URL)


def test_un_cuerpo_que_no_es_json_no_revienta_sin_explicar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Un 200 con HTML dentro suele ser un proxy delante del API."""
    _responder(monkeypatch, _Respuesta(200, None, texto="<html>502</html>"))
    with pytest.raises(api.ApiFallo, match="no es JSON"):
        api.predecir_una({}, URL)


def test_un_timestamp_ilegible_se_denuncia(monkeypatch: pytest.MonkeyPatch) -> None:
    """Antes que mostrar una fecha inventada, se falla diciendo qué llegó."""
    _responder(monkeypatch, _Respuesta(200, {**CUERPO_BUENO, "timestamp": "ayer"}))
    with pytest.raises(api.ApiFallo, match="ilegible"):
        api.predecir_una({}, URL)


def test_un_timestamp_sin_zona_se_asume_utc(monkeypatch: pytest.MonkeyPatch) -> None:
    """Es lo que promete el contrato; inventarse la zona local desplazaría la hora."""
    _responder(monkeypatch, _Respuesta(200, {**CUERPO_BUENO, "timestamp": "2026-12-04T05:41:34"}))
    assert api.predecir_una({}, URL).momento.tzinfo == UTC


# --- Presentación de la fecha -------------------------------------------------------


def test_la_fecha_se_muestra_en_el_formato_pedido() -> None:
    """`dd/mm/aaaa - HH:MM:SS`."""
    momento = datetime(2026, 12, 4, 5, 41, 34, tzinfo=UTC)
    texto, zona = api.momento_legible(momento)
    assert texto == "04/12/2026 - 05:41:34"
    assert zona == "UTC"


def test_la_fecha_se_convierte_a_la_hora_de_quien_mira() -> None:
    """Guatemala es UTC-6, y el navegador lo informa como +360 minutos.

    Mostrar UTC a alguien que está en Guatemala le enseña una hora seis horas por
    delante de su reloj, en un recibo que sirve justamente para decir cuándo se pidió.
    """
    momento = datetime(2026, 12, 4, 5, 41, 34, tzinfo=UTC)
    texto, zona = api.momento_legible(momento, desfase_minutos=360)
    assert texto == "03/12/2026 - 23:41:34"
    assert zona == "hora local"


def test_la_conversion_cruza_bien_el_cambio_de_dia() -> None:
    """Un desfase negativo adelanta la hora, y puede saltar al día siguiente."""
    momento = datetime(2026, 12, 4, 22, 0, 0, tzinfo=UTC)
    texto, _ = api.momento_legible(momento, desfase_minutos=-240)
    assert texto == "05/12/2026 - 02:00:00"


def test_una_fecha_que_ya_venia_con_otra_zona_se_normaliza() -> None:
    """El cliente no asume que el API siempre mande UTC con sufijo Z."""
    momento = datetime(2026, 12, 4, 0, 41, 34, tzinfo=timezone(timedelta(hours=-5)))
    texto, zona = api.momento_legible(momento)
    assert texto == "04/12/2026 - 05:41:34"
    assert zona == "UTC"


# --- La comprobación de vida --------------------------------------------------------


def test_el_api_vivo_se_reconoce(monkeypatch: pytest.MonkeyPatch) -> None:
    """Un 200 en `/health` basta."""
    monkeypatch.setattr(api.requests, "get", lambda url, **_: _Respuesta(200, {"estado": "ok"}))
    assert api.esta_disponible(URL) is True


def test_el_api_caido_no_lanza_al_comprobarlo(monkeypatch: pytest.MonkeyPatch) -> None:
    """Esta comprobación se hace al dibujar la página: no puede tumbar la vista."""

    def explota(url: str, **_: Any) -> None:
        raise requests.ConnectionError("conexión rechazada")

    monkeypatch.setattr(api.requests, "get", explota)
    assert api.esta_disponible(URL) is False


# --- Predicción de varias viviendas -------------------------------------------------


CUERPO_LOTE = {
    "uuid": "9a2c7f10-0000-4000-8000-000000000002",
    "resultados": [
        {"indice": 0, "Id": None, "SalePrice": 163759.9, "motivo": None},
        {"indice": 1, "Id": None, "SalePrice": None, "motivo": "no_positiva"},
        {"indice": 2, "Id": None, "SalePrice": 235390.07, "motivo": None},
    ],
    "resumen": {
        "recibidas": 3,
        "coherentes": 2,
        "incoherentes": 1,
        "motivos": {"no_positiva": 1},
    },
    "timestamp": "2026-12-04T06:11:17Z",
}


def test_el_lote_se_lee_entero(monkeypatch: pytest.MonkeyPatch) -> None:
    """Un resultado por vivienda, en el orden en que se mandaron, más el recuento."""
    _responder(monkeypatch, _Respuesta(200, CUERPO_LOTE))
    lote = api.predecir_varias([{}, {}, {}], URL)
    assert lote.uuid == CUERPO_LOTE["uuid"]
    assert (lote.recibidas, lote.coherentes, lote.incoherentes) == (3, 2, 1)
    assert lote.motivos == {"no_positiva": 1}
    assert [fila.indice for fila in lote.resultados] == [0, 1, 2]


def test_el_cuerpo_del_lote_va_envuelto_en_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    """El contrato pide un objeto con la clave `rows`, no un arreglo pelado."""
    capturado = _responder(monkeypatch, _Respuesta(200, CUERPO_LOTE))
    filas = [{"GrLivArea": 1464}, {"GrLivArea": 2000}]
    api.predecir_varias(filas, URL)
    assert capturado["url"] == "http://localhost:8000/api/v1/predict_multiple_rows"
    assert capturado["json"] == {"rows": filas}


def test_una_fila_sin_precio_no_se_convierte_en_cero(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Un precio nulo tiene que seguir siendo nulo.

    El API lo deja vacío a propósito para que un cliente descuidado no pueda sumarlo
    por accidente; rellenarlo con un cero aquí desharía esa precaución.
    """
    _responder(monkeypatch, _Respuesta(200, CUERPO_LOTE))
    fallida = api.predecir_varias([{}, {}, {}], URL).resultados[1]
    assert fallida.precio is None
    assert fallida.tiene_precio is False


def test_el_motivo_se_explica_en_vez_de_mostrar_su_codigo() -> None:
    """El negocio no tiene por qué saber qué significa «no_finita»."""
    fila = api.ResultadoDeFila(indice=0, precio=None, motivo="no_positiva")
    assert fila.motivo_legible == "el modelo devolvió un precio de cero o negativo"


def test_varios_motivos_a_la_vez_se_explican_todos() -> None:
    """El API los separa por comas cuando falla más de una comprobación."""
    fila = api.ResultadoDeFila(indice=0, precio=None, motivo="nula, fuera_de_rango")
    assert "no devolvió ningún valor" in fila.motivo_legible
    assert "fuera del rango razonable" in fila.motivo_legible


def test_un_motivo_desconocido_se_muestra_tal_cual() -> None:
    """Si el API añade una comprobación nueva, se enseña su código en vez de ocultarla."""
    fila = api.ResultadoDeFila(indice=0, precio=None, motivo="comprobacion_nueva")
    assert fila.motivo_legible == "comprobacion_nueva"


def test_una_fila_con_precio_no_tiene_motivo() -> None:
    """Son mutuamente excluyentes, y el texto vacío es lo que la tabla debe mostrar."""
    fila = api.ResultadoDeFila(indice=0, precio=163759.9, motivo=None)
    assert fila.tiene_precio is True
    assert fila.motivo_legible == ""


# --- Qué casa y qué campo hicieron fallar el lote -----------------------------------


def test_el_rechazo_identifica_la_casa_y_la_columna() -> None:
    """El API numera las filas desde 0; el usuario cuenta las casas desde 1."""
    rechazo = api.interpretar_rechazo(
        "La entrada no cumple el contrato: rows.1.GrLivArea: Field required"
    )
    assert rechazo.casa == 2
    assert rechazo.columna == "GrLivArea"
    assert rechazo.problema == "Field required"


def test_el_rechazo_de_la_primera_casa_es_la_casa_uno() -> None:
    """El desplazamiento se aplica también en el borde."""
    assert api.interpretar_rechazo("rows.0.OverallQual: Field required").casa == 1


def test_un_rechazo_con_otra_forma_no_se_traga_el_mensaje() -> None:
    """Vale más enseñar el texto crudo del API que no enseñar nada."""
    rechazo = api.interpretar_rechazo("algo que no sigue el patrón")
    assert rechazo.casa is None
    assert rechazo.columna is None
    assert rechazo.problema == "algo que no sigue el patrón"


def test_el_detalle_del_error_conserva_la_parte_accionable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El mensaje del API es genérico; el detalle es el que dice qué falló.

    Quedarse solo con el mensaje perdía la única parte que el usuario puede usar.
    """
    _responder(
        monkeypatch,
        _Respuesta(
            422,
            {
                "codigo": "entrada_invalida",
                "mensaje": "La entrada no cumple el contrato",
                "detalle": "rows.1.GrLivArea: Field required",
            },
        ),
    )
    with pytest.raises(api.FilaRechazada) as fallo:
        api.predecir_varias([{}, {}], URL)
    assert "rows.1.GrLivArea" in str(fallo.value)
    assert api.interpretar_rechazo(str(fallo.value)).casa == 2


def test_el_lote_caido_se_distingue_igual_que_el_de_una(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Las tres formas de fallar valen para los dos endpoints."""
    _responder(monkeypatch, requests.ConnectionError("conexión rechazada"))
    with pytest.raises(api.ApiNoDisponible):
        api.predecir_varias([{}], URL)


def test_una_respuesta_de_lote_incompleta_no_pasa_por_buena(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sin `resultados` no hay lote, por mucho que el código sea 200."""
    _responder(monkeypatch, _Respuesta(200, {"uuid": "x", "timestamp": "2026-12-04T06:00:00Z"}))
    with pytest.raises(api.ApiFallo, match="forma esperada"):
        api.predecir_varias([{}], URL)


# --- El error típico del modelo -----------------------------------------------------


def _version_servida(monkeypatch: pytest.MonkeyPatch, version: str | None) -> None:
    """Finge qué versión del modelo informa `/version`.

    Args:
        monkeypatch: El parcheador de pytest.
        version: La versión a informar, o `None` para que la consulta falle.
    """

    def falso_get(url: str, **_: Any) -> Any:
        if version is None:
            raise requests.ConnectionError("caído")
        return _Respuesta(200, {"modelo": {"version": version}})

    monkeypatch.setattr(api.requests, "get", falso_get)


def test_el_error_tipico_solo_sale_si_el_modelo_es_el_medido(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """La cifra está copiada del repositorio de modelado y puede quedar obsoleta.

    Mostrar 20 042 USD junto a una estimación de otra versión del modelo sería una
    afirmación de calidad que nadie ha comprobado, y el negocio la citaría.
    """
    _version_servida(monkeypatch, api.VERSION_MEDIDA)
    assert api.error_tipico_vigente(URL) == api.ERROR_TIPICO_USD


def test_con_otra_version_del_modelo_no_se_muestra_el_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Si alguien promueve un champion nuevo, la cifra vieja deja de enseñarse sola."""
    _version_servida(monkeypatch, "7")
    assert api.error_tipico_vigente(URL) is None


def test_si_no_se_sabe_que_version_corre_tampoco_se_muestra(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ante la duda, no se afirma nada sobre la calidad del modelo."""
    _version_servida(monkeypatch, None)
    assert api.version_del_modelo(URL) is None
    assert api.error_tipico_vigente(URL) is None
