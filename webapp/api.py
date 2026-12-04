"""Cliente del API de predicciones, `house_pricing_api`.

Es la única pieza de la webapp que habla con el API, y la forma en que se cumple el
§5.1 de CLAUDE.md: la lógica del modelo **se pide por HTTP**, no se importa. Esta
webapp no conoce `mlflow` ni el paquete `house_pricing`.

No sabe nada de Streamlit a propósito, igual que `webapp.graficos`: recibe una fila y
devuelve una predicción o lanza. Eso permite ejercitarlo contra el API de verdad desde
una terminal, y probar los fallos sin levantar la interfaz.

Los tres fallos se distinguen porque el usuario puede hacer cosas distintas ante cada
uno: si el API no está levantado hay que levantarlo, si rechaza la fila hay que
corregir el formulario, y si revienta por dentro no hay nada que el usuario pueda
hacer. Un único «error de conexión» para los tres obligaría a adivinar.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import requests

#: Segundos que se espera al API antes de darlo por caído. La primera petición después
#: de arrancar el servicio carga el modelo desde MLflow y tarda bastante más que las
#: siguientes, así que el margen es generoso a propósito.
ESPERA_MAXIMA = 30

#: Ruta del endpoint de una sola vivienda, relativa a la raíz del API.
RUTA_UNA_FILA = "/api/v1/predict_one_row"

#: Cómo se le muestra una fecha al usuario.
FORMATO_FECHA = "%d/%m/%Y - %H:%M:%S"


class ApiNoDisponible(RuntimeError):
    """No se pudo contactar al API: no está levantado, o no responde a tiempo."""


class FilaRechazada(ValueError):
    """El API entendió la petición pero rechazó la fila (422). El dato está mal."""


class ApiFallo(RuntimeError):
    """El API contestó, pero con un error suyo (5xx) o con algo que no se entiende."""


@dataclass(frozen=True)
class Prediccion:
    """El resultado de una predicción, tal como lo devuelve el API.

    Attributes:
        uuid: Identificador único que genera el servicio. Es con lo que se encuentra
            esta predicción en el log si alguien la audita después.
        precio: Precio estimado en dólares.
        momento: Cuándo se pidió, en UTC y con zona horaria explícita. Convertirlo a la
            hora de quien mira es trabajo de la vista, no de aquí.
    """

    uuid: str
    precio: float
    momento: datetime


def _url(url_base: str) -> str:
    """Compone la dirección completa del endpoint.

    Args:
        url_base: Raíz del API, con o sin barra final.

    Returns:
        La URL del endpoint de una fila.
    """
    return f"{url_base.rstrip('/')}{RUTA_UNA_FILA}"


def _leer_momento(crudo: Any) -> datetime:
    """Interpreta el `timestamp` del API como una fecha con zona horaria.

    El API lo documenta como ISO 8601 en UTC. `fromisoformat` entiende tanto el sufijo
    `Z` como un desplazamiento explícito. Si viniera sin marca de zona se asume UTC, que
    es lo que el contrato promete; inventarse la zona local sería peor, porque
    desplazaría la hora sin avisar.

    Args:
        crudo: El valor tal como vino en el JSON.

    Returns:
        La fecha, siempre con zona horaria.

    Raises:
        ApiFallo: Si no se puede interpretar como fecha.
    """
    if not isinstance(crudo, str):
        raise ApiFallo(f"El API devolvió un timestamp que no es texto: {crudo!r}")
    try:
        momento = datetime.fromisoformat(crudo)
    except ValueError as exc:
        raise ApiFallo(f"El API devolvió un timestamp ilegible: {crudo!r}") from exc
    return momento if momento.tzinfo else momento.replace(tzinfo=UTC)


def predecir_una(fila: dict[str, Any], url_base: str, espera: int = ESPERA_MAXIMA) -> Prediccion:
    """Pide al API el precio estimado de una vivienda.

    Args:
        fila: Las 79 columnas crudas, tal como las arma `formulario.construir_fila`.
        url_base: Raíz del API, por ejemplo `http://localhost:8000`.
        espera: Segundos máximos de espera.

    Returns:
        La predicción con su precio, su identificador y su momento.

    Raises:
        ApiNoDisponible: Si el API no acepta la conexión o no responde a tiempo.
        FilaRechazada: Si el API devuelve 422, es decir que la fila no cumple el
            contrato.
        ApiFallo: Si el API devuelve otro error, o una respuesta que no se entiende.
    """
    try:
        respuesta = requests.post(_url(url_base), json=fila, timeout=espera)
    except requests.Timeout as exc:
        raise ApiNoDisponible(f"El API no respondió en {espera} segundos.") from exc
    except requests.RequestException as exc:
        raise ApiNoDisponible(f"No se pudo contactar al API en {url_base}.") from exc

    if respuesta.status_code == 422:
        raise FilaRechazada(_detalle(respuesta))
    if respuesta.status_code >= 400:
        raise ApiFallo(f"El API respondió {respuesta.status_code}. {_detalle(respuesta)}".strip())

    try:
        cuerpo = respuesta.json()
    except ValueError as exc:
        raise ApiFallo("El API respondió algo que no es JSON.") from exc

    if not isinstance(cuerpo, dict) or "SalePrice" not in cuerpo or "uuid" not in cuerpo:
        raise ApiFallo(f"La respuesta del API no tiene la forma esperada: {cuerpo!r}")

    return Prediccion(
        uuid=str(cuerpo["uuid"]),
        precio=float(cuerpo["SalePrice"]),
        momento=_leer_momento(cuerpo.get("timestamp")),
    )


def _detalle(respuesta: requests.Response) -> str:
    """Saca del cuerpo de un error el texto que le sirva a quien lo lea.

    Args:
        respuesta: La respuesta con código de error.

    Returns:
        El mensaje del API, o una cadena vacía si no trae ninguno legible.
    """
    try:
        cuerpo = respuesta.json()
    except ValueError:
        return respuesta.text[:300]
    if isinstance(cuerpo, dict):
        for clave in ("mensaje", "detail", "message", "error"):
            if clave in cuerpo:
                return str(cuerpo[clave])[:300]
    return str(cuerpo)[:300]


def esta_disponible(url_base: str, espera: int = 3) -> bool:
    """Dice si el API está levantado, preguntando por su prueba de vida.

    Sirve para avisar **antes** de que el usuario llene treinta campos, en vez de
    dejarle descubrir que el servicio está caído al pulsar «Predecir».

    Args:
        url_base: Raíz del API.
        espera: Segundos máximos de espera. Corto a propósito: esto bloquea el dibujado
            de la página y solo responde una pregunta de sí o no.

    Returns:
        `True` si `/health` contesta correctamente.
    """
    try:
        respuesta = requests.get(f"{url_base.rstrip('/')}/health", timeout=espera)
    except requests.RequestException:
        return False
    return respuesta.status_code == 200


def momento_legible(momento: datetime, desfase_minutos: int | None = None) -> tuple[str, str]:
    """Da la fecha en `dd/mm/aaaa - HH:MM:SS`, convertida a la hora de quien mira.

    El API sella sus predicciones en UTC. Mostrar UTC a alguien que está en Guatemala
    le enseña una hora seis horas por delante de su reloj, en un recibo que justamente
    sirve para decir «esto se pidió a tal hora». Así que se convierte, **y se dice en
    qué zona está** la hora que se muestra: una fecha sin zona es una fecha ambigua.

    Args:
        momento: La fecha que devolvió el API, con zona horaria.
        desfase_minutos: El desfase del navegador tal como lo da
            `st.context.timezone_offset`, que sigue el convenio de JavaScript: los
            minutos que hay que **sumar a la hora local para obtener UTC**. En
            Guatemala (UTC-6) vale 360. `None` cuando no se puede saber.

    Returns:
        El texto de la fecha y la etiqueta de la zona en que está expresada.
    """
    if desfase_minutos is None:
        return momento.astimezone(UTC).strftime(FORMATO_FECHA), "UTC"
    local = momento.astimezone(timezone(timedelta(minutes=-desfase_minutos)))
    return local.strftime(FORMATO_FECHA), "hora local"
