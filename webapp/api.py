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

import re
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
    if not isinstance(cuerpo, dict):
        return str(cuerpo)[:300]

    # El API tiene su propia forma de error: `codigo`, `mensaje` y `detalle`. El
    # mensaje es genérico («La entrada no cumple el contrato») y el detalle es el que
    # dice qué fila y qué columna fallaron, así que se devuelven **los dos**: quedarse
    # con el mensaje perdía justo la parte accionable.
    mensaje = str(cuerpo.get("mensaje") or "").strip()
    detalle = str(cuerpo.get("detalle") or "").strip()
    if mensaje and detalle:
        return f"{mensaje}: {detalle}"[:300]
    if detalle:
        return detalle[:300]
    if mensaje:
        return mensaje[:300]

    for clave in ("detail", "message", "error"):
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


# --- Predicción de varias viviendas -------------------------------------------------

#: Ruta del endpoint de lote, relativa a la raíz del API.
RUTA_VARIAS_FILAS = "/api/v1/predict_multiple_rows"

#: Qué significa cada código de `motivo` que el API devuelve para una fila sin precio.
#: Los códigos salen del contrato (`ResultadoDeFila`); las explicaciones son para que
#: el negocio no lea «no_finita» y se quede igual.
MOTIVOS: dict[str, str] = {
    "nula": "el modelo no devolvió ningún valor",
    "no_finita": "el modelo devolvió un valor infinito o indefinido",
    "no_positiva": "el modelo devolvió un precio de cero o negativo",
    "fuera_de_rango": "el precio quedó fuera del rango razonable del mercado",
}

#: Error típico del modelo, **copiado** del repositorio de modelado
#: (`ESTADO_PROYECTO.md`): RMSE de 20 042 USD, medido sobre 292 casas reservadas.
#:
#: El API **no expone esta cifra** por ninguna ruta: `/version` y `/ready` dan el
#: nombre, el alias y la versión del modelo, no sus métricas. Así que, como la lista de
#: las 30 features, es una copia que puede quedar obsoleta.
#:
#: La diferencia es que una cifra de calidad obsoleta es peor que una lista obsoleta:
#: el negocio la va a citar. Por eso va acompañada de `VERSION_MEDIDA`, y quien la
#: muestre tiene que comprobar antes que el modelo que está sirviendo el API sea esa
#: misma versión. `error_tipico_vigente` hace esa comprobación.
ERROR_TIPICO_USD = 20_042

#: La versión del modelo registrado sobre la que se midió `ERROR_TIPICO_USD`.
VERSION_MEDIDA = "1"


@dataclass(frozen=True)
class ResultadoDeFila:
    """Cómo salió una de las viviendas del lote.

    Attributes:
        indice: Su posición en el lote que se mandó, empezando en 0.
        precio: El precio estimado, o `None` si no pasó el control de calidad del API.
        motivo: Por qué no hay precio, o `None` si lo hay. Son mutuamente excluyentes.
    """

    indice: int
    precio: float | None
    motivo: str | None

    @property
    def tiene_precio(self) -> bool:
        """Si esta vivienda salió con una estimación utilizable.

        Returns:
            `True` cuando el API devolvió un precio.
        """
        return self.precio is not None

    @property
    def motivo_legible(self) -> str:
        """El motivo del fallo explicado, en vez de su código.

        El API separa varios motivos por comas cuando falla más de una comprobación.

        Returns:
            La explicación, o una cadena vacía si la fila está bien.
        """
        if not self.motivo:
            return ""
        partes = [MOTIVOS.get(codigo.strip(), codigo.strip()) for codigo in self.motivo.split(",")]
        return "; ".join(partes)


@dataclass(frozen=True)
class PrediccionLote:
    """El resultado de pedir varias viviendas en una sola petición.

    Attributes:
        uuid: Identificador del **lote**, uno por petición y no uno por vivienda.
        momento: Cuándo se pidió, en UTC.
        resultados: Una entrada por vivienda, en el mismo orden en que se mandaron.
        recibidas: Cuántas viviendas traía la petición.
        coherentes: Cuántas salieron con un precio utilizable.
        incoherentes: Cuántas volvieron sin precio.
        motivos: Cuántas veces falló cada comprobación de calidad.
    """

    uuid: str
    momento: datetime
    resultados: tuple[ResultadoDeFila, ...]
    recibidas: int
    coherentes: int
    incoherentes: int
    motivos: dict[str, int]


@dataclass(frozen=True)
class CampoRechazado:
    """Qué vivienda y qué columna hicieron que el API rechazara el lote entero.

    La validación del API es **todo o nada**: si una sola fila incumple el contrato, no
    se predice ninguna. Por eso vale la pena señalar exactamente cuál fue.

    Attributes:
        casa: El número de casa tal como lo ve el usuario, empezando en 1. `None` si
            el detalle del error no lo decía.
        columna: El nombre de la columna que falló, o `None`.
        problema: Lo que el API dijo que estaba mal.
    """

    casa: int | None
    columna: str | None
    problema: str


def interpretar_rechazo(detalle: str) -> CampoRechazado:
    """Saca del detalle de un 422 qué vivienda y qué columna fallaron.

    El API los da con la forma `rows.1.GrLivArea: Field required`, donde el número es
    la posición en el lote empezando en 0. Aquí se convierte a «Casa 2», que es como
    la ve quien llenó el formulario.

    Se busca el patrón **en cualquier parte** del texto y no solo al principio, porque
    el detalle llega precedido del mensaje general del API.

    Args:
        detalle: El campo `detalle` de la respuesta de error.

    Returns:
        Lo que se haya podido identificar. Si el formato no es el esperado, devuelve el
        texto tal cual en `problema` y deja lo demás en `None`: vale más enseñar el
        mensaje crudo que no enseñar nada.
    """
    casado = re.search(r"rows\.(\d+)\.([^:\s]+):\s*([^;]*)", detalle)
    if not casado:
        return CampoRechazado(casa=None, columna=None, problema=detalle.strip())
    return CampoRechazado(
        casa=int(casado.group(1)) + 1,
        columna=casado.group(2).strip(),
        problema=casado.group(3).strip() or detalle.strip(),
    )


def predecir_varias(
    filas: list[dict[str, Any]], url_base: str, espera: int = ESPERA_MAXIMA
) -> PrediccionLote:
    """Pide al API el precio estimado de varias viviendas en una sola petición.

    El cuerpo es `{"rows": [...]}` y no un arreglo pelado, que es como lo define el
    contrato para poder añadirle campos después sin volver a versionarlo.

    Args:
        filas: Una vivienda por elemento, cada una con las 79 columnas crudas.
        url_base: Raíz del API.
        espera: Segundos máximos de espera.

    Returns:
        El resultado del lote, con una entrada por vivienda en el orden en que se
        mandaron.

    Raises:
        ApiNoDisponible: Si el API no acepta la conexión o no responde a tiempo.
        FilaRechazada: Si el API devuelve 422. **El lote entero se rechaza**: la
            validación es todo o nada, así que una sola vivienda mal formada impide
            predecir las demás.
        ApiFallo: Si el API devuelve otro error, o algo que no se entiende.
    """
    url = f"{url_base.rstrip('/')}{RUTA_VARIAS_FILAS}"
    try:
        respuesta = requests.post(url, json={"rows": filas}, timeout=espera)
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

    if not isinstance(cuerpo, dict) or "resultados" not in cuerpo or "uuid" not in cuerpo:
        raise ApiFallo(f"La respuesta del API no tiene la forma esperada: {cuerpo!r}")

    resumen = cuerpo.get("resumen") or {}
    resultados = tuple(
        ResultadoDeFila(
            indice=int(fila.get("indice", posicion)),
            precio=None if fila.get("SalePrice") is None else float(fila["SalePrice"]),
            motivo=fila.get("motivo"),
        )
        for posicion, fila in enumerate(cuerpo["resultados"])
    )
    return PrediccionLote(
        uuid=str(cuerpo["uuid"]),
        momento=_leer_momento(cuerpo.get("timestamp")),
        resultados=resultados,
        recibidas=int(resumen.get("recibidas", len(resultados))),
        coherentes=int(resumen.get("coherentes", sum(r.tiene_precio for r in resultados))),
        incoherentes=int(resumen.get("incoherentes", sum(not r.tiene_precio for r in resultados))),
        motivos=dict(resumen.get("motivos") or {}),
    )


def version_del_modelo(url_base: str, espera: int = 5) -> str | None:
    """Pregunta al API qué versión del modelo está sirviendo.

    Args:
        url_base: Raíz del API.
        espera: Segundos máximos de espera.

    Returns:
        La versión del modelo registrado, o `None` si no se pudo averiguar.
    """
    try:
        respuesta = requests.get(f"{url_base.rstrip('/')}/version", timeout=espera)
        cuerpo = respuesta.json()
    except (requests.RequestException, ValueError):
        return None
    modelo = cuerpo.get("modelo") if isinstance(cuerpo, dict) else None
    version = modelo.get("version") if isinstance(modelo, dict) else None
    return str(version) if version is not None else None


def error_tipico_vigente(url_base: str) -> int | None:
    """El error típico del modelo, **solo si corresponde al modelo que se está sirviendo**.

    `ERROR_TIPICO_USD` está copiado del repositorio de modelado y el API no lo expone,
    así que puede quedar obsoleto sin que nadie se entere. Lo que sí expone el API es la
    versión del modelo: si no coincide con la medida, la cifra no se enseña.

    Mostrar un error de 20 042 USD junto a una estimación de otra versión del modelo
    sería una afirmación de calidad que nadie ha comprobado, y el negocio la citaría.

    Args:
        url_base: Raíz del API.

    Returns:
        El error típico en dólares, o `None` si el modelo servido es otro o no se pudo
        averiguar cuál es.
    """
    return ERROR_TIPICO_USD if version_del_modelo(url_base) == VERSION_MEDIDA else None
