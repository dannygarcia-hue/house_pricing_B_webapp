# house_pricing_B_webapp

Webapp de **analítica y predicción de precios de vivienda** para el equipo de negocio,
hecha con Streamlit. Es la tercera pieza del proyecto `house_pricing`:

| Repositorio | Qué es |
|---|---|
| `house_pricing` | Modelado: notebooks, paquete, MLflow, el modelo registrado |
| `house_pricing_api` | FastAPI que sirve el modelo en línea |
| **`house_pricing_B_webapp`** | **Esta webapp: el dashboard y las predicciones** |

---

## Estado

| Pestaña | Estado |
|---|---|
| **Dashboard** | Construida. 4 indicadores, 4 filtros y 6 gráficas sobre las 1 460 viviendas de entrenamiento. |
| **Predicción** | Construida. Una vivienda con formulario, o hasta 10 a la vez en una matriz. |
| **Usuario** | Marcador. Pendiente de que el proyecto tenga autenticación. |

---

## Puesta en marcha

Hay **dos requisitos externos**, y cada pestaña avisa por su cuenta si le falta el suyo:

1. **El CSV de entrenamiento**, para el dashboard. No viene con el repositorio —no se
   versionan datos— y se espera en `../house_pricing/data/raw/train.csv`, que es donde
   lo deja el proyecto de modelado al descargarlo de Kaggle. Si está en otro sitio, se
   indica con `RUTA_CSV_ENTRENAMIENTO` en el archivo `.env`.
2. **El servicio `house_pricing_api` levantado**, para la pestaña de predicción. Se
   espera en `http://localhost:8000`; se cambia con `URL_API`.

```bash
# 1. Entorno propio de este repositorio
conda create -n env_house_pricing_webapp python=3.11
conda activate env_house_pricing_webapp

# 2. Dependencias
pip install -r requirements.txt

# 3. Configuración: solo si hace falta cambiar algún valor por defecto
cp .env.ejemplo .env

# 4. Levantar la webapp
streamlit run app.py
```

Queda en <http://localhost:8501>. O con los atajos del Makefile: `make instalar`,
`make servir`, `make ayuda`.

---

## Qué muestra el dashboard

**Cuatro indicadores:** viviendas, precio mediano, precio promedio y precio por pie
cuadrado.

**Cuatro filtros** en una fila arriba —barrio, año de venta, calidad general y rango de
precio—, que alcanzan a todo: los indicadores y las seis gráficas se dibujan siempre
sobre la misma rebanada del dato.

**Seis gráficas**, cada una con la pregunta de negocio que responde escrita debajo del
título:

| Gráfica | Qué responde |
|---|---|
| Distribución del precio | ¿Cómo se reparten los precios? ¿Dónde está la vivienda típica? |
| Precio por calidad | ¿Cuánto paga el mercado por la calidad de materiales y acabados? |
| Precio contra área habitable | ¿Cuánto del precio explica el tamaño? |
| Evolución temporal | ¿A qué precio y en qué volumen se vendió a lo largo del tiempo? |
| Precio por barrio | ¿Cuánto vale la ubicación, y cuánto varía dentro de cada barrio? |
| Qué se relaciona con el precio | ¿Qué variables lo mueven más? |

Debajo de las gráficas agregadas hay un desplegable **«Ver los datos»** con la tabla
que las alimenta: un valor al que solo se llega pasando el cursor por encima es un
valor inaccesible.

**Interruptor de atípicos:** excluye las dos ventas parciales conocidas (viviendas 524
y 1299) para ver cuánto arrastran a los promedios.

### Tres cosas que el dashboard dice en voz alta

- **La mayoría de los valores vacíos no son datos perdidos.** Un `PoolQC` sin valor
  significa que la casa no tiene piscina. La app los traduce a «No tiene» o a 0 según
  corresponda, y deja vacíos únicamente los que de verdad faltan —por ejemplo
  `LotFrontage`—, que aparecen en la tabla de calidad del dato. Si la app dijera que al
  99 % del dato de piscina le falta información, estaría mintiendo: lo que ocurre es
  que el 99 % de las casas no tiene piscina.
- **El eje de calidad lleva el número de ventas de cada nivel.** Los niveles 1 y 2
  tienen 2 y 3 viviendas: una caja dibujada sobre dos observaciones no describe un
  mercado, y conviene verlo antes de sacar conclusiones.
- **Los datos terminan en julio de 2010**, así que el último mes de la gráfica temporal
  está incompleto. Va anotado en la propia gráfica, porque si no se lee como un
  derrumbe del mercado que nunca ocurrió.

---

## Qué hace la pestaña de predicción

Tiene dos modos:

**Una casa.** Pide **30 variables** agrupadas en ocho secciones plegables, con listas
desplegables para lo categórico (`5 · Promedio`, `Attchd · Adosado a la casa`) y
deslizadores para lo continuo. Al pulsar **Predecir**, una ventana muestra el precio
estimado, la fecha y hora de la consulta y el identificador con el que el API registra
esa predicción.

**Varias casas.** Las mismas 30 variables en forma de matriz: **una columna por
vivienda y una fila por variable**, que es como se comparan unas casas con otras. Los
botones **+** y **−** añaden y quitan columnas, hasta 10. Lo continuo se pide con
casillas numéricas en vez de deslizadores, porque en una columna estrecha un deslizador
no se puede ajustar; los límites son los mismos.

El resultado llega en una tabla con una fila por casa: precio estimado, fecha y hora, y
el identificador del lote. Encima dice **cuántas de cuántas** se predijeron y el error
típico del modelo.

**Si una casa no obtiene precio**, aparece marcada con el motivo y las demás se
muestran normalmente. El API deja el precio vacío a propósito, para que nadie pueda
sumar un cero por accidente.

**Si el envío se rechaza**, el aviso dice **qué casa y qué campo** fallaron. La
validación del API es todo o nada: por una sola casa mal no se predice ninguna.

**Por qué 30 y no 79.** El contrato del API exige las 79 columnas crudas del dataset de
Ames, pero el modelo usa 30: el pipeline descarta el resto antes de predecir. Las otras
49 se completan con el valor típico del entrenamiento. Eso **no sesga la estimación**,
porque esas columnas nunca llegan al modelo.

**Si el servicio no está levantado**, la pestaña lo dice al abrirse y explica cómo
levantarlo, en vez de dejar llenar treinta campos para fallar al final.

---

## Temas y colores

La aplicación sigue el tema del navegador, **claro u oscuro**, y las gráficas ajustan
su fondo, su rejilla y su texto al que esté activo. El selector de tema de Streamlit
funciona.

Los colores son los de la **Universidad Galileo**, extraídos del logotipo: el dorado
`#a78d57` y el casi negro `#171819`.

---

## Configuración

Todo es opcional; los valores por defecto asumen los tres repositorios como carpetas
hermanas. Ver `.env.ejemplo`.

| Variable | Por defecto | Para qué |
|---|---|---|
| `RUTA_CSV_ENTRENAMIENTO` | `../house_pricing/data/raw/train.csv` | De dónde lee los datos el dashboard |
| `URL_API` | `http://localhost:8000` | El servicio de predicciones |
| `TITULO_APP` | `House Pricing · Analítica` | Título de la ventana del navegador |

---

## Desarrollo

```bash
make verificar     # ruff format --check + ruff check + pytest
make probar        # solo las pruebas
make format        # aplica formato y correcciones automáticas
```

Las pruebas **no dependen de los servicios externos**: las que necesitan el CSV real se
saltan solas si no está descargado, y las del cliente del API usan una respuesta
simulada. Una suite que falle por datos ausentes o por un servicio apagado no distingue
entre código roto y entorno incompleto.

Lo que ninguna prueba sustituye es **mirar la aplicación en el navegador**: `AppTest`
confirma que nada lanza una excepción, no que una gráfica se lea bien.

**Para continuar el desarrollo, leer `CLAUDE.md`**: ahí están las decisiones tomadas,
por qué se tomaron, lo que falta y lo que no hay que hacer.

---

## Licencia

MIT.
