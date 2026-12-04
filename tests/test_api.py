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
