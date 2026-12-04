# house_pricing_B_webapp

Webapp de **analítica de los datos de vivienda** para el equipo de negocio, hecha con
Streamlit. Es la tercera pieza del proyecto `house_pricing`:

| Repositorio | Qué es |
|---|---|
| `house_pricing` | Modelado: notebooks, paquete, MLflow, el modelo registrado |
| `house_pricing_api` | FastAPI que sirve el modelo en línea |
| **`house_pricing_B_webapp`** | **Esta webapp: analítica y, próximamente, predicciones** |

---

## Estado

| Pestaña | Estado |
|---|---|
| **Dashboard** | En desarrollo. Carga los datos, publica las cifras de encabezado y la calidad del dato. Los gráficos son el siguiente paso. |
| **Predicción** | Marcador. Consumirá el API de predicciones. |
| **Usuario** | Marcador. Pendiente de que el proyecto tenga autenticación. |

---

## Puesta en marcha

Requisito previo: el CSV de entrenamiento. **No viene con el repositorio** —no se
versionan datos— y se espera en `../house_pricing/data/raw/train.csv`, que es donde lo
deja el proyecto de modelado al descargarlo de Kaggle. Si está en otro sitio, se indica
con `RUTA_CSV_ENTRENAMIENTO` en el archivo `.env`.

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

- **Cifras de encabezado:** viviendas, precio mediano, barrios y años de venta.
- **Muestra de los datos:** las primeras 50 filas, ya legibles.
- **Calidad del dato:** las columnas con valores que faltan **de verdad**, y si el hueco
  estaba previsto.
- **Interruptor de atípicos:** excluye las dos ventas parciales conocidas (viviendas 524
  y 1299) para ver cuánto arrastran a los promedios.

### Un detalle que cambia lo que se lee en los gráficos

En este dataset **la mayoría de los valores vacíos no son datos perdidos**: un `PoolQC`
sin valor significa que la casa no tiene piscina. La app los traduce a «No tiene» o a 0
según corresponda, y deja vacíos únicamente los que de verdad faltan —por ejemplo
`LotFrontage`—, que aparecen en la tabla de calidad del dato.

Dicho de otro modo: si la app dijera que al 99 % del dato de piscina le falta
información, estaría mintiendo. Lo que ocurre es que el 99 % de las casas no tiene
piscina.

---

## Configuración

Todo es opcional; los valores por defecto asumen los tres repositorios como carpetas
hermanas. Ver `.env.ejemplo`.

| Variable | Por defecto | Para qué |
|---|---|---|
| `RUTA_CSV_ENTRENAMIENTO` | `../house_pricing/data/raw/train.csv` | De dónde lee los datos el dashboard |
| `URL_API` | `http://localhost:8000` | El servicio de predicciones (pestaña futura) |
| `TITULO_APP` | `House Pricing · Analítica` | Título de la ventana y de la barra lateral |

---

## Desarrollo

```bash
make verificar     # ruff format --check + ruff check + pytest
make probar        # solo las pruebas
make format        # aplica formato y correcciones automáticas
```

Las pruebas que necesitan el CSV real se saltan solas si no está descargado: una suite
que falle por datos ausentes no distingue entre código roto y entorno incompleto.

**Para continuar el desarrollo, leer `CLAUDE.md`**: ahí están las decisiones tomadas,
lo que falta y lo que no hay que hacer.

---

## Licencia

MIT.
