# Resumen de resultados

Generado automáticamente por los scripts de `analisis/`. No editar a mano.

## 01 · Calidad de los datos

**Pregunta.** Antes de modelar: ¿los datos tienen errores, ruido, outliers o huecos que puedan sesgar los resultados? ¿Qué hay que limpiar y qué hay que dejar como está?

**Cómo.** Revisamos integridad, ruido agregado por AMEX, valores fuera de rango, faltantes, picos aislados, cómo medir el nivel actual, cobertura y deriva. Cada regla de limpieza se decide con evidencia; las que se aplican están en barrera/limpieza.py.


**1. Integridad del panel**


|  | valor |
|---|---|
| Filas duplicadas (cliente, fecha) | 0 |
| Clientes del panel sin etiqueta | 0 |
| Etiquetas sin datos en el panel | 0 |
| Clientes cuyo último resumen no es de marzo 2018 | 0 |
| Intervalos entre resúmenes > 45 días (%) | 8,51 |
| Intervalos entre resúmenes < 20 días (%) | 13,65 |


**2a. Ruido de AMEX: en variables enteras, todo valor cae en [k, k + 0,01)**


| variable entera | valores enteros distintos | % de valores en [k, k + 0,01) | parte decimal máxima |
|---|---|---|---|
| R_2 | 2 | 100 | 0,0100 |
| R_4 | 2 | 100 | 0,0100 |
| D_92 | 3 | 100 | 0,0100 |


**2b. Ruido en P_2: los valores 'mayores a 1' eran el tope + ruido**


|  | valor |
|---|---|
| Filas con P_2 crudo > 1 (%) | 2,5984 |
| Máximo crudo | 1,0100 |
| Filas con P_2 limpio > 1 (%) | 0 |
| Máximo limpio | 1 |
| Filas en el tope (P_2 limpio = 1) (%) | 2,5984 |
| Mínimo (el ruido solo suma: los negativos son reales) | -0,4590 |


**3. Valores extremos de P_2 (ya limpia): ¿errores o señal?**


| último P_2 | clientes | default real % |
|---|---|---|
| menor a 0 | 9.441 | 54,181 |
| 0 a 0,1 | 9.201 | 36,614 |
| 0,1 a 0,9 | 356.823 | 1,924 |
| 0,9 a 0,99 | 68.928 | 0,022 |
| 1 (tope) | 12.086 | 0,010 |


**4. Faltantes de P_2: ¿son al azar?**


| faltantes de P_2 | clientes | default real % |
|---|---|---|
| falta a veces | 16.071 | 3,87 |
| falta siempre | 2.434 | 1,00 |
| nunca falta | 440.408 | 1,66 |


**5. Picos aislados (sube y vuelve al mes siguiente)**


|  | valor |
|---|---|
| Filas con pico aislado (> 4 desvíos ida y vuelta) % | 0,036 |
| Clientes con al menos un pico % | 0,411 |


**6. ¿Cómo medir el nivel actual? (AUC, todos los clientes)**


| nivel actual medido como | AUC |
|---|---|
| último valor | 0,9167 |
| promedio últimos 3 | 0,9134 |
| mediana últimos 3 | 0,9113 |
| promedio exponencial (α = 0,6) | 0,9156 |


**7. Resúmenes no exactamente mensuales: ¿importa? (clientes de test)**


| tiempo medido | AUC logit (nivel, tendencia, volatilidad) | AUC barrera clásica (σ individual) | error calib. barrera clásica (pp) | volatilidad típica |
|---|---|---|---|---|
| por resumen | 0,9206 | 0,8402 | 4,9318 | 0,0350 |
| por calendario | 0,9206 | 0,8414 | 4,9345 | 0,0344 |


**8. Cobertura: historia disponible por cliente**


| historia disponible | clientes | % de clientes | default real % |
|---|---|---|---|
| sin ningún P_2 | 2.434 | 0,53 | 1,00 |
| 1 a 5 resúmenes | 28.066 | 6,12 | 2,77 |
| 6 a 12 resúmenes | 47.314 | 10,31 | 3,75 |
| 13 resúmenes | 381.099 | 83,04 | 1,47 |

- 9. Deriva: cambio del P_2 promedio de la población por mes: **-0,0032**

**Resumen de decisiones**


| tema | evidencia | decisión |
|---|---|---|
| Ruido de AMEX | En R_2, R_4, D_92 el 100% de los valores cae en [k, k + 0,01); en P_2, el 2,6% de las filas superaba 1 solo por ruido | Se quita: piso(100·x)/100 (resolución 0,01) |
| Valores negativos | Con P_2 < 0 cae el 54%; el ruido solo suma | Se conservan: son señal |
| Faltantes | Si a veces falta P_2, el default es 3,9% (vs 1,7%) | Se descartan las filas; se documenta el sesgo |
| Picos aislados | 0,04% de las filas | Se conservan: los saltos son parte del fenómeno |
| Nivel actual | El último valor ordena mejor (AUC 0,917) que promedios recientes | Se usa el último valor |
| Espaciado irregular | Medir en meses calendario cambia el AUC de la barrera clásica en 0,0012 | Se cuenta un mes por resumen (más simple, mismo resultado) |
| Cobertura | 6,1% tiene menos de 6 resúmenes y cae más | Comparaciones con 6+; la barrera borrosa se evalúa también con 1-5 |
| Deriva | El P_2 promedio baja 0,0032 por mes | Despreciable frente a la barrera borrosa; se documenta |


![ruido de AMEX, valores extremos y cobertura](figuras/01_calidad.png)


**Qué significa.**

- Los datos están íntegros: sin duplicados, todas las etiquetas tienen historia y todos los clientes terminan en marzo de 2018.
- AMEX sumó ruido Uniforme(0; 0,01) a todas las variables: en las que son enteras se ve sin ambigüedad. En P_2 producía valores apenas mayores a 1 (2,6% de las filas) que eran el tope de la escala. Lo quitamos; el costo es una resolución de 0,01, chica frente a un movimiento mensual de 0,037.
- Los valores negativos y los saltos NO se limpian: son justamente los clientes y los eventos que importan para el riesgo. Recortarlos sería borrar la señal.
- Que los resúmenes no sean exactamente mensuales no importa: medir en días reales cambia el AUC en 0,0012.
- Dos sesgos a declarar: los faltantes no son al azar y los clientes con poca historia caen más. Por eso la barrera borrosa también se evalúa sobre ellos.

---

## 02 · El subyacente

**Pregunta.** Para usar una opción necesitamos un 'precio' de cada persona: una variable mensual, continua, que se mueva y que esté relacionada con el default. ¿P_2 cumple?

**Cómo.** Miramos la estructura del panel de AMEX (resúmenes mensuales por cliente) y, para P_2, si es continua, si se mueve mes a mes y cuánto separa a los que caen de los que no.

- Clientes: **458.913**
- Resúmenes mensuales (filas): **5.531.451**
- Clientes con los 13 resúmenes: **84,1%**
- Días entre resúmenes (mediana): **31**
- Default en el archivo (submuestreado por Kaggle): **25,9%**
- Default real (pesando ×20 a los que no caen): **1,72%**
- P_2: resolución sin el ruido de AMEX: **0,01**
- P_2: faltantes: **0,83%**
- P_2: rango (percentil 1 a 99): **0 a 1**
- Clientes con P_2 constante (σ = 0, entre los de 2+ resúmenes): **0,97%**
- Cambio mensual típico de P_2 (desvío): **0,0500**
- AUC del último P_2 (solo, sin modelo): **0,917**

**Default real por decil del último P_2 (1 = más bajo)**


| decil de P_2 | P_2 desde | P_2 hasta | default real % |
|---|---|---|---|
| 1 | -0,460 | 0,260 | 24,023 |
| 2 | 0,270 | 0,390 | 8,903 |
| 3 | 0,400 | 0,490 | 4,694 |
| 4 | 0,500 | 0,590 | 2,159 |
| 5 | 0,600 | 0,680 | 0,810 |
| 6 | 0,690 | 0,760 | 0,273 |
| 7 | 0,770 | 0,830 | 0,101 |
| 8 | 0,840 | 0,880 | 0,041 |
| 9 | 0,890 | 0,940 | 0,025 |
| 10 | 0,950 | 1 | 0,015 |


![default por decil de P_2 y trayectorias típicas](figuras/02_subyacente.png)


**Qué significa.**

- Sin el ruido de AMEX, P_2 tiene una resolución de 0,01: frente a un movimiento mensual de casi 0,04 se puede tratar como continua. Casi no tiene faltantes y se mueve todos los meses: prácticamente ningún cliente la tiene constante. Es lo que faltaba en los datos de pagos sí/no.
- Sola, ordena muy bien el riesgo (AUC 0,92): el default real cae de forma monótona a lo largo de los deciles.
- Conclusión: P_2 puede jugar el papel del 'precio' de la opción, la salud crediticia del cliente. Limitación: es anónima; AMEX solo dice que pertenece al grupo de variables de pago.

---

## 03 · El movimiento

**Pregunta.** La opción supone que la salud crediticia camina al azar (browniano). ¿Es razonable para P_2? ¿Y de qué tamaño es el paso típico por mes (la volatilidad)?

**Cómo.** Variograma: medimos cuánto cambia P_2 en 1, 2, …, 12 meses. En un browniano la varianza del cambio crece en línea recta con el tiempo, y la pendiente es la volatilidad² por mes. Solo clientes de train con los 13 resúmenes completos.

- Clientes usados (train, 13 resúmenes): **266.672**

**Varianza del cambio de P_2 según el horizonte h (meses)**


| h | varianza | recta browniana | razón vs h=1 |
|---|---|---|---|
| 1 | 0,00237 | 0,00308 | 1 |
| 2 | 0,00422 | 0,00448 | 1,78335 |
| 3 | 0,00585 | 0,00587 | 2,46797 |
| 4 | 0,00736 | 0,00727 | 3,10616 |
| 5 | 0,00882 | 0,00866 | 3,72255 |
| 6 | 0,01018 | 0,01006 | 4,29927 |
| 7 | 0,01155 | 0,01146 | 4,87437 |
| 8 | 0,01290 | 0,01285 | 5,44693 |
| 9 | 0,01422 | 0,01425 | 6,00253 |
| 10 | 0,01557 | 0,01565 | 6,57204 |
| 11 | 0,01692 | 0,01704 | 7,14121 |
| 12 | 0,01846 | 0,01844 | 7,79199 |

- Ajuste lineal (R², h = 2 a 12): **0,9993**
- Volatilidad mensual s_diff = √pendiente: **0,0374**
- Ruido de medición (varianza que no se acumula): **0,00168**
- Curtosis en exceso de los cambios (normal = 0): **16,2**
- Cambios de más de 3 desvíos (normal = 0,27%): **2,24%**
- Correlación entre un cambio y el siguiente: **-0,100**

![variograma y distribución de los cambios mensuales](figuras/03_movimiento.png)


**Qué significa.**

- La varianza del cambio crece casi exactamente en línea recta con el horizonte (R² 0,999): en escalas de meses, P_2 se comporta como un browniano. Eso habilita la matemática de la opción.
- El paso típico es chico: s_diff = 0,037 por mes, con P_2 entre 0 y 1. Este número NO se ajusta a los defaults: es el movimiento real del puntaje, y es el que usa el modelo.
- Los cambios tienen colas pesadas (curtosis 16; los movimientos de más de 3 desvíos son 8 veces más frecuentes que en una normal): además del paseo al azar hay saltos.

---

## 04 · La barrera clásica

**Pregunta.** Si aplicamos la opción barrera como en Merton / Black-Cox, con la volatilidad histórica de cada cliente, ¿predice bien el default a 4 meses?

**Cómo.** Para cada cliente: nivel actual S0, tendencia mu y volatilidad sigma de su P_2. Calibramos la barrera (y un factor de escala de la volatilidad) por máxima verosimilitud en train y evaluamos en clientes de test que el modelo nunca vio. Comparamos con una regresión logística.

- Clientes con 6+ resúmenes (train / test): **299.792 / 128.621**

**Clientes de test**


|  | AUC | logloss | PD media predicha % | Default observado % | Error calibración pp |
|---|---|---|---|---|---|
| Logit (solo nivel) | 0,921 | 0,059 | 1,670 | 1,665 | 0,632 |
| Logit (nivel, tendencia, volatilidad) | 0,921 | 0,058 | 1,675 | 1,665 | 0,647 |
| Barrera clásica (σ individual) | 0,840 | 0,092 | 3,396 | 1,665 | 4,932 |
| Barrera clásica (σ común) | 0,919 | 0,059 | 1,672 | 1,665 | 0,378 |

- Barrera, σ individual: **B = -0,335; volatilidad = 4,40 × la histórica de cada cliente**
- Barrera, σ común: **B = -0,320; volatilidad común = 0,1823 por mes**
- σ común ÷ movimiento real de P_2 (s_diff del script 03): **4,9 veces**
- Correlación entre volatilidad y nivel: **-0,41**

**Dentro de cada decil de nivel: ¿más volatilidad = más default? (AUC > 0,5 = sí)**


| decil de nivel | default real % | σ mediana | AUC de σ |
|---|---|---|---|
| 1 | 25,222 | 0,062 | 0,595 |
| 2 | 9,107 | 0,044 | 0,521 |
| 3 | 4,514 | 0,038 | 0,490 |
| 4 | 1,998 | 0,035 | 0,485 |
| 5 | 0,744 | 0,034 | 0,517 |
| 6 | 0,250 | 0,033 | 0,549 |
| 7 | 0,095 | 0,032 | 0,548 |
| 8 | 0,040 | 0,031 | 0,539 |
| 9 | 0,026 | 0,030 | 0,551 |
| 10 | 0,015 | 0,027 | 0,574 |


![calibración de la barrera clásica contra el logit](figuras/04_barrera_clasica.png)


**Qué significa.**

- Con la volatilidad de cada cliente, la barrera ordena peor (AUC 0,84 contra 0,92 del logit) y exagera el riesgo de los peores deciles. La σ estimada con 13 meses es demasiado ruidosa para el papel que le da la fórmula (la distancia se mide en unidades de σ).
- Con una σ común para todos, la barrera casi iguala al logit (AUC 0,919) y calibra bien.
- Pero esa σ común es 4,9 veces el movimiento real de P_2. La opción necesita 'inventar' volatilidad para explicar los defaults: algo del riesgo no es movimiento. Eso motiva el modelo del script 05.
- Matiz: la volatilidad no es irrelevante. Dentro de cada decil de nivel predice un poco (AUC por encima de 0,5 en la mayoría), pero en el total queda tapada por el nivel, con el que está correlacionada.

---

## 05 · La barrera borrosa

**Pregunta.** Si separamos lo que el cliente se MUEVE (volatilidad real de P_2) de lo que NO SABEMOS sobre su umbral de quiebre (barrera borrosa), ¿la opción predice bien sin inventar volatilidad?

**Cómo.** Opción barrera down-and-in sobre P_2. Volatilidad = s_diff (script 03), fija, igual para todos y NO ajustada a los defaults. La barrera de cada cliente es incierta: B ~ Normal(B0, s_link²). Solo se calibran dos números en train: B0 (dónde está el borde en promedio) y s_link (cuán borroso es).

- Movimiento real de P_2, s_diff (del variograma, train): **0,0374 por mes**

**Clientes de test (horizonte de la etiqueta: 4 meses)**


|  | AUC | logloss | PD media predicha % | Default observado % | Error calibración pp |
|---|---|---|---|---|---|
| Logit (solo nivel) | 0,921 | 0,059 | 1,670 | 1,665 | 0,632 |
| Logit flexible (spline del nivel) | 0,921 | 0,058 | 1,677 | 1,665 | 0,107 |
| Barrera clásica (σ común) | 0,919 | 0,059 | 1,672 | 1,665 | 0,378 |
| Barrera borrosa | 0,921 | 0,058 | 1,694 | 1,665 | 0,309 |
| Barrera borrosa + tendencia | 0,920 | 0,058 | 1,687 | 1,665 | 0,307 |

- Parámetros de la barrera borrosa: **B0 = -0,095; borrosidad s_link = 0,275; movimiento s_diff = 0,0374/mes**
- ¿Por qué el AUC es idéntico al del logit (solo nivel)?: **ambos son funciones crecientes del nivel S0: ordenan igual por construcción**
- Incertidumbre del umbral (s_link): **0,275**
- Movimiento en 4 meses (s_diff·√4): **0,075**
- Parte de la incertidumbre total que es del umbral: **93%**

**Cobertura: la misma barrera (calibrada con 6+) sobre clientes con poca historia**


|  | AUC | logloss | PD media predicha % | Default observado % | Error calibración pp |
|---|---|---|---|---|---|
| clientes de test con 6+ resúmenes | 0,921 | 0,058 | 1,694 | 1,665 | 0,309 |
| clientes de test con 1 a 5 resúmenes | 0,835 | 0,105 | 2,667 | 2,786 | 0,726 |


**Barrera borrosa: PD predicha vs default observado por decil**


| decil de riesgo | predicho_% | observado_% |
|---|---|---|
| 1 | 0,016 | 0,017 |
| 2 | 0,035 | 0,024 |
| 3 | 0,067 | 0,038 |
| 4 | 0,137 | 0,096 |
| 5 | 0,317 | 0,262 |
| 6 | 0,766 | 0,755 |
| 7 | 1,799 | 1,967 |
| 8 | 4,077 | 4,561 |
| 9 | 9,390 | 9,057 |
| 10 | 27,459 | 25,505 |


![calibración y descomposición de la incertidumbre](figuras/05_barrera_borrosa.png)


![diagrama conceptual del modelo](figuras/05_idea.png)


**Qué significa.**

- El AUC de la barrera borrosa (0,921) es idéntico al del logit con el nivel por construcción: los dos ordenan a los clientes por P_2. Lo que distingue a los modelos es si las probabilidades son correctas (calibración), no el orden.
- En calibración, la barrera borrosa (error 0,31 pp por decil) mejora al logit lineal (0,63 pp) con solo dos parámetros y sin inventar volatilidad. Un logit flexible (spline) calibra todavía mejor (0,11 pp), pero no tiene interpretación ni horizonte.
- La incertidumbre del umbral (s_link = 0,27) es mucho mayor que lo que el cliente se mueve en 4 meses (0,07): el 93% de la incertidumbre es 'dónde está el borde'. Dos personas con el mismo P_2 caen en lugares distintos según cosas que P_2 no ve.
- Sumar la tendencia de cada cliente no ayuda: extrapolar una tendencia estimada con pocos meses agrega ruido.
- Funciona también con clientes de poca historia (AUC 0,835, PD 2,67% vs 2,79% observado): el modelo solo necesita el nivel actual, así que cubre al 99,5% de los clientes.
- El aporte no es predecir mejor: es interpretar. Separa movimiento de incertidumbre del umbral y, por ser un modelo de opciones, puede responder para cualquier horizonte (script 06).

---

## 06 · Los horizontes

**Pregunta.** La ventaja de un modelo de opciones es que el horizonte T es un insumo: calibrado una vez, debería servir para cualquier plazo. ¿Funciona si lo calibramos a 4 meses y lo usamos a 6, 8 y 10?

**Cómo.** Clientes con los 13 resúmenes. Calibramos todo con la historia completa (T = 4 meses) y después 'volvemos en el tiempo': usamos solo los primeros 11, 9 o 7 resúmenes, de modo que el default queda a 6, 8 o 10 meses. Los modelos de opciones solo cambian T; el logit no sabe del horizonte. Como techo, un logit reentrenado para cada horizonte.

- Clientes con 13 resúmenes completos: **381.099**

**PD media predicha (%) según el horizonte**


| modelo | 4 | 6 | 8 | 10 | default observado % |
|---|---|---|---|---|---|
| Barrera borrosa | 1,47 | 1,62 | 1,75 | 1,89 | 1,47 |
| Barrera clásica (σ común) | 1,45 | 3,39 | 5,87 | 8,67 | 1,47 |
| Digital borrosa | 1,47 | 1,54 | 1,58 | 1,66 | 1,47 |
| Logit calibrado a 4 meses (ignora T) | 1,47 | 1,46 | 1,43 | 1,41 | 1,47 |
| Logit reentrenado para cada horizonte (techo) | 1,47 | 1,48 | 1,47 | 1,47 | 1,47 |


**AUC según el horizonte**


| modelo | 4 | 6 | 8 | 10 |
|---|---|---|---|---|
| Barrera borrosa | 0,924 | 0,913 | 0,903 | 0,894 |
| Barrera clásica (σ común) | 0,922 | 0,904 | 0,887 | 0,863 |
| Digital borrosa | 0,924 | 0,913 | 0,903 | 0,894 |
| Logit calibrado a 4 meses (ignora T) | 0,924 | 0,913 | 0,903 | 0,894 |
| Logit reentrenado para cada horizonte (techo) | 0,924 | 0,913 | 0,903 | 0,894 |


**Error de calibración por decil (puntos porcentuales)**


| modelo | 4 | 6 | 8 | 10 |
|---|---|---|---|---|
| Barrera borrosa | 0,23 | 0,56 | 0,77 | 0,96 |
| Barrera clásica (σ común) | 0,28 | 3,16 | 6,43 | 9,79 |
| Digital borrosa | 0,23 | 0,52 | 0,60 | 0,66 |
| Logit calibrado a 4 meses (ignora T) | 0,61 | 0,84 | 0,88 | 0,93 |
| Logit reentrenado para cada horizonte (techo) | 0,61 | 0,69 | 0,66 | 0,66 |


![PD media y AUC según el horizonte, con una sola calibración](figuras/06_horizontes.png)


**Qué significa.**

- La barrera clásica, que necesitaba inflar la volatilidad, se desborda al alargar el plazo: a 10 meses predice 8,7% contra 1,5% observado. La volatilidad inventada se multiplica por √T, y además ordena peor.
- La barrera borrosa, calibrada una sola vez, sigue en escala (1,89% a 10 meses), con un error de calibración de 0,96 pp: parecido al del logit que ignora el horizonte (0,93 pp) y peor que el del logit reentrenado (0,66 pp). El AUC es idéntico en los tres por construcción: todos ordenan por P_2.
- La digital borrosa calibra mejor a plazos largos (0,66 pp): la barrera cuenta a quienes tocan fondo y se recuperan, y el default no es del todo absorbente.
- Límite honesto: en estos datos la etiqueta es siempre la misma (default al final), así que la tasa observada no crece con el horizonte y un logit que ignora T tampoco queda mal. El test descarta modelos que exageran, pero no alcanza para probar que la barrera acierta cómo crece el riesgo con el tiempo.

---

## 07 · Robustez

**Pregunta.** ¿Los resultados del script 05 se sostienen con otras particiones train/test y con otras variables como subyacente, o son una casualidad de P_2 y de un split?

**Cómo.** (a) Repetimos todo con 10 splits distintos (incluido el variograma). (b) Repetimos el modelo usando D_48, D_61, B_9 en lugar de P_2, orientadas para que alto = sano.


**(a) P_2 en 10 splits distintos**


|  | media | desvío | mínimo | máximo |
|---|---|---|---|---|
| AUC (logit = borrosa) | 0,9211 | 0,0008 | 0,9196 | 0,9221 |
| AUC barrera clásica | 0,9195 | 0,0008 | 0,9178 | 0,9202 |
| error calib. borrosa (pp) | 0,2706 | 0,0802 | 0,1650 | 0,4355 |
| error calib. logit (pp) | 0,6735 | 0,0701 | 0,5450 | 0,7806 |
| error calib. spline (pp) | 0,0894 | 0,0598 | 0,0201 | 0,1854 |
| s_diff | 0,0374 | 0,0000 | 0,0373 | 0,0374 |
| s_link | 0,2782 | 0,0037 | 0,2734 | 0,2833 |
| B0 | -0,1023 | 0,0065 | -0,1125 | -0,0931 |
| borrosa calibra mejor que logit | 1 | 0 | 1 | 1 |


**(b) Otras variables como subyacente (split base)**


| subyacente | AUC (logit = borrosa) | AUC barrera clásica | error calib. borrosa (pp) | error calib. logit (pp) | error calib. spline (pp) | s_diff | s_link | B0 | parte umbral % |
|---|---|---|---|---|---|---|---|---|---|
| P_2 | 0,921 | 0,919 | 0,309 | 0,632 | 0,107 | 0,037 | 0,275 | -0,095 | 93,118 |
| D_48 | 0,884 | 0,874 | 0,382 | 0,267 | 0,344 | 0,052 | 0,478 | -1,581 | 95,425 |
| D_61 | 0,860 | 0,843 | 0,497 | 0,422 | 0,430 | 0,072 | 0,541 | -1,797 | 93,386 |
| B_9 | 0,832 | 0,830 | 0,888 | 1,129 | 0,509 | 0,051 | 0,626 | -1,647 | 97,460 |


![descomposición de la incertidumbre por subyacente y calibración por split](figuras/07_robustez.png)


**Qué significa.**

- En 10 splits los parámetros son estables (s_link entre 0,273 y 0,283; s_diff = 0,0374) y la barrera borrosa calibra mejor que el logit lineal en 10 de 10. El logit flexible sigue calibrando mejor que ambos.
- Con otras variables como subyacente, la incertidumbre del umbral explica siempre más del 93% del total: el mensaje central no es una particularidad de P_2.
- En calibración contra el logit lineal, la barrera borrosa gana con P_2, B_9 y pierde con D_48, D_61: esa ventaja depende del subyacente.
- P_2 es la variable que mejor ordena el riesgo de las probadas, por eso es el subyacente del TP.
