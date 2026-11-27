# Protocolo pre-registrado · Script 08: la barrera como alerta temprana

Escrito y commiteado **antes** de correr cualquier análisis de este script. Cualquier cambio posterior se
anota en la sección "Desvíos" con su motivo; los resultados se reportan pase lo que pase.

## Pregunta

Un banco fija un **umbral de acción** sobre el score de comportamiento (reducir el límite, cobranza
preventiva, pasar a Stage 2 bajo IFRS 9). Necesita saber, para cada cliente que hoy está por encima:
**¿qué probabilidad hay de que cruce el umbral en los próximos h meses?**

En este uso la barrera es **conocida** (la fija el banco), así que el problema que anuló a la barrera
borrosa en el script 05 (un umbral desconocido que domina toda la incertidumbre) no existe. La pregunta es si
la matemática de primer paso de un browniano predice estas probabilidades tan bien como el estándar de la
industria (matrices de transición y tasas por cohorte), y si extrapola mejor a horizontes no observados.

## Datos

- Variable: `P_2` limpia (reglas de `barrera/limpieza.py`).
- Clientes con los 13 resúmenes completos. Split por cliente de `datos.split_clientes` (semilla 42, 70/30).
- Tiempo: t = 0, …, 12 (número de resumen).
- **Ventana de estimación:** clientes de train, resúmenes t = 0 a 6.
- **Evaluación:** clientes de test. Origen t0 = 6 (S0 = P_2 en t = 6). Eventos en t = 7 a 12 (h = 1 a 6).
  Es validación fuera de muestra (otros clientes) y fuera de tiempo (meses posteriores).
- Ponderación: pesos ×20 a los que no caen en default (escala real de la población), como en todo el TP.

## Umbrales (fijados por regla)

L = percentiles 10, 20 y 30 de `P_2` en t = 6 entre los clientes de train (ponderados). Representan
políticas de alerta más o menos agresivas. Se evalúan solo los clientes de test con S0 > L.

**Evento:** el cliente cruza si P_2 ≤ L en algún resumen t0 + 1, …, t0 + h.

## Modelos (todos definidos ahora)

| Código | Modelo | Parámetros (estimados en la ventana) |
|---|---|---|
| **B2 (principal)** | Browniano sin deriva, σ = desvío de los cambios a 1 mes de P_2 observado, corrección BGK por monitoreo mensual (barrera corrida 0,5826·σ) | 1 número |
| B1 | Igual que B2 con σ = s_diff del variograma (sin ruido de medición) | 1 número |
| B3 | Igual que B2 con σ propio de cada tramo de nivel de S0 (tramos de 0,1, los mismos cortes del script 03) | 12 números |
| M | Cadena de Markov: P_2 en tramos de 0,05 por encima de L y un estado absorbente "≤ L"; matriz de transición mensual estimada con pares (t, t+1) de la ventana; probabilidad a h meses = potencia h | ~300 celdas |
| C | Cohorte empírica: tasa de cruce a h meses entre clientes de train que en t = 0 estaban en el mismo tramo de 0,05 (tramo vacío: el más cercano con datos) | una tasa por tramo y horizonte |

**Por qué B2 es el principal:** el banco actúa sobre el score que observa, con su ruido, y la propuesta de
valor de la barrera es la parsimonia (un parámetro). B1 y B3 se reportan; cualquier conclusión que dependa de
ellos se marca como exploratoria.

## Métricas

- **Brier score** ponderado de P(cruzar antes de h), por umbral y horizonte.
- **Calibración:** PD de cruce media predicha vs observada; error medio por decil (pp), como en el TP.
- **AUC** por umbral y horizonte (informativo).

## Pruebas y criterio de éxito (fijados ahora)

- **C1 · Precisión en el rango observado.** Estimación con t = 0 a 6, evaluación h = 1 a 6.
  Éxito si el Brier medio de B2 (promedio sobre 3 umbrales × 6 horizontes) es ≤ 1,05 × el de M.
- **C2 · Extrapolación.** Estimación solo con t = 0 a 3 (se observan como máximo 3 meses hacia adelante);
  evaluación h = 4 a 6. Éxito si el Brier medio de B2 es menor que el de M. C no participa (no puede
  predecir horizontes que no observó).
- **Veredicto:**
  - C1 y C2 → "la barrera es útil para alertas tempranas".
  - Solo C2 → "útil solo para extrapolar horizontes".
  - Solo C1 → "tan buena como la matriz con un parámetro, pero sin ventaja al extrapolar".
  - Ninguno → "no útil: la matriz de transición es mejor para este uso".

## Expectativa previa (escrita antes de ver resultados)

Espero que **M gane en C1**: el EDA (script 03) mostró volatilidad que depende del nivel, vuelta a la media en
los extremos, saltos y ruido con autocorrelación negativa, y la matriz captura todo eso sin supuestos. En C2
no tengo una expectativa clara.

## Lo que este test NO prueba

La relación entre cruzar un umbral de `P_2` y caer en default (necesaria para la pérdida esperada de toda la
vida bajo IFRS 9). Eso requiere datos con fecha de default.

## Precisiones de implementación (agregadas antes de correr, commit aparte)

1. Las volatilidades (B1, B2, B3) se estiman **sin ponderar**, igual que el variograma del TP (son
   propiedades del movimiento del score). Las frecuencias (transiciones de M, tasas de C) y todas las
   métricas se calculan **ponderadas**, porque son probabilidades que tienen que valer para la población.
2. B1 en la ventana t = 0 a 3 se estima con el variograma de h = 2 y 3 (como en el TP se descarta h = 1 por
   el ruido); quedan dos puntos.
3. En M, una fila sin transiciones observadas se deja como "se queda en el mismo tramo".

## Desvíos

1. **(Antes de correr con datos reales.)** Al testear el código con paseos simulados, la corrección BGK de
   B2 subestima mucho el cruce con pocas fechas de monitoreo (a 1 mes: 0,98% contra 2,27% exacto; a 6 meses
   el error baja a ~1 pp). BGK es una aproximación para muchas fechas de monitoreo y acá hay de 1 a 6.
   **B2 se mantiene como modelo principal tal como se registró, y el veredicto se calcula con él.** Se agrega
   una variante secundaria **B2d**: mismo σ que B2, con la probabilidad EXACTA de cruce para monitoreo
   mensual (iteración numérica mes a mes; test contra simulación en `tests/test_alertas.py`). B2d se reporta
   aparte y cualquier conclusión que dependa de ella se marca como exploratoria. La decisión se toma solo
   con datos simulados, sin haber mirado ningún resultado sobre P_2.

2. **(Durante la corrida, sin efecto en los resultados.)** La primera ejecución se colgó: `np.isin` sobre los
   IDs de cliente (texto) es cuadrático. Se reemplazó por `pd.Index(...).isin(...)`, que da el mismo
   resultado. No se cambió ningún modelo, umbral, métrica ni criterio.

## Resultado (agregado después de correr)

- **Veredicto pre-registrado: "no útil: la matriz de transición es mejor para este uso".**
  C1: Brier de B2 = 1,069 × M (regla ≤ 1,05) → no cumple. C2: 1,082 × M (regla < 1) → no cumple.
- La expectativa previa (la matriz gana en C1) se cumplió.
- **Exploratorio:** B1 (σ del variograma, sin ruido) queda en 1,003 × M en C1 y 1,018 × M en C2. B2 exagera
  los cruces porque usa una σ que incluye ruido de medición que no se acumula. Elegir B2 como principal fue
  un error de diseño, visible con el script 03; se reporta así y **no** se reemplaza el veredicto. Confirmar B1
  exige un protocolo nuevo, registrado antes, evaluado sobre datos no mirados.
