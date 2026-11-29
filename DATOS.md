# Nota sobre los datos

**Trabajo:** El *default* como opción barrera (Riesgo de Crédito, UdeSA).
**Autores:** Juan Cruz Albamonte y Máximo Grimoldi.

## Qué datos se usaron

AMEX Default Prediction, publicado por American Express en Kaggle (2022):
https://www.kaggle.com/competitions/amex-default-prediction

| Archivo | Tamaño | Contenido |
|---|---|---|
| `train_data.csv` | 6.7 GB comprimido (16 GB sin comprimir) | 5 531 451 resúmenes mensuales de 458 913 clientes de tarjeta, marzo de 2017 a marzo de 2018, con unas 190 variables anonimizadas |
| `train_labels.csv` | 29 MB | Una etiqueta por cliente: 1 si no pagó en los 120 días posteriores a su último resumen |

Del archivo de resúmenes se usan el identificador del cliente (`customer_ID`), la fecha del resumen (`S_2`), la variable `P_2` (subyacente del modelo) y, en las pruebas de robustez, `D_48`, `D_61` y `B_9`.

## Por qué no se adjuntan

Los datos se descargan aceptando las reglas de la competencia de Kaggle, que no permiten redistribuirlos a terceros que no las hayan aceptado. Por eso no están en el repositorio (la carpeta `datos/` está excluida en `.gitignore`) ni se entregan junto con el trabajo.

## Cómo obtenerlos y reproducir el trabajo

1. Crear una cuenta en Kaggle y aceptar las reglas en https://www.kaggle.com/competitions/amex-default-prediction/rules
2. Generar el token de la API (Kaggle → Settings → API → Create New Token) y guardarlo en `~/.kaggle/kaggle.json`.
3. Desde la carpeta del repositorio:

```bash
pip install -r requirements.txt
python3 analisis/00_preparar_datos.py              # descarga y convierte a datos/train.parquet
python3 -m pytest tests/ -q                        # tests de las fórmulas
for s in analisis/0[1-8]_*.py; do python3 "$s"; done   # todo el análisis, en orden
```

El script `00_preparar_datos.py` descarga los dos archivos y convierte los resúmenes a formato parquet. La limpieza (quitar el ruido que AMEX agregó, sin recortar valores extremos) se aplica al cargar los datos y está documentada en `analisis/01_calidad_datos.py`.

## Qué sí se entrega

Todo lo que el análisis genera a partir de los datos, que es material propio y agregado:

- `resultados/tablas/`: todas las tablas de resultados en CSV.
- `resultados/figuras/`: todas las figuras.
- `resultados/resumen.md`: el resumen de cada script.
- `PROTOCOLO_08.md`: el protocolo del análisis de alerta temprana, escrito antes de correrlo.

## Dos aspectos de los datos a tener en cuenta

- **Muestra no representativa:** el archivo conserva a todos los clientes que cayeron en *default* y solo al 5 % de los que no. Todas las tasas y métricas se reponderan (peso 20 a los que no cayeron) para volver a la escala de la población: el *default* real es 1.7 %, no el 25.9 % del archivo.
- **Variables anonimizadas:** AMEX no informa qué mide cada variable, solo su grupo (atraso, gasto, pago, saldo, riesgo). `P_2` pertenece al grupo de pagos.
