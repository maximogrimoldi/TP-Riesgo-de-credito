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


**6. ¿Cómo medir el nivel actual? (AUC, clientes de train)**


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

**Cómo.** Miramos la estructura del panel de AMEX (resúmenes mensuales por cliente) y, para P_2, si es continua, si se mueve mes a mes y cuánto separa a los que caen de los que no. Después, si además del nivel importa la tendencia: a igual nivel, ¿caen más los que vienen bajando?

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

- Clientes con 6+ resúmenes: **428.413**
- Tendencia mediana (por mes), cayeron / no cayeron: **-0,0071 / 0,0008**

**A igual nivel: default real según el rumbo de los últimos 3 meses (bajó/subió más de 0,05; AUC > 0,5 = bajar predice default)**


| decil de nivel | default real % | bajó % | estable % | subió % | AUC del cambio en 3 meses | AUC de la tendencia (13 meses) |
|---|---|---|---|---|---|---|
| 1 | 25,222 | 33,982 | 18,727 | 19,045 | 0,620 | 0,663 |
| 2 | 9,107 | 11,279 | 8,497 | 7,734 | 0,550 | 0,591 |
| 3 | 4,514 | 5,093 | 4,459 | 3,935 | 0,535 | 0,558 |
| 4 | 1,998 | 1,988 | 1,998 | 2,011 | 0,509 | 0,522 |
| 5 | 0,744 | 0,832 | 0,696 | 0,873 | 0,505 | 0,498 |
| 6 | 0,250 | 0,250 | 0,227 | 0,367 | 0,476 | 0,451 |
| 7 | 0,095 | 0,072 | 0,092 | 0,133 | 0,463 | 0,432 |
| 8 | 0,040 | 0,033 | 0,037 | 0,059 | 0,457 | 0,418 |
| 9 | 0,026 | 0,022 | 0,022 | 0,047 | 0,468 | 0,391 |
| 10 | 0,015 | 0,015 | 0,014 | 0,017 | 0,478 | 0,429 |

- Decil 1: default de los que bajaron ÷ los que subieron: **1,8 veces**

![default por decil de P_2 y trayectorias típicas](figuras/02_subyacente.png)


![default por decil de nivel según el rumbo reciente](figuras/02_tendencia.png)


**Qué significa.**

- Sin el ruido de AMEX, P_2 tiene una resolución de 0,01: frente a un movimiento mensual de casi 0,04 se puede tratar como continua. Casi no tiene faltantes y se mueve todos los meses: prácticamente ningún cliente la tiene constante. Es lo que faltaba en los datos de pagos sí/no.
- Sola, ordena muy bien el riesgo (AUC 0,92): el default real cae de forma monótona a lo largo de los deciles.
- La tendencia importa, pero solo cerca del borde. En el peor decil de nivel, los que bajaron más de 0,05 en 3 meses caen 1,8 veces más que los que subieron (34% contra 19%), y el efecto se apaga hasta el decil 3. Del decil 4 en adelante no hay diferencia, y en los deciles altos hasta se invierte levemente (con tasas de default de décimas de punto). El nivel separa muchísimo más (de 25% a 0,015%), así que en el total la tendencia agrega poco y el modelo usa solo el nivel (script 05). Lo que queda sin usar está en los clientes más riesgosos.
- Conclusión: P_2 puede jugar el papel del 'precio' de la opción, la salud crediticia del cliente. Limitación: es anónima; AMEX solo dice que pertenece al grupo de variables de pago.

---

## 03 · El movimiento

**Pregunta.** La opción supone que la salud crediticia camina al azar (browniano). ¿Es razonable para P_2? ¿Y de qué tamaño es el paso típico por mes (la volatilidad)?

**Cómo.** Variograma: medimos cuánto cambia P_2 en 1, 2, …, 12 meses. En un browniano la varianza del cambio crece en línea recta con el tiempo, y la pendiente es la volatilidad² por mes. Solo clientes de train con los 13 resúmenes completos. Al final, si el paso es el mismo en todos los niveles de P_2 (el modelo usa una sola volatilidad para todos).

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

**Movimiento de P_2 según el nivel del que parte**


| nivel de P_2 al partir | filas | cambio medio a 1 mes | σ mensual | σ ÷ s_diff |
|---|---|---|---|---|
| menor a 0 | 19.543 | 0,0178 | 0,0489 | 1,3075 |
| 0 a 0,1 | 26.320 | 0,0084 | 0,0547 | 1,4652 |
| 0,1 a 0,2 | 49.753 | 0,0034 | 0,0593 | 1,5872 |
| 0,2 a 0,3 | 102.605 | 0,0020 | 0,0600 | 1,6064 |
| 0,3 a 0,4 | 191.743 | -0,0001 | 0,0568 | 1,5195 |
| 0,4 a 0,5 | 261.033 | -0,0006 | 0,0540 | 1,4461 |
| 0,5 a 0,6 | 301.373 | -0,0007 | 0,0502 | 1,3428 |
| 0,6 a 0,7 | 326.366 | 0,0003 | 0,0430 | 1,1520 |
| 0,7 a 0,8 | 369.379 | 0,0012 | 0,0352 | 0,9429 |
| 0,8 a 0,9 | 509.396 | -0,0004 | 0,0297 | 0,7945 |
| 0,9 a 1 | 435.402 | -0,0062 | 0,0259 | 0,6934 |
| 1 (tope) | 73.807 | -0,0102 | 0,0235 | 0,6277 |

- σ mensual en la zona de la barrera (P_2 < 0,2): **0,0561**
- σ en esa zona ÷ s_diff: **1,5 veces**

![variograma y distribución de los cambios mensuales](figuras/03_movimiento.png)


![volatilidad de P_2 según el nivel](figuras/03_nivel.png)


**Qué significa.**

- La varianza del cambio crece casi exactamente en línea recta con el horizonte (R² 0,999): en escalas de meses, P_2 se comporta como un browniano. Eso habilita la matemática de la opción.
- El paso típico es chico: s_diff = 0,037 por mes, con P_2 entre 0 y 1. Este número NO se ajusta a los defaults: es el movimiento real del puntaje, y es el que usa el modelo.
- Los cambios tienen colas pesadas (curtosis 16; los movimientos de más de 3 desvíos son 8 veces más frecuentes que en una normal): además del paseo al azar hay saltos.
- El paso no es igual en todos los niveles: cerca del borde (P_2 < 0,2) es 0,056 por mes, 1,5 veces la s_diff común, y cerca del tope es menor. La volatilidad única es una simplificación; el script 05 mide si cambia las conclusiones.
- Además hay algo de vuelta a la media en los extremos: desde P_2 < 0 el cambio medio es +0,018 por mes y desde el tope, -0,010. En el medio, donde está casi toda la población, el cambio medio es prácticamente cero, como supone el modelo.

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

**Pregunta.** Si separamos lo que el cliente se MUEVE (volatilidad real de P_2) de lo que NO SABEMOS sobre su umbral de quiebre (barrera borrosa), ¿la opción predice bien sin inventar volatilidad? ¿Y aporta algo más que una curva bien elegida sobre P_2?

**Cómo.** Opción barrera down-and-in sobre P_2. Volatilidad = s_diff (script 03), fija, igual para todos y NO ajustada a los defaults. La barrera de cada cliente es incierta: B ~ Normal(B0, s_link²). Solo se calibran dos números en train: B0 (dónde está el borde en promedio) y s_link (cuán borroso es). La comparamos con un logit y con un probit sobre el nivel, que tienen también dos parámetros pero ninguna opción detrás.

- Movimiento real de P_2, s_diff (del variograma, train): **0,0374 por mes**

**Clientes de test (horizonte de la etiqueta: 4 meses)**


|  | AUC | logloss | PD media predicha % | Default observado % | Error calibración pp |
|---|---|---|---|---|---|
| Logit (solo nivel) | 0,921 | 0,059 | 1,670 | 1,665 | 0,632 |
| Probit (solo nivel) | 0,921 | 0,058 | 1,672 | 1,665 | 0,232 |
| Logit flexible (spline del nivel) | 0,921 | 0,058 | 1,677 | 1,665 | 0,107 |
| Barrera clásica (σ común) | 0,919 | 0,059 | 1,672 | 1,665 | 0,378 |
| Barrera borrosa | 0,921 | 0,058 | 1,694 | 1,665 | 0,309 |
| Barrera borrosa + tendencia | 0,920 | 0,058 | 1,687 | 1,665 | 0,307 |

- Parámetros de la barrera borrosa: **B0 = -0,095; borrosidad s_link = 0,275; movimiento s_diff = 0,0374/mes**
- ¿Por qué el AUC es idéntico al del logit y al del probit?: **los tres son funciones crecientes del nivel S0: ordenan igual por construcción**
- Correlación entre las PD de la barrera borrosa y del probit (test): **0,99999**
- Incertidumbre del umbral (s_link): **0,275**
- Movimiento en 4 meses (s_diff·√4): **0,075**
- Parte de la incertidumbre total que es del umbral: **93%**

**Perfil: el ajuste casi no cambia con la volatilidad que se fije (B0 y s_link se recalibran)**


| volatilidad fija | volatilidad mensual | s_link | parte del umbral % | logloss train | logloss test |
|---|---|---|---|---|---|
| 0,25 × s_diff | 0,00934 | 0,27891 | 99,55330 | 0,05791 | 0,05803 |
| 0,50 × s_diff | 0,01868 | 0,27818 | 98,22771 | 0,05791 | 0,05803 |
| 1 × s_diff | 0,03737 | 0,27490 | 93,11821 | 0,05791 | 0,05803 |
| 2 × s_diff | 0,07473 | 0,25858 | 74,95643 | 0,05793 | 0,05805 |
| 3 × s_diff | 0,11210 | 0,22172 | 49,44348 | 0,05798 | 0,05810 |
| 5 × s_diff | 0,18683 | 0,00000 | 0,00000 | 0,05836 | 0,05872 |

- Rango de volatilidades con ajuste a menos de 0,1% del mejor: **0,25 × s_diff a 2 × s_diff (parte del umbral: 75% a 100%)**
- Parte de la PD media que ya está en T = 0 (no depende del horizonte): **65%**

**Sensibilidad: la misma barrera borrosa con la volatilidad de la zona donde está el borde**


|  | σ mensual | B0 | s_link | parte del umbral % | AUC | Error calibración pp |
|---|---|---|---|---|---|---|
| σ común (s_diff) | 0,037 | -0,095 | 0,275 | 93,118 | 0,921 | 0,309 |
| σ de la zona baja (P_2 < 0,2) | 0,056 | -0,124 | 0,269 | 85,164 | 0,921 | 0,311 |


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


![el movimiento real del cliente contra la incertidumbre del borde, a escala](figuras/05_idea.png)


**PD media predicha vs default observado por nivel de P_2 (incluye la cola)**


| nivel de P_2 | clientes | % de la población | observado % | Barrera borrosa | Probit (solo nivel) | Logit (solo nivel) | Logit flexible (spline del nivel) |
|---|---|---|---|---|---|---|---|
| < −0,1 | 1.021 | 0,08 | 59,95 | 68,49 | 67,12 | 78,85 | 65,54 |
| −0,1 a 0 | 1.753 | 0,17 | 50,79 | 51,46 | 50,24 | 60,07 | 54,34 |
| 0 a 0,1 | 2.600 | 0,32 | 38,14 | 37,49 | 36,53 | 41,66 | 35,75 |
| 0,1 a 0,2 | 4.093 | 0,80 | 22,44 | 25,21 | 24,60 | 25,61 | 21,33 |
| 0,2 a 0,3 | 6.485 | 1,85 | 13,65 | 15,18 | 14,85 | 13,88 | 13,44 |
| 0,3 a 0,5 | 21.818 | 10,41 | 6,03 | 5,76 | 5,68 | 4,89 | 6,22 |
| 0,5 a 0,7 | 27.768 | 22,76 | 1,31 | 1,23 | 1,24 | 1,20 | 1,27 |
| > 0,7 | 63.083 | 63,61 | 0,08 | 0,11 | 0,11 | 0,20 | 0,09 |


**Qué significa.**

- El AUC de la barrera borrosa (0,921) es idéntico al del logit y al del probit por construcción: los tres ordenan a los clientes por P_2. Lo que los distingue es la calibración.
- La barrera borrosa calibra mejor que el logit lineal (0,31 contra 0,63 pp por decil), pero NO mejor que un probit sobre el nivel (0,23 pp en este split; en 10 splits empatan, script 07), que tiene los mismos dos parámetros y ninguna opción detrás. Sus predicciones tienen correlación 0,99999: a 4 meses, la barrera borrosa ES casi exactamente un probit. Su ventaja sobre el logit viene de la forma de la curva (normal en lugar de logística), no de la opción. El spline calibra mejor que todos (0,11 pp).
- Con la volatilidad fijada en el movimiento real de P_2, la incertidumbre del umbral (s_link = 0,27) es mucho mayor que lo que el cliente se mueve en 4 meses (0,07): el 93% sería 'dónde está el borde'. Pero los datos no deciden esa división: fijando la volatilidad entre 0,25 × s_diff y 2 × s_diff, el ajuste es prácticamente el mismo y la parte del umbral va de 75% a 100%. El 93% es una consecuencia de usar la volatilidad observada, no una medición. Lo que sí muestran los datos es que a 4 meses la dinámica no hace falta: el mejor ajuste se logra con la volatilidad más chica probada (0,25 × s_diff).
- Coherente con eso, el 65% de la PD media ya está en T = 0: son clientes cuya barrera, para el modelo, ya quedó por encima de su nivel actual. Esa parte no cambia con el horizonte.
- Usar la volatilidad de la zona baja (0,056 por mes, donde P_2 se mueve más) tampoco cambia el ajuste: el umbral explicaría el 85% y el error de calibración queda en 0,31 pp.
- Sumar la tendencia de cada cliente no ayuda en el total: aunque en el peor decil de nivel informa (script 02), extrapolarla en línea recta con una pendiente estimada con pocos meses agrega ruido.
- Funciona también con clientes de poca historia (AUC 0,835, PD 2,67% vs 2,79% observado): el modelo solo necesita el nivel actual, así que cubre al 99,5% de los clientes.
- En la cola sigue al probit: con P_2 < −0,1 predice 68% contra 67% del probit y 60% observado (el logit, 79%). Comparte con el probit una sobreestimación en ese extremo, que es el 0,08% de la población.
- La idea de un umbral incierto con distribución normal no es nueva: es la interpretación original del probit (Bliss, 1934: cada individuo tiene un umbral de tolerancia y 'cae' si lo supera). Lo que agrega la opción es el movimiento del cliente y el horizonte, y eso es justamente lo que estos datos no identifican.
- Qué aporta entonces: predice igual que un probit, de forma robusta (splits, subyacentes, poca historia, cola). Lo que agrega es una regla en unidades del score: en 4 meses el cliente se mueve 0,07, frente a 0,27 de incertidumbre sobre su borde. A corto plazo, el riesgo es dónde está cada cliente y no cuánto se mueve. Y da una PD coherente para cualquier horizonte, que acá queda como supuesto explícito porque no se puede validar.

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


**Barrera borrosa: parte de la PD media que no depende del horizonte**


| horizonte (meses) | % de la PD que ya está en T = 0 |
|---|---|
| 4 | 65 |
| 6 | 58 |
| 8 | 53 |
| 10 | 48 |


![PD media y AUC según el horizonte, con una sola calibración](figuras/06_horizontes.png)


**Qué significa.**

- La barrera clásica, que necesitaba inflar la volatilidad, se desborda al alargar el plazo: a 10 meses predice 8,7% contra 1,5% observado. La volatilidad inventada se multiplica por √T, y además ordena peor.
- La barrera borrosa no se desborda (1,89% a 10 meses, error de calibración 0,96 pp, parecido al del logit que ignora el horizonte: 0,93 pp). Pero no es porque acierte cómo crece el riesgo: entre el 48% y el 65% de su PD ya está en T = 0 y no depende del plazo, así que crece poco con el horizonte y se comporta parecido al logit.
- La digital borrosa calibra algo mejor a plazos largos (0,66 pp), por la misma razón: crece todavía menos con T.
- Límite: este test no puede validar la estructura temporal. Al recortar la historia, la etiqueta sigue siendo 'default en los 4 meses posteriores a marzo de 2018', y todos los clientes sobrevivieron hasta entonces. El modelo predice 'tocar el borde en cualquier momento antes de T'; lo observado es 'caer en una ventana al final, habiendo sobrevivido antes'. Por eso la tasa observada no cambia con el horizonte. El test descarta modelos que exageran (la clásica), pero no prueba nada sobre la barrera borrosa.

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
| error calib. probit (pp) | 0,2565 | 0,0730 | 0,1225 | 0,3775 |
| error calib. spline (pp) | 0,0894 | 0,0598 | 0,0201 | 0,1854 |
| s_diff | 0,0374 | 0,0000 | 0,0373 | 0,0374 |
| s_link | 0,2782 | 0,0037 | 0,2734 | 0,2833 |
| B0 | -0,1023 | 0,0065 | -0,1125 | -0,0931 |
| borrosa calibra mejor que logit | 1 | 0 | 1 | 1 |
| borrosa calibra mejor que probit | 0,4000 | 0,5164 | 0 | 1 |


**(b) Otras variables como subyacente (split base)**


| subyacente | AUC (logit = borrosa) | AUC barrera clásica | error calib. borrosa (pp) | error calib. logit (pp) | error calib. probit (pp) | error calib. spline (pp) | s_diff | s_link | B0 | parte umbral % |
|---|---|---|---|---|---|---|---|---|---|---|
| P_2 | 0,921 | 0,919 | 0,309 | 0,632 | 0,232 | 0,107 | 0,037 | 0,275 | -0,095 | 93,118 |
| D_48 | 0,884 | 0,874 | 0,382 | 0,267 | 0,384 | 0,344 | 0,052 | 0,478 | -1,581 | 95,425 |
| D_61 | 0,860 | 0,843 | 0,497 | 0,422 | 0,524 | 0,430 | 0,072 | 0,541 | -1,797 | 93,386 |
| B_9 | 0,832 | 0,830 | 0,888 | 1,129 | 1,206 | 0,509 | 0,051 | 0,626 | -1,647 | 97,460 |


![descomposición de la incertidumbre por subyacente y calibración por split](figuras/07_robustez.png)


**Qué significa.**

- En 10 splits los parámetros son estables (s_link entre 0,273 y 0,283; s_diff = 0,0374). La barrera borrosa calibra mejor que el logit lineal en 10 de 10, pero mejor que el probit solo en 4 de 10 (error medio 0,27 contra 0,26 pp). El spline calibra mejor que todos.
- Con otras variables, fijando la volatilidad en la observada, el umbral explica siempre más del 93%. Es el mismo patrón que con P_2, pero hereda la misma limitación: la división sale de fijar la volatilidad, no la deciden los datos (script 05). Lo robusto es que en todas las variables el movimiento observado en 4 meses es chico frente a la dispersión que hace falta para explicar los defaults.
- En calibración contra el logit lineal, la barrera borrosa gana con P_2, B_9 y pierde con D_48, D_61: esa ventaja depende del subyacente.
- P_2 es la variable que mejor ordena el riesgo de las probadas, por eso es el subyacente del TP.

---

## 08 · La barrera como alerta temprana

**Pregunta.** Un banco fija un umbral de acción sobre el score (reducir límite, cobranza preventiva, Stage 2). ¿La fórmula de primer paso de un browniano predice la probabilidad de que cada cliente cruce ese umbral en 1 a 6 meses tan bien como una matriz de transición? ¿Extrapola mejor a horizontes no observados? Acá la barrera es CONOCIDA: la fija el banco.

**Cómo.** Protocolo pre-registrado (PROTOCOLO_08.md, commiteado antes de correr). Clientes con 13 resúmenes. Se estima con clientes de train y resúmenes 1 a 7; se evalúa en clientes de test desde el resumen 7 hacia adelante (fuera de muestra y fuera de tiempo). Umbrales: percentiles 10, 20 y 30 de P_2. C1: precisión a 1-6 meses. C2: se estima solo con 4 resúmenes y se predice a 4-6 meses.

- Clientes con 13 resúmenes (train / test): **266.672 / 114.427**
- Umbrales de acción (P_2): **p10 = 0,46 · p20 = 0,58 · p30 = 0,66**
- σ observada / σ variograma (ventana 1-7): **0,0480 / 0,0367**

**C1 · Brier score × 1000 (más bajo = mejor)**


| Brier (prom. 3 umbrales) · horizonte | 1 | 2 | 3 | 4 | 5 | 6 | media |
|---|---|---|---|---|---|---|---|
| B2 · browniano BGK (principal) | 15,10 | 26,78 | 35,32 | 42,64 | 49,33 | 55,28 | 37,41 |
| B2d · browniano exacto mensual | 15,50 | 27,23 | 35,81 | 43,15 | 49,84 | 55,80 | 37,89 |
| B1 · browniano σ variograma | 14,69 | 25,67 | 33,40 | 39,98 | 45,92 | 51,05 | 35,12 |
| B3 · browniano σ por nivel | 15,21 | 26,91 | 35,45 | 42,69 | 49,23 | 54,99 | 37,41 |
| M · matriz de transición | 14,81 | 25,86 | 33,40 | 39,86 | 45,60 | 50,49 | 35,00 |
| C · cohorte empírica | 14,81 | 25,89 | 33,41 | 39,88 | 45,58 | 50,38 | 34,99 |


**C1 · Error de calibración por decil (pp, prom. 3 umbrales)**


| error de calibración (pp) · horizonte | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| B2 · browniano BGK (principal) | 1,07 | 1,98 | 2,87 | 3,53 | 4,23 | 4,93 |
| B2d · browniano exacto mensual | 1,42 | 2,28 | 3,14 | 3,81 | 4,50 | 5,17 |
| B1 · browniano σ variograma | 0,69 | 1,34 | 1,82 | 2,10 | 2,34 | 2,63 |
| B3 · browniano σ por nivel | 1,13 | 2,16 | 2,98 | 3,57 | 4,14 | 4,68 |
| M · matriz de transición | 0,10 | 0,13 | 0,27 | 0,45 | 0,65 | 0,92 |
| C · cohorte empírica | 0,12 | 0,29 | 0,32 | 0,49 | 0,52 | 0,53 |


**C1 · Probabilidad media de cruce a 6 meses: predicha vs observada**


| a 6 meses | observado % · p10 | observado % · p20 | observado % · p30 | predicho % · p10 | predicho % · p20 | predicho % · p30 |
|---|---|---|---|---|---|---|
| B2 · browniano BGK (principal) | 4,30 | 7,01 | 9,41 | 6,49 | 10,92 | 15,26 |
| B2d · browniano exacto mensual | 4,30 | 7,01 | 9,41 | 6,69 | 11,22 | 15,68 |
| B1 · browniano σ variograma | 4,30 | 7,01 | 9,41 | 4,55 | 7,82 | 10,88 |
| B3 · browniano σ por nivel | 4,30 | 7,01 | 9,41 | 6,93 | 10,21 | 12,98 |
| M · matriz de transición | 4,30 | 7,01 | 9,41 | 4,73 | 7,83 | 10,81 |
| C · cohorte empírica | 4,30 | 7,01 | 9,41 | 4,04 | 6,57 | 8,87 |


**C2 · Brier score × 1000, extrapolando (estimado con 4 resúmenes)**


| Brier (prom. 3 umbrales) · horizonte | 4 | 5 | 6 | media |
|---|---|---|---|---|
| B2 · browniano BGK (principal) | 42,60 | 49,28 | 55,22 | 49,03 |
| B2d · browniano exacto mensual | 43,10 | 49,78 | 55,73 | 49,54 |
| B1 · browniano σ variograma | 40,34 | 46,39 | 51,64 | 46,12 |
| B3 · browniano σ por nivel | 42,62 | 49,15 | 54,90 | 48,89 |
| M · matriz de transición | 39,86 | 45,59 | 50,46 | 45,30 |


**Criterios pre-registrados (modelo principal B2 contra la matriz M)**


| criterio pre-registrado | B2 (Brier×1000) | M (Brier×1000) | B2 ÷ M | regla | cumple |
|---|---|---|---|---|---|
| C1 · precisión | 37,408 | 35,003 | 1,069 | B2 ≤ 1,05 × M | no |
| C2 · extrapolación | 49,033 | 45,302 | 1,082 | B2 < M | no |

- VEREDICTO (según el protocolo): **no útil: la matriz de transición es mejor para este uso**
- Exploratorio · B2d ÷ M en C1 y C2: **1,082 y 1,094**

![probabilidad de cruzar un umbral de acción: barrera contra matriz de transición](figuras/08_alertas.png)


**Qué significa.**

- Veredicto pre-registrado: no útil: la matriz de transición es mejor para este uso. En C1, el Brier de la barrera principal (B2) es 1,07 veces el de la matriz de transición (regla: ≤ 1,05). En C2, extrapolando a 4-6 meses con solo 4 resúmenes, es 1,08 veces (regla: < 1).
- El mejor modelo en C1 es C · cohorte empírica. La expectativa escrita antes de correr era que la matriz ganara en C1 y así fue.
- Exploratorio (no cuenta para el veredicto): con la probabilidad exacta para monitoreo mensual (B2d), la razón contra la matriz es 1,08 en C1 y 1,09 en C2.
- Exploratorio, y es lo más importante para lo que sigue: la barrera con la volatilidad del variograma (B1, sin el ruido de medición) casi empata con la matriz: 1,003 en C1 y 1,018 en C2, con un solo parámetro contra una matriz de 100 a 150 valores. B2 exagera los cruces porque su σ incluye ruido que no se acumula (el script 03 ya lo mostraba): elegirla como principal fue un error de diseño del protocolo. Pero el veredicto se respeta: confirmar B1 requiere un test nuevo, registrado antes, sobre datos que no se hayan mirado.
- Este test valida (o no) la dinámica del score para un umbral que fija el banco. No dice nada de la relación entre cruzar un umbral y caer en default, que para provisiones de toda la vida (IFRS 9) necesitaría datos con fecha de default.
