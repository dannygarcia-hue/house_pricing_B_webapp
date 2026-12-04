"""Configuración de la webapp, leída de variables de entorno.

Mismo criterio que el repositorio del API: `os.getenv` y un dataclass inmutable, sin
`pydantic-settings`. Una dependencia menos que fijar, auditar y reconstruir.

Ninguna variable es obligatoria. Los valores por defecto asumen la disposición de
desarrollo: `house_pricing`, `house_pricing_api` y este repositorio como carpetas
hermanas.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from webapp import __version__

#: Raíz de este repositorio (la carpeta que contiene `app.py` y `webapp/`).
RAIZ = Path(__file__).resolve().parent.parent

#: Repositorio del proyecto de modelado, asumido como carpeta hermana en desarrollo.
REPO_MODELADO = RAIZ.parent / "house_pricing"

NOMBRE_APP = "house_pricing_B_webapp"


def _ruta(nombre: str, por_defecto: Path) -> Path:
    """Lee una ruta de una variable de entorno, resuelta contra la raíz del repositorio.

    Una ruta relativa en el entorno se interpreta desde la raíz del repositorio y no
    desde el directorio de trabajo: así `make servir` y `streamlit run` desde otra
    carpeta se comportan igual.

    Args:
        nombre: Nombre de la variable de entorno.
        por_defecto: Ruta a usar si la variable no está definida o está vacía.

    Returns:
        La ruta absoluta configurada.
    """
    valor = os.getenv(nombre, "").strip()
    if not valor:
        return por_defecto
    ruta = Path(valor).expanduser()
    return ruta if ruta.is_absolute() else (RAIZ / ruta).resolve()


@dataclass(frozen=True)
class Configuracion:
    """Parámetros de la webapp. Inmutable: se lee una vez y no cambia en caliente."""

    nombre: str
    version: str
    titulo: str
    csv_entrenamiento: Path
    url_api: str


@lru_cache(maxsize=1)
def obtener_configuracion() -> Configuracion:
    """Devuelve la configuración del proceso, memorizada.

    Se memoriza para que el valor sea el mismo durante toda la vida del proceso de
    Streamlit, que vuelve a ejecutar el script en cada interacción. Las pruebas que
    necesiten otra configuración deben limpiar la caché con
    `obtener_configuracion.cache_clear()`.

    Returns:
        La configuración efectiva de la webapp.
    """
    return Configuracion(
        nombre=NOMBRE_APP,
        version=__version__,
        titulo=os.getenv("TITULO_APP", "House Pricing · Analítica"),
        # El raw del proyecto de modelado. No se copia ni se versiona aquí: `raw` es
        # inmutable y se descarga de Kaggle, así que duplicarlo abre la puerta a dos
        # verdades distintas sobre los mismos datos.
        csv_entrenamiento=_ruta(
            "RUTA_CSV_ENTRENAMIENTO", REPO_MODELADO / "data" / "raw" / "train.csv"
        ),
        url_api=os.getenv("URL_API", "http://localhost:8000").rstrip("/"),
    )
