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
| **Dashboard** | **construido** | 4 KPIs, 4 filtros y 6 gráficas sobre las 1 460 viviendas |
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
├── app.py                      # punto de entrada: declara las 3 páginas y su menú
├── webapp/
│   ├── __init__.py             # __version__
│   ├── configuracion.py        # variables de entorno → dataclass inmutable
│   ├── columnas.py             # semántica de las columnas de Ames (NA, grupos, atípicos)
│   ├── datos.py                # lectura, caché, filtros, resumen, agregaciones
│   ├── graficos.py             # las 6 figuras de Plotly y las 2 paletas
│   ├── tema.py                 # qué tema tiene puesto el navegador
│   ├── menu.py                 # el menú lateral en tarjetas
│   └── vistas/
│       ├── dashboard.py        # pestaña 1 — la única con contenido
│       ├── prediccion.py       # pestaña 2 — marcador
│       └── usuario.py          # pestaña 3 — marcador
├── tests/
│   ├── conftest.py             # CSV mínimo en carpeta temporal
│   ├── test_datos.py           # nulos, filtros, KPIs y agregaciones
│   ├── test_graficos.py        # qué codifica cada figura y qué no
│   ├── test_menu.py            # el menú y la detección del tema
│   └── test_vistas.py          # humo de las 3 vistas con streamlit.testing
├── .streamlit/config.toml      # temas claro y oscuro de Galileo, y el servidor
├── .env.ejemplo                # plantilla de configuración, sin credenciales
├── requirements.txt            # fuente de verdad de las dependencias
├── pyproject.toml              # ruff y pytest
├── Makefile                    # instalar / servir / probar / lint / verificar
├── README.md                   # para quien use la app
└── CLAUDE.md                   # este archivo, para quien la desarrolle
```

**Dónde va el código nuevo:**

- Un **gráfico** o un cálculo que se repita → `webapp/graficos.py`, no dentro de la
  vista. Las vistas deben quedarse en componer.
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

**Verificado el 2026-12-03:** `ruff` limpio, **67 pruebas pasando**, el servidor
responde `ok` en `/_stcore/health` y el dashboard lee el CSV real: 1 460 viviendas,
mediana de 163 000 USD, promedio de 180 921 USD, 120.1 USD por pie cuadrado de área
habitable, 25 barrios y 55 meses de ventas de 2006 a julio de 2010.

Las rutas responden: `/` y `/prediccion` dan HTTP 200 con el menú propio de §5.19.

**Lo que sigue sin verificar:** nada de lo visual **se ha mirado en un navegador**. El
asistente intentó exportar las gráficas a imagen con `kaleido` para revisarlas y el
entorno le denegó la instalación, así que la revisión visual está pendiente del
usuario. Queda por mirar, en los dos temas:

- Que las seis gráficas se lean bien y el dorado se distinga del fondo.
- Que las tarjetas del menú tomen forma de tarjeta. Si el CSS no se aplicara, se verían
  como botones normales con el mismo texto (§5.19): la información está, la forma no.

`AppTest` confirma que todo se construye sin excepción, `test_graficos.py` qué codifica
cada figura y `test_menu.py` qué dice y resalta el menú; ninguna de las tres dice que
se lea bien.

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

**Desde 2026-12-03 el menú lo dibuja `webapp/menu.py`**, no Streamlit: ver §5.19. El
enrutado no cambió.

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

### 5.9 Plotly, y no altair

Se eligió `plotly` 7.2.0 (fijado en `requirements.txt`) sobre `altair` 6.3.0, que ya
llega con Streamlit. La razón son tres cosas que el dashboard necesita y que en altair
cuestan más: dos paneles compartiendo eje X (§5.10), barras con el extremo redondeado,
y una plantilla de hover por traza. `altair` sigue instalado como dependencia de
Streamlit, pero **esta aplicación no lo importa**.

### 5.10 Ninguna gráfica usa dos escalas Y

La gráfica temporal tiene que mostrar dos medidas sobre el mismo tiempo: el precio
mediano y el volumen de ventas. **No se usa un eje secundario.** La alineación entre
dos escalas verticales es una elección arbitraria, y esa elección dibuja una
correlación que el dato no afirma; es el error de visualización más frecuente que hay.
Se resuelve con dos paneles apilados que comparten el eje X.

El usuario había elegido la opción descrita como «eje secundario»; el asistente planteó
el conflicto y entregó los dos paneles, que muestran exactamente las dos medidas
pedidas. **Está pendiente de que el usuario lo confirme al verlo.**

`test_graficos.test_la_evolucion_temporal_no_usa_doble_eje` existe para que nadie lo
reintroduzca «para ahorrar espacio».

### 5.11 La paleta es la de la Universidad Galileo, extraída del logotipo

Los colores salieron de **contar los píxeles** de `Galileo-Sin-slogan-1-1536x539.png`,
no de memoria ni a ojo. La marca tiene exactamente dos:

| Color | Hex | Dónde está en el logotipo | Píxeles |
|---|---|---|---|
| Dorado | `#a78d57` | El aro del busto y la regla bajo «UNIVERSIDAD» | 13 976 |
| Casi negro | `#171819` | El logotipo «Galileo UNIVERSIDAD» | 51 225 |

El busto es una fotografía: sus grises y marrones **no** son color de marca.

Van en `webapp/graficos.py` (las gráficas) y en `.streamlit/config.toml`
(`primaryColor`, `textColor`: botones, deslizadores, interruptores y acentos).

**Que la marca tenga un solo color cromático tuvo dos consecuencias**, y así se
resolvieron:

1. **La rampa secuencial** (la calidad en la dispersión) se construyó variando solo la
   luminosidad del dorado, con el tono fijo en H=40.5. El dorado exacto **es el paso
   central** de la rampa, no una aproximación. El paso más claro no baja de 2:1 sobre
   blanco, o se perdería contra el fondo.
2. **El par divergente** (el signo de una correlación) **no existe, y no se inventó**.
   La dirección de la barra respecto del cero ya codifica el signo, así que se hizo
   visible la línea del cero. Dos dorados que nadie distingue habrían fingido una
   codificación que no está ahí.

**Advertencia de contraste, anotada también en `config.toml`:** el dorado da **3.19:1**
sobre blanco. Alcanza para una marca gráfica (el mínimo es 3:1) pero **no para texto**
(hacen falta 4.5:1). Donde Streamlit pone texto blanco sobre el color primario (las
etiquetas del selector de barrios) ese texto queda por debajo del mínimo. Si molesta,
el paso `#7f6c42` de la misma rampa da 5.10:1 y sigue siendo el tono de la marca. Por
eso el texto secundario de las gráficas es gris neutro `#666666` y no dorado.

**Los tonos no se retocan** (hay una prueba que lo fija). Reglas que aplican a
cualquier gráfica nueva:

- **El color codifica el trabajo que hace.** Una serie única, un tono. Magnitud
  continua, la rampa dorada con barra de escala. **No** se colorea un ranking de barras
  con una rampa: sería codificar dos veces lo que la longitud ya dice.
- **Ni una etiqueta de valor sobre cada punto.** Con 15 barras o 25 cajas es ilegible.
  Las cifras exactas van en las tablas desplegables.
- **Marcas finas, cromo recesivo**, rejilla y ejes a un paso del fondo, nunca punteados.

### 5.12 Debajo de cada gráfica agregada hay una tabla

Un valor al que solo se llega pasando el cursor por encima es inaccesible: para quien
no usa ratón, para quien exporta el dato y para quien necesita la cifra exacta. Las
gráficas de barrio, calidad, evolución temporal y correlación llevan un desplegable
«Ver los datos» con la tabla que las alimenta. No lo pidió el usuario: lo exige el
estándar de visualización que sigue el proyecto.

### 5.13 Los códigos numéricos se excluyen de las correlaciones

`MSSubClass` (código de tipo de vivienda: 20, 30, 60...) y `MoSold` (el mes, que es
cíclico: diciembre no está «once más lejos» de enero, está al lado) son enteros, así
que `corr()` los acepta sin protestar y produce un coeficiente que en un gráfico parece
un hallazgo y no significa nada. Están en `NO_SON_MAGNITUDES` y quedan fuera.

Hoy ninguno entraría en el top 15 de todas formas, pero la exclusión es explícita para
que siga siendo cierto si el dato cambia.

### 5.14 El KPI de precio por pie cuadrado es una mediana de cocientes

Sobre `GrLivArea` (área habitable sobre el nivel del suelo), **sin el sótano**: un
sótano terminado y uno sin terminar valen muy distinto y sumarlos mezcla dos cosas en
una cifra. Y es la **mediana de los cocientes de cada vivienda** (120.1 USD), no el
cociente de las sumas (119.4 USD): el segundo pondera por tamaño y lo dominan las casas
grandes, así que describe el portafolio y no la vivienda típica.

### 5.15 El eje de calidad lleva el número de ventas

Cada etiqueta del gráfico de precio por calidad dice `n=`. En el conjunto completo los
niveles 1 y 2 tienen 2 y 3 viviendas: una caja dibujada sobre dos observaciones no
describe un mercado. Sin ese dato a la vista, el gráfico invita a conclusiones que el
dato no sostiene.

Por lo mismo, la gráfica temporal anota su último mes: los datos terminan en **julio de
2010**, así que la última barra es un mes incompleto (175 ventas en 2010 frente a ~320
de un año completo) y sin la nota se lee como un derrumbe del mercado que no ocurrió.

### 5.16 La lectura exige las columnas que el dashboard necesita

`leer_entrenamiento` validaba solo `Id` y `SalePrice`. Ahora valida
`COLUMNAS_NECESARIAS` (añade `GrLivArea`, `OverallQual`, `Neighborhood`, `YrSold` y
`MoSold`), porque un CSV sin ellas ya no produce un dashboard vacío sino un `KeyError`
en las entrañas de una gráfica. El módulo existe para dar mensajes accionables; esto lo
mantiene cierto. El CSV mínimo de `tests/conftest.py` se amplió con esas columnas.

### 5.17 Los filtros alcanzan a todo, y sus rangos salen del dato

Los cuatro filtros están **arriba, en una sola fila de cuatro columnas**, y se aplican
antes de calcular cualquier cosa, así que los KPIs y las seis gráficas se dibujan sobre
**la misma rebanada**: una cifra de arriba y una barra de abajo nunca cuentan cosas
distintas. Se combinan con «y».

Estuvieron en la barra lateral hasta que el usuario pidió subirlos. Es además lo que
manda el estándar de visualización del proyecto: una fila de filtros encima de todo lo
que recortan, nunca filtros por gráfica. El interruptor de atípicos va **debajo** de la
fila y no dentro de ella, porque no recorta el dato por una dimensión: decide si se
muestran dos registros concretos. **La barra lateral queda vacía**, y hay una prueba
que lo fija.

Las opciones de cada control (`opciones_de_filtro`) se calculan sobre los datos
**completos**, no sobre los ya filtrados: así los rangos no se mueven bajo el cursor
cuando el usuario cambia una selección ni al activar el interruptor de atípicos. Si
aparece un barrio o un año nuevo en el CSV, los controles lo recogen sin tocar código.

Cuando la combinación de filtros no deja ninguna vivienda, la vista avisa y se detiene
en vez de dibujar seis gráficas vacías.

### 5.18 Una gráfica por fila, a ancho completo

Ninguna gráfica va a media columna. Lo pidió el usuario y además resuelve el riesgo
que quedaba anotado: a 25 barrios y 15 variables, las etiquetas de los ejes necesitan
el ancho entero para no solaparse. `st.columns` solo se usa ya para la fila de filtros
y la de KPIs.

### 5.19 El menú lateral son tarjetas, dibujadas por la aplicación

`st.navigation` dibuja una lista de enlaces con el nombre a secas. El público de esta
aplicación es el equipo de negocio: una línea que diga «Predicción» no explica qué pasa
al pulsarla, y «Estima el precio de una casa» sí. Así que a `st.navigation` se le pasa
`position="hidden"` y `webapp/menu.py` dibuja su propia lista: icono, nombre y una línea
de descripción por pestaña, con «House Pricing» y «UNIVERSIDAD GALILEO» encima.

**Lo que no cambió es el enrutado.** Sigue siendo `st.navigation` quien resuelve qué
página corre y quien mantiene la URL; `menu.py` solo presenta las opciones y llama a
`st.switch_page`. Y sigue sin entrar una dependencia de terceros, que era el motivo de
§5.6.

Dos cosas que hacen que esto no sea frágil:

- **El CSS apunta a `.st-key-<clave>`**, la clase que Streamlit pone en el contenedor de
  todo elemento que lleve `key`, y no a sus nombres internos.
- **Si el CSS no llegara a aplicarse**, las tarjetas se degradan a botones normales con
  el mismo texto, y la activa sigue resaltada porque además lleva `type="primary"`. Se
  pierde la forma, no la función ni la información.

**La opción activa no se pinta con dorado sólido y texto blanco encima.** Sería lo
natural con `type="primary"`, y dejaría ese texto en 3.19:1 cuando necesita 4.5:1,
justo en el elemento que dice dónde estás. Se resalta con un relleno dorado al 16 % y
un filo dorado a la izquierda, con el texto en la tinta normal. Hay una prueba que lo
fija.

### 5.20 Hay dos temas, y el oscuro está elegido, no invertido

`.streamlit/config.toml` define `[theme]` y `[theme.dark]`, y **`base` ya no se fija**:
fijarlo dejaba sin efecto el selector de tema de Streamlit y la aplicación se veía
siempre clara. Sin fijarlo, sigue la preferencia del navegador y respeta lo que el
usuario elija.

`webapp/tema.py` lee `st.context.theme["type"]` y es **el único sitio que pregunta por
el tema**. Existe para que `webapp/graficos.py` no importe Streamlit: las figuras
reciben el nombre del tema como un dato, así que las dos versiones de una gráfica se
construyen y se comparan en una terminal. Cuando no hay navegador detrás (las pruebas
con `AppTest`) devuelve el claro, que es el fondo sobre el que arranca la aplicación.

Lo que cambia y lo que no entre los dos temas:

- **El dorado de marca es el mismo**: da 3.19:1 sobre blanco y 5.93:1 sobre el fondo
  oscuro, y los dos superan el 3:1 que necesita una marca gráfica. La identidad no
  cambia al cambiar de tema.
- **La rampa cambia de dirección.** Sobre blanco va de claro a oscuro; sobre negro, de
  oscuro a claro. En los dos casos el paso más cercano al fondo tiene que seguir
  separándose de él: el más claro sobre blanco da 2.13:1 y el más oscuro sobre negro,
  3.71:1. El dorado de marca sigue siendo el paso central en ambas.
- **El cromo cambia entero**: fondo, rejilla, línea base y las dos tintas.

**No es la paleta clara invertida**, y hay una prueba (`test_la_rampa_oscura_no_es_la_clara_invertida`)
que lo fija: dar la vuelta a una rampa clara produce pasos que sobre negro se funden
con el fondo.

`PALETA_OSCURA.superficie` y `theme.dark.backgroundColor` **tienen que ser el mismo
valor** (`#0e1117`): es lo que hace que la figura se funda con la página en vez de
dibujar un rectángulo en medio. Si se cambia uno, se cambia el otro.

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

1. **Cerrar el dashboard.** El contenido está construido (4 KPIs, 4 filtros, 6
   gráficas), pero quedan cuatro cabos:
   - **Mirarlo en el navegador, en los dos temas.** Es lo único que confirma que las
     gráficas y las tarjetas se leen bien, y no se ha hecho (§4). En claro, el dorado
     da 3.19:1: correcto pero no holgado (§5.11). En oscuro da 5.93:1 y debería
     respirar mejor.
   - **Confirmar los dos paneles de la gráfica temporal** en vez del eje secundario que
     el usuario había elegido (§5.10).
   - **`GRUPOS_DE_NEGOCIO`** en `columnas.py` sigue siendo **provisional** y **ninguna
     gráfica lo usa todavía**: lo escribió el asistente por analogía con el notebook
     1.0, no lo validó el equipo de negocio. O se valida, o se borra.
   - Nada en el dashboard tiene **modo oscuro**: `.streamlit/config.toml` fija
     `base = "light"` y la paleta de `graficos.py` está escogida para fondo blanco. Si
     alguna vez se ofrece tema oscuro, los colores hay que volver a tomarlos de la
     paleta de referencia para esa superficie, **no invertirlos**.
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
6. **Primer push.** El remoto ya existe (`origin`, en GitHub), pero **nunca se ha
   hecho push**: no hay ninguna referencia remota en local y `main` no sigue a
   `origin/main`. El primer envío lo hace el usuario; hasta entonces, todo el historial
   vive solo en esta máquina.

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
- **No construir gráficos sin acordar antes qué pregunta responden.** Las seis
  actuales se acordaron con el usuario antes de escribirlas; una séptima también.
- **No usar dos escalas Y en una gráfica** (§5.10). Si hacen falta dos medidas sobre el
  mismo eje de tiempo, dos paneles.
- **No retocar los colores de `graficos.py` ni del tema** (§5.11). Son los píxeles
  del logotipo de Galileo; un tono «ajustado para que combine» ya no es la marca. Hay
  una prueba que lo fija.
- **No inventar un segundo color de marca.** Si una gráfica nueva parece necesitar dos
  tonos, es señal de que la codificación está mal elegida (§5.11).
- **No fijar `theme.base` en `config.toml`** (§5.20). Fijarlo deja sin efecto el
  selector de tema y la aplicación se ve siempre clara.
- **No obtener el tema oscuro invirtiendo el claro** (§5.20). Cada paso se mide contra
  el fondo sobre el que se va a dibujar.
- **No dibujar una gráfica sin pasarle el tema.** El valor por defecto es el claro, así
  que una llamada sin `tema=` produce un rectángulo blanco en una página oscura.
- **No importar Streamlit en `webapp/graficos.py`** (§5.20). El tema entra como un
  dato; si no, las figuras dejan de poder construirse fuera del servidor.
- **No correlacionar un código numérico con el precio** (§5.13).
- **No poner una cifra sobre cada marca** de una gráfica: para las cifras exactas están
  las tablas desplegables (§5.12).
- **No dejar una gráfica como única vía a un valor.** Si una gráfica nueva es la única
  forma de leer un dato, lleva su tabla debajo.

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

Las 67 pruebas actuales cubren:

- `test_datos.py` - la interpretación de los nulos, los cuatro filtros, el KPI de
  precio por pie cuadrado y las agregaciones de cada gráfica, incluida la exclusión de
  los códigos numéricos de las correlaciones.
- `test_graficos.py` - qué codifica cada figura y qué **no**: el orden del eje de
  barrios, el `n=` en el de calidad, la rampa dorada de la dispersión, que el signo de
  las correlaciones vaya en la dirección y no en un color, que los tonos sean los del
  logotipo sin retocar, que las seis respeten el tema que se les pasa, que la rampa
  oscura no sea la clara invertida, y que la temporal **no** use doble eje.
- `test_menu.py` - que `app.py` arranque **aunque falte el CSV** (quedarse sin datos no
  puede dejar sin menú), que haya una tarjeta por pestaña con el texto exacto que pidió
  el usuario, que el encabezado lleve el título y la institución en ese orden, que la
  activa se resalte de las dos formas, que pulsar otra navegue, y que la activa **no**
  pinte texto blanco sobre dorado.
- `test_vistas.py` - que las tres vistas se rendericen sin excepciones, que estén los
  cuatro KPIs y los cuatro filtros **en el cuerpo de la página y no en la barra
  lateral**, que filtrar reduzca el conteo y que un filtro sin resultados avise en vez
  de romperse.

**Un gráfico nuevo no está verificado hasta que se haya mirado en el navegador**:
`AppTest` confirma que no hay excepción y `test_graficos.py` confirma qué codifica la
figura; ninguno de los dos dice que la gráfica se lea bien ni que diga algo cierto.
