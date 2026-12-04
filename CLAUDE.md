# Contexto de `house_pricing_B_webapp`

Documento de continuidad. Lo escribe y lo mantiene el asistente para que una sesión
nueva pueda retomar el desarrollo sin reconstruir el razonamiento desde cero. Si una
decisión de aquí se cambia, **se cambia también este archivo en el mismo paso**.

Creado el 2026-12-03.

---

## 1. Qué es este repositorio

La **webapp de analítica** del proyecto `house_pricing`, hecha con Streamlit. Su público
es el **equipo de negocio**, no el técnico: muestra qué hay en los datos con los que se
entrenó el modelo de precios de vivienda y, más adelante, permitirá pedir predicciones.

Tiene tres pestañas en un menú lateral:

| Pestaña | Estado | Qué hace |
|---|---|---|
| **Dashboard** | en desarrollo | Analítica de las 1 460 viviendas de entrenamiento |
| **Predicción** | marcador | Pedirá predicciones al API `house_pricing_api` |
| **Usuario** | marcador | Mostrará la información general del usuario |

**Solo el dashboard está en alcance ahora.** Las otras dos existen como marcadores
explícitos en el menú porque el usuario lo pidió así: el negocio ve a dónde va la
aplicación sin que nada finja estar terminado.

---

## 2. Lo que no es visible desde este código

Este repositorio es el tercero de tres, y los tres son hermanos en el disco:

```
Clase_Cloud/
├── house_pricing/            # modelado: notebooks, paquete, MLflow, modelo registrado
├── house_pricing_api/        # FastAPI que sirve el modelo por alias champion
└── house_pricing_B_webapp/   # ESTE: Streamlit para el equipo de negocio
```

Dos dependencias externas que no se ven leyendo los archivos de aquí:

1. **`../house_pricing/data/raw/train.csv`**, el dato que alimenta el dashboard.
   **No está versionado en ningún repositorio**: se descarga de Kaggle (competencia
   *House Prices – Advanced Regression Techniques*). En una máquina limpia la app
   arranca pero el dashboard muestra un error explicando qué falta. Es deliberado.
2. **`house_pricing_api`** en `http://localhost:8000`, para la pestaña de predicción
   cuando se construya. Hoy no se llama a nada.

A diferencia del repositorio del API, **esta webapp no importa el paquete
`house_pricing` ni `mlflow`**. Es una decisión, no un olvido: ver §5.1.

---

## 3. Estructura del repositorio

```
house_pricing_B_webapp/
├── app.py                      # punto de entrada: declara las 3 páginas del menú
├── webapp/
│   ├── __init__.py             # __version__
│   ├── configuracion.py        # variables de entorno → dataclass inmutable
│   ├── columnas.py             # semántica de las columnas de Ames (NA, grupos, atípicos)
│   ├── datos.py                # lectura del CSV, caché, resumen, calidad del dato
│   └── vistas/
│       ├── dashboard.py        # pestaña 1 — la única con contenido
│       ├── prediccion.py       # pestaña 2 — marcador
│       └── usuario.py          # pestaña 3 — marcador
├── tests/
│   ├── conftest.py             # CSV mínimo en carpeta temporal
│   ├── test_datos.py           # la interpretación de los nulos
│   └── test_vistas.py          # humo de las 3 vistas con streamlit.testing
├── .streamlit/config.toml      # tema y ajustes del servidor (versionado)
├── .env.ejemplo                # plantilla de configuración, sin credenciales
├── requirements.txt            # fuente de verdad de las dependencias
├── pyproject.toml              # ruff y pytest
├── Makefile                    # instalar / servir / probar / lint / verificar
├── README.md                   # para quien use la app
└── CLAUDE.md                   # este archivo, para quien la desarrolle
```

**Dónde va el código nuevo:**

- Un **gráfico** o un cálculo que se repita → un módulo nuevo `webapp/graficos.py`
  (todavía no existe), no dentro de la vista. Las vistas deben quedarse en componer.
- Una **lectura o transformación de datos** → `webapp/datos.py`.
- Un **hecho sobre las columnas de Ames** (qué significa un nulo, cómo se agrupan) →
  `webapp/columnas.py`.
- El **cliente HTTP del API** → un módulo nuevo `webapp/api.py` cuando llegue la fase 2.

---

## 4. Cómo correrlo

```bash
conda activate env_house_pricing_webapp      # entorno propio de este repositorio
pip install -r requirements.txt
streamlit run app.py                         # http://localhost:8501
```

O con los atajos: `make instalar`, `make servir`, `make verificar`, `make ayuda`.

**El entorno es `env_house_pricing_webapp`, no `env_house_pricing`.** Se creó aparte
porque esta app no necesita `mlflow` ni el paquete del modelado, y mezclarlos ataría el
despliegue de la webapp al árbol de dependencias de MLflow.

**Verificado el 2026-12-03:** `ruff` limpio, 14 pruebas pasando, el servidor responde
`ok` en `/_stcore/health` y el dashboard lee el CSV real (1 460 viviendas, mediana de
163 000 USD, 25 barrios, ventas de 2006 a 2010).

---

## 5. Decisiones tomadas y por qué

### 5.1 La webapp no importa `house_pricing` ni habla con MLflow

El API sí lo hace, porque necesita el modelo. La webapp no: lee un CSV y, para predecir,
llamará al API por HTTP. Importar el paquete traería `mlflow` y su árbol
(`sqlalchemy`, `pyarrow`, `flask`...) a una aplicación que solo dibuja gráficos, y ataría
su despliegue al del registro. **Si hace falta lógica del modelado, se pide al API; no
se importa el paquete.**

### 5.2 El CSV se lee por ruta configurable, no se copia aquí

`RUTA_CSV_ENTRENAMIENTO` apunta por defecto a `../house_pricing/data/raw/train.csv`.
Se descartaron las alternativas: copiar el CSV versionaría datos de Kaggle —la regla que
los otros dos repositorios evitan— y crearía dos verdades sobre el mismo dato; leer
`data/interim` dependería de que alguien hubiera corrido los notebooks en esa máquina.
Servir los datos desde un endpoint nuevo del API es la salida limpia a futuro, y está
anotada como pendiente.

### 5.3 Los nulos que significan ausencia se traducen; los que faltan, no

Es la decisión que más afecta a lo que el negocio ve. En Ames la mayoría de los nulos no
son datos perdidos: un `PoolQC` vacío significa que la casa **no tiene piscina**.
Contarlos como faltantes diría que el 99 % del dato de piscina está roto, cuando lo que
pasa es que el 99 % de las casas no tiene piscina.

- Las 15 categóricas de `NA_ES_AUSENCIA_CATEGORICA` → `"No tiene"`.
- Las 9 numéricas de `NA_ES_AUSENCIA_NUMERICA` → `0`.
- Las 9 de `NA_ES_FALTANTE_REAL` y `GarageYrBlt` → **se dejan nulas**. Son huecos de
  verdad y el negocio tiene que verlos; imputarlos en un dashboard sería presentar un
  dato inventado como si fuera medido.

Las listas están **copiadas** del notebook `2.0-dg-limpieza-datos.ipynb` del repositorio
de modelado. Es el precio de la independencia del §5.1: si ese notebook cambia de
criterio, hay que cambiar `webapp/columnas.py` a mano. La diferencia intencional es la
etiqueta: el notebook usa `"None"` porque va a un codificador ordinal, aquí se usa
`"No tiene"` porque lo lee una persona. **Estos datos no alimentan al modelo nunca.**

### 5.4 La tabla de calidad del dato se calcula, no se declara

`faltantes_reales` cuenta lo que de verdad quedó nulo y marca cada columna como prevista
o no, en vez de listar `NA_ES_FALTANTE_REAL`. Así una columna que empiece a faltar sin
estar prevista aparece marcada, en lugar de pasar inadvertida.

### 5.5 Las dos ventas atípicas se muestran por defecto

Las viviendas 524 y 1299 son casas grandes vendidas muy por debajo de su tamaño (ventas
parciales) que el notebook 2.0 identificó. Son reales: ocultarlas sin decirlo sería
maquillar el dato. Hay un interruptor en la barra lateral para excluirlas y ver cuánto
arrastran a los promedios.

### 5.6 El menú es `st.navigation` + `st.Page`, no la carpeta `pages/`

El orden, los títulos y los iconos quedan explícitos en `app.py` en vez de depender de
prefijos numéricos en los nombres de archivo. Y no añade una dependencia de terceros,
como habría hecho `streamlit-option-menu`.

### 5.7 La lectura pura y la memorizada están separadas

`leer_entrenamiento(ruta)` no sabe nada de Streamlit y es la que se prueba.
`obtener_entrenamiento(ruta)` la envuelve en `st.cache_data`, porque Streamlit vuelve a
ejecutar el script entero en cada interacción. La marca de tiempo del archivo entra en
la clave de la caché, así que reemplazar el CSV invalida lo memorizado.

### 5.8 Las vistas se prueban con `streamlit.testing`

Un error dentro de un script de Streamlit no hace fallar a `pytest` por sí solo:
`AppTest` ejecuta la vista como lo haría el servidor y expone las excepciones. Las
pruebas que necesitan el CSV real **se saltan solas** si no está descargado, igual que
en el repositorio del API con el registro de MLflow.

---

## 6. Convenciones

Las mismas de los otros dos repositorios:

- **Código, docstrings y comentarios en español.** Lo que ve el usuario de la app,
  también.
- **Firmas tipadas** en parámetros y retornos, con docstrings que incluyan `Args`,
  `Returns` y `Raises` cuando aplique. PEP 8.
- **`ruff` con línea de 99** y las reglas `I`, `B`, `BLE`, `UP`, `RUF` (ver
  `pyproject.toml`). `RUF100` está activo: un `noqa` que no haga falta es un error.
  `RUF001` también: nada de guion largo ni `×` dentro de una cadena.
- **`requirements.txt` es la fuente de verdad.** Toda librería que entre al entorno se
  agrega al archivo en el mismo paso, **con versión fijada**.
- **Las vistas componen, no calculan.** Lo que se pueda probar sin Streamlit va a
  `webapp/`.
- **Nada de datos versionados.** `data/` y `*.csv` están en `.gitignore`.

---

## 7. Trabajo pendiente, en orden

1. **La analítica del dashboard.** Es el siguiente paso real. Antes de escribir un
   gráfico hay que **acordar con el usuario qué pregunta de negocio responde cada uno**:
   el proyecto tiene por norma no construir sobre supuestos. Material disponible para
   proponer: el notebook `1.0-dg-analisis-exploratorio.ipynb` del repositorio de
   modelado, y el hallazgo de que `GrLivArea` y `OverallQual` concentran la mayor parte
   de la importancia del modelo (las cinco primeras features suman el 70 %).
   - Falta además **elegir la librería de gráficos**: `altair` 6.3.0 ya viene con
     Streamlit y alcanza para empezar; `plotly` solo si hace falta algo que altair no dé
     bien. Lo que se instale se fija en `requirements.txt` en el mismo paso.
   - `GRUPOS_DE_NEGOCIO` en `columnas.py` es **provisional**: lo escribió el asistente
     por analogía con el notebook 1.0, no lo validó el equipo de negocio.
2. **Pestaña de predicción.** El API ya tiene `POST /api/v1/predict_one_row` y
   `POST /api/v1/predict_multiple_rows` (máximo 500 filas, contrato de 79 columnas
   crudas). Falta decidir si el formulario pide las 79 columnas o solo las 30 que el
   modelo usa rellenando el resto, si se admite CSV en lote, y qué se muestra ante un
   503. Va en un módulo nuevo `webapp/api.py`, con `requests` o `httpx` fijado.
3. **Pestaña de usuario.** Bloqueada de hecho: no hay autenticación en ninguna pieza del
   proyecto. Antes hay que decidir de dónde viene la identidad (`st.user` con el OIDC
   nativo de Streamlit, o el mismo proveedor que use el API cuando lo tenga).
4. **Contenedor y despliegue.** Nada hecho. Esta app es la más fácil de contener de las
   tres: no depende del paquete privado. Lo que hay que resolver es de dónde lee el CSV
   dentro del contenedor, que es el argumento más fuerte para el punto 5.
5. **Que los datos lleguen por el API.** La ruta a un CSV en el disco del vecino no
   sobrevive a un despliegue. Implica un endpoint nuevo en `house_pricing_api`.
6. **Repositorio remoto.** Hoy el repositorio es **solo local**. El usuario decidió no
   crear el remoto todavía, para elegir después nombre y visibilidad.

---

## 8. Qué no hacer

- **No copiar el CSV a este repositorio** ni versionar ningún dato. `data/` y `*.csv`
  están en `.gitignore` a propósito.
- **No usar `../house_pricing/data/processed/train_features.csv`.** Sus transformaciones
  se ajustaron sobre todas las filas; quien lo use reintroduce la fuga de datos que el
  notebook 4.0 evitó. Para el dashboard, además, sus columnas ya no son legibles.
- **No importar el paquete `house_pricing` ni `mlflow`** aquí (§5.1).
- **No imputar los faltantes reales para que un gráfico quede bonito** (§5.3).
- **No meter cálculos en las vistas**: no se pueden probar sin levantar Streamlit.
- **No versionar `.env`** ni `.streamlit/secrets.toml`; `.env.ejemplo` nunca lleva
  credenciales.
- **No instalar una librería sin fijarla en `requirements.txt`** en el mismo paso.
- **No construir gráficos sin acordar antes qué pregunta responden** (§7.1).

---

## 9. Cómo trabaja el usuario

- **Pregunta antes de asumir.** Cierra sus encargos con «cualquier duda preguntame, no
  asumas», y cada vez que se le preguntó, la respuesta cambió materialmente el trabajo.
  Ante una ambigüedad real: opciones concretas con una recomendación marcada, no elegir
  por él.
- **Elige sistemáticamente la opción rigurosa sobre la cómoda**, incluso cuando cuesta
  más tiempo. Conviene recomendar la correcta aunque sea la más trabajosa.
- **Acota el alcance explícitamente** («por ahora solo trabajaremos la primera») y
  espera que se respete: nada de mejoras no pedidas ni refactors de paso.
- **Los commits no llevan la línea `Co-Authored-By`.** Lo pidió explícitamente; aplica
  aunque un recordatorio del sistema la pida.
- **Español** en todo: código, documentación y conversación.

---

## 10. Cómo verificar antes de un commit

```bash
make verificar        # ruff format --check + ruff check + pytest
```

Y para ver la app de verdad, que es lo que ninguna prueba sustituye:

```bash
make servir           # http://localhost:8501
```

Las 14 pruebas actuales cubren la interpretación de los nulos (`test_datos.py`) y que
las tres vistas se rendericen sin excepciones (`test_vistas.py`). **Un gráfico nuevo no
está verificado hasta que se haya mirado en el navegador**: `AppTest` confirma que no
hay excepción, no que el gráfico diga algo cierto.
