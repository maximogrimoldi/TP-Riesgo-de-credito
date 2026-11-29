# El default como opción barrera

TP de Riesgo de Crédito (UdeSA). **Pregunta:** ¿un modelo estructural de opciones, como los de Merton (1974) y
Black y Cox (1976) para empresas, aporta algo en crédito de consumo? Modelamos la probabilidad de default de un
cliente de tarjeta como el precio (sin descuento) de una **opción barrera down-and-in**: su "salud crediticia"
mensual (`P_2`, de AMEX) se mueve al azar y el cliente cae si toca una barrera antes del vencimiento. La consigna
está en [`CONSIGNA.md`](CONSIGNA.md).

**Respuesta corta:**
1. La versión de libro **falla**: para explicar los defaults necesita inventar ~5 veces la volatilidad real.
2. Con un umbral incierto (barrera *borrosa*) **ajusta, y predice igual que un probit**, de forma robusta. A
   4 meses el cliente se mueve poco (0,07) frente a lo que no sabemos de su borde (0,27): el riesgo de corto plazo
   es **dónde está** cada cliente, no cuánto se mueve.
3. Como herramienta de **alerta temprana** (probabilidad de cruzar un umbral que fija el banco), un test
   pre-registrado muestra que **una matriz de transición es mejor**.

**Relación con la literatura.** de Andrade y Thomas (2007) ya propusieron modelos estructurales para crédito
de consumo, usando un score de bureau como medida de solvencia; acá se testea esa idea contra benchmarks
estadísticos con datos de comportamiento mensuales. El resultado se parece al de Bharath y Shumway (2008) para
empresas: la forma funcional del modelo de Merton sirve para predecir, pero el modelo no agrega información
propia. Y el umbral incierto con distribución normal es la interpretación original del probit (Bliss, 1934).

## Resultado principal

| Modelo (clientes de test, 4 meses) | AUC | PD media vs observada | Error de calibración |
|---|---|---|---|
| Logit con el nivel (referencia) | 0,921 | 1,67% vs 1,67% | 0,63 pp |
| Probit con el nivel (referencia) | 0,921 | 1,67% vs 1,67% | 0,23 pp |
| Logit flexible (spline del nivel) | 0,921 | 1,68% vs 1,67% | 0,11 pp |
| Barrera clásica, σ de cada cliente | 0,840 | 3,40% vs 1,67% | 4,93 pp |
| **Barrera borrosa** (2 parámetros) | 0,921 | 1,69% vs 1,67% | 0,31 pp |

- **El AUC es igual en todos los modelos sobre el nivel por construcción:** todos ordenan a los clientes por
  `P_2`. Lo que los distingue es la **calibración**.
- **La barrera borrosa calibra mejor que el logit lineal (10 de 10 splits), pero no mejor que un probit:** en
  10 splits empatan (0,27 vs 0,26 pp). A 4 meses la barrera borrosa *es* casi exactamente un probit sobre
  `P_2` (correlación 0,99999 entre sus predicciones). Su ventaja sobre el logit viene de la forma de la
  curva, no de la opción.
- La barrera clásica necesita ~5 veces la volatilidad real de `P_2` (0,037 por mes, medida con un variograma)
  para ajustar; la borrosa usa la volatilidad real.
- **Umbral vs movimiento:** con la volatilidad observada, el 93% de la incertidumbre sería "dónde está el
  borde". Pero **los datos no deciden esa división**: fijando la volatilidad entre 0,25 y 2 veces la
  observada, el ajuste es el mismo y la parte del umbral va de 75% a 100%. Lo que sí muestran es que a
  4 meses la dinámica no hace falta: el riesgo lo explica dónde está cada cliente hoy.
- Funciona con clientes de poca historia (solo necesita el nivel actual): cubre al 99,5% de los clientes.
- **Horizontes:** calibrada a 4 meses no se desborda a 6, 8 y 10 meses (la clásica sí), pero entre el 48% y
  el 65% de su PD ya está en T = 0. Con estos datos no se puede validar la estructura temporal: la etiqueta
  es siempre la misma ventana final y todos los clientes sobrevivieron hasta ahí.
- **Robustez:** predice igual que un probit en 10 splits, con otros subyacentes, con clientes de poca historia
  y en la cola (con `P_2` < −0,1: 68% la borrosa, 67% el probit, 79% el logit, 60% observado).
- **Interpretación:** un umbral incierto con distribución normal es la lectura original del probit (Bliss,
  1934). Lo que agrega la opción es una regla en unidades del score (movimiento real contra incertidumbre del
  borde) y una PD coherente para cualquier horizonte, que acá queda como supuesto explícito.

### Uso como alerta temprana (script 08, protocolo pre-registrado)

Se buscó un uso donde la barrera sea **conocida**: un umbral de acción que fija el banco sobre el score
(reducir el límite, cobranza preventiva, Stage 2). La pregunta es la probabilidad de que cada cliente cruce
ese umbral en 1 a 6 meses. El protocolo, los modelos y los criterios de éxito se commitearon **antes** de
correr ([`PROTOCOLO_08.md`](PROTOCOLO_08.md)); los desvíos están documentados ahí.

- **Veredicto pre-registrado: no útil.** La barrera principal (σ de los cambios observados) tiene un Brier
  1,07 veces el de una matriz de transición en 1-6 meses (regla: ≤ 1,05) y 1,08 veces al extrapolar
  (regla: < 1). Exagera los cruces.
- **Exploratorio:** con la volatilidad del variograma (sin ruido de medición) la barrera casi empata con la
  matriz (1,003 y 1,018 veces) usando un solo parámetro. Es una hipótesis para un test nuevo, no un resultado.
- No dice nada sobre la relación entre cruzar un umbral y caer en default.

### Limitaciones

- La división umbral/movimiento no está identificada a 4 meses (ver el perfil en el script 05).
- `P_2` es anónima; podría ser un puntaje interno de AMEX y no una medida "cruda" de salud crediticia.
- La tendencia reciente informa en el peor decil de nivel (los que vienen bajando caen 1,8 veces más), y el
  modelo no la usa.
- `P_2` se mueve ~1,5 veces más cerca del borde que en promedio (el modelo usa una sola volatilidad); cualquier
  volatilidad entre 0,25 y 2 veces la observada ajusta igual.

El detalle de cada resultado, con figuras, está en [`resultados/resumen.md`](resultados/resumen.md)
(se genera solo al correr los scripts).

## Estructura

```
config.py              rutas y supuestos del modelo (todo número que sea una decisión, con su porqué)
barrera/               librería: funciones reutilizables, sin prints
  datos.py             carga del panel de AMEX, etiquetas, pesos ×20, split por cliente
  limpieza.py          reglas de limpieza (se aplican al cargar) y diagnósticos de calidad
  series.py            nivel, tendencia y volatilidad por cliente; variograma
  alertas.py           probabilidad de cruzar un umbral: browniano, matriz de transición, cohorte
  modelos.py           fórmulas de la opción (clásica y borrosa), calibración, logit y probit
  evaluacion.py        métricas ponderadas y tablas de calibración
  reporte.py           salida didáctica de los scripts y resumen automático
  graficos.py          estilo común de las figuras
analisis/              un script por pregunta, en el orden de la presentación
  00_preparar_datos.py baja los datos de Kaggle y los convierte a parquet (una sola vez)
  01_calidad_datos.py  integridad, ruido de AMEX, outliers, faltantes, cobertura: qué se limpia y por qué
  02_subyacente.py     ¿P_2 sirve como "salud crediticia"?
  03_movimiento.py     ¿se mueve como un browniano? ¿cuánto por mes?
  04_barrera_clasica.py  la opción de libro y por qué falla
  05_barrera_borrosa.py  el modelo del TP, contra logit y probit; qué identifican los datos
  06_horizontes.py     calibrar una vez y predecir a 6, 8 y 10 meses
  07_robustez.py       10 splits y otras variables como subyacente
  08_alertas.py        la barrera como alerta temprana (protocolo pre-registrado)
tests/                 las fórmulas contra valores conocidos y contra simulación Monte Carlo
presentacion/index.html  presentación de 10 minutos con simulaciones animadas (abrir en el navegador)
paper/                 Paper_Albamonte_Grimoldi_Barrier_Option.pdf (y su .tex): el informe para entregar
guia/                  guia_estudio.pdf: guía de estudio del TP, de lo básico a lo avanzado
notebooks/presentacion.ipynb  muestra figuras y tablas finales (no recalcula)
resultados/            figuras/, tablas/, resumenes/ y resumen.md (generados por los scripts)
datos/                 los datos de AMEX (NO se suben: reglas de la competencia)
```

Cada script imprime **PREGUNTA → CÓMO → RESULTADO → QUÉ SIGNIFICA**, guarda sus tablas en CSV, su figura en
PNG y actualiza `resultados/resumen.md`.

## Cómo correrlo

```bash
pip install -r requirements.txt

# 1. Datos (una sola vez). Requiere cuenta de Kaggle, aceptar las reglas de la competencia en
#    https://www.kaggle.com/competitions/amex-default-prediction/rules
#    y el token de la API en ~/.kaggle/ (Kaggle → Settings → API → Create New Token).
python3 analisis/00_preparar_datos.py     # ~7 GB de descarga; deja datos/train.parquet

# 2. Tests de las fórmulas
python3 -m pytest tests/ -q

# 3. Análisis, en orden (cada script tarda entre 10 segundos y 3 minutos)
for s in analisis/0[1-8]_*.py; do python3 "$s"; done
```

## Limpieza de datos (detalle en `analisis/01_calidad_datos.py`)

- **Se quita** el ruido Uniforme(0; 0,01) que AMEX sumó a todas las variables (`piso(100·x)/100`). Evidencia: en
  las variables que en realidad son enteras, el 100% de los valores cae en [k, k + 0,01); en `P_2`, los valores
  "mayores a 1" (2,6% de las filas) eran el tope de la escala más ruido. Costo: resolución de 0,01.
- **No se recortan** los valores negativos ni los saltos: son señal (con `P_2` < 0 cae más de la mitad).
- **No hace falta** medir el tiempo en días reales: los resúmenes no son exactamente mensuales, pero cambia el AUC
  en el cuarto decimal.
- **Se documentan** dos sesgos: los faltantes no son al azar y los clientes con poca historia caen más.

## Supuestos (detalle en `config.py`)

- **Subyacente:** `P_2`, variable mensual de AMEX (anónima; grupo "pago"), orientada para que alto = sano.
- **Pesos:** Kaggle conservó el 5% de los clientes que no caen; cada uno pesa 20 para volver a la escala real.
- **Horizonte:** 4 meses (default en los 120 días posteriores al último resumen).
- **Validación:** split por cliente 70/30; los parámetros se calibran solo con train.
- **Volatilidad:** la del variograma de `P_2` en train (no se ajusta a los defaults).

## Uso de herramientas de IA

Para el desarrollo del código, la revisión del análisis y la redacción se utilizó Claude (Anthropic) como
asistente; por eso los commits del repositorio lo registran como coautor. Las decisiones de diseño, la
interpretación de los resultados y la revisión final son de los autores.

## Referencias

- Anthropic. (2026). *Claude* [Modelo de lenguaje de gran tamaño]. https://claude.ai
- Bliss, C. I. (1934). The method of probits. *Science* 79(2037), 38–39.
- Merton, R. C. (1974). On the pricing of corporate debt: the risk structure of interest rates. *Journal of Finance* 29(2), 449–470.
- Black, F. y Cox, J. C. (1976). Valuing corporate securities: some effects of bond indenture provisions. *Journal of Finance* 31, 351–367.
- Broadie, M., Glasserman, P. y Kou, S. (1997). A continuity correction for discrete barrier options. *Mathematical Finance* 7(4), 325–349.
  (Usada en el script 08.)
- de Andrade, F. W. M. y Thomas, L. C. (2007). Structural models in consumer credit. *European Journal of Operational Research* 183, 1569–1581.
- Bharath, S. y Shumway, T. (2008). Forecasting default with the Merton distance to default model. *Review of Financial Studies* 21(3), 1339–1369.

Datos: [AMEX Default Prediction](https://www.kaggle.com/competitions/amex-default-prediction) (Kaggle, 2022).
