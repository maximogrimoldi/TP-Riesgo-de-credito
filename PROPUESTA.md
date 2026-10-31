# ¿En qué dirección vive el riesgo de default?

TP de Riesgo de Crédito (UdeSA). Propuesta y estado al 31/10/2026.

> **En una frase:** el riesgo obvio entra en una línea. La borramos y buscamos si queda alguna pista
> de los que caen sin avisar.

---

## 1. La idea

Cada cliente es un vector: lo que hizo durante 6 meses con su tarjeta. Si todo el riesgo de default
estuviera repartido en muchas dimensiones, haría falta un modelo complejo para verlo. Si estuviera
concentrado en **una dirección**, alcanzaría con encontrarla.

El trabajo tiene dos partes:

1. **La dirección obvia.** Mostrar con álgebra lineal (SVD, Fisher, ángulos principales, Ridge y Lasso)
   que casi todo el riesgo está en una sola dirección: el **atraso**. Quien se atrasó el mes pasado
   probablemente se siga atrasando.
2. **La búsqueda.** Borrar esa dirección (proyectar sobre su complemento ortogonal) y buscar en lo que
   queda una señal de los **defaults silenciosos**: el 35% de los que caen nunca se habían atrasado.

**La pizca:** la segunda parte tiene respuesta medida, y no es la que esperábamos. Fuera del atraso no
hay otra *dirección*: un logit sobre lo que queda no ve nada. Pero sí queda señal *no lineal*, chica:
entre los silenciosos un boosting llega a AUC 0,62–0,66. Y el camino deja una lección geométrica:
proyectar sobre el complemento ortogonal borra la dirección para los modelos lineales, no la
información. Ortogonal es "sin correlación", no "independiente".

El foco es **riesgo, no rentabilidad**: qué información anticipa el default y cuánta se pierde al
comprimir los datos.

## 2. Datos

**UCI – Default of Credit Card Clients** (Yeh y Lien, 2009). 30.000 tarjetas de un banco de Taiwán,
abril a septiembre de 2005, default en octubre 2005. Licencia CC BY 4.0. Archivo:
`data/taiwan_credit_card.csv`.

Cada cliente se representa como un vector de **18 dimensiones**, 3 canales × 6 meses:

| Canal | Construcción |
|---|---|
| Atraso | `max(PAY_k, 0)`: meses de atraso (−2, −1 y 0 se tratan como "sin atraso") |
| Uso del límite | `BILL_AMT_k / LIMIT_BAL` |
| Pago | `log(1 + 100 · PAY_AMT_k / LIMIT_BAL)` |

## 3. Estructura

| Bloque | Qué se hace | Herramienta |
|---|---|---|
| **1. Los datos como matriz** | Rango efectivo, condicionamiento, columnas casi colineales | SVD |
| **2. Varianza contra riesgo** | Ángulo entre la dirección de máxima varianza (PC1) y la de máxima separación (Fisher); AUC al quedarse con k componentes; por qué el ángulo depende del escalado y Fisher no | PCA, autovalores generalizados |
| **3. Dónde se separan los grupos** | Ángulos principales entre el subespacio de buenos pagadores y el de morosos, contra un nulo al azar | SVD de `V₁ᵀV₂` |
| **4. Regularización como geometría** | Ridge como filtro sobre los valores singulares; Lasso como selección por esquinas de la bola L1 e inestabilidad con columnas colineales | Ridge, Lasso |
| **5. Borrar la dirección obvia** | Residualizar uso y pago sobre el atraso (`I − P` en el espacio de observaciones); mostrar que el logit pierde la señal y el boosting no, porque reconstruye el atraso; la pregunta de los silenciosos se responde dentro de ese grupo, donde el atraso es constante | Proyecciones `I − P`, boosting como contraste |
| **6. De la dirección a la PD** | Proyección sobre Fisher → probabilidad de default; calibración por deciles | Logística sobre 1 dimensión |

**Conclusión (con lo medido hasta ahora):** el riesgo lineal está en una dirección, el atraso, y tres
métodos la encuentran. Fuera de ella no hay otra dirección; queda señal no lineal chica (+0,034 de AUC
sobre el atraso). Los defaults silenciosos son poco predecibles, pero no del todo (AUC 0,62–0,66).

## 4. Lo que ya está medido

Todo lo que sigue se ejecutó. Scripts en `src/`, salidas en `resultados/`.

**Chequeo de viabilidad geométrica** (`src/viabilidad_geometria.py`, 20 splits estratificados 70/30):

| Bloque | Resultado | Estado |
|---|---|---|
| 1 | Rango efectivo 8,0 de 18 (bootstrap 7,9–8,1); número de condición 12,3 | ✅ |
| 2 | Fisher en 1D: AUC **0,751 ± 0,007**; logit con las 18 variables: **0,752 ± 0,007** | ✅ |
| 2 | Ángulo Fisher–logit: 6,9° (dos métodos, la misma dirección) | ✅ |
| 2 | Ángulo PC1–Fisher: 80° estandarizado, 87° con rangos, **57° con escalado robusto** | ⚠️ depende de la métrica |
| 2 | PCA con 1 componente: AUC 0,587. Con 2: 0,747 (el riesgo está en PC2) | ⚠️ la pérdida es solo de PC1 |
| 3 | Ángulos principales (k = 3): 2,7°, 5,6° y **77,7°**; nulo al azar p95: 9,4°; bootstrap del mayor: 75,8°–79,8° | ✅ |
| 6 | Calibración por deciles: error medio 2,35 pp (máximo 6 pp en el decil 9) | ⚠️ al límite |

Los resultados de los bloques 1 a 3 se mantienen con las tres variantes del canal de atraso: original,
binario y sin septiembre.

**Persistencia y regularización** (`src/chequeos_persistencia_regularizacion.py`):

| Qué | Resultado |
|---|---|
| Solo atraso de septiembre (1 variable) | AUC **0,698** (5-fold CV) |
| Canal atraso (6) / uso + pago (12) / todo (18) | 0,733 / 0,654 / 0,750 |
| Defaults silenciosos | 66,4% de los clientes nunca se atrasó; caen un 11,7%; son el **35,2% de los defaults** |
| AUC dentro de los nunca atrasados (uso + pago) | **0,570** |
| Ridge contra logit sin penalizar | 0,750 contra 0,747: no mejora la predicción |
| Peso de Ridge en la base de PCs | Concentrado en PC2 (0,43 contra 0,12 en PC1) |
| Camino de Lasso | Entran primero las 6 variables de atraso; con ellas solas, AUC 0,72 |
| Selección de Lasso en 50 bootstraps | Atraso: 90–100%. Uso (casi colineal): 0–22% |

**Bloque 5 y defaults silenciosos** (`src/silenciosos.py`, 5-fold CV):

| Qué | Logit | Boosting |
|---|---|---|
| Uso + pago, columnas de atraso quitadas | 0,654 | 0,719 |
| Uso + pago, **residualizados** sobre el atraso | **0,521** | **0,711** |
| Todo (18) | 0,750 | 0,772 |
| Silenciosos: uso + pago | 0,570 | 0,624 |
| Silenciosos: + códigos crudos, límite y demografía | 0,616 | 0,657 |

- El 0,711 **no es señal nueva**: el boosting predice "alguna vez atrasado" desde los residuos con AUC
  0,985. Reconstruye el atraso.
- Aporte genuino fuera del atraso: boosting con atraso 0,735 → con atraso + residuos 0,769 (**+0,034**).
- Por eso la medida limpia para los silenciosos es entrenar dentro del grupo (atraso constante).

**Qué es el código 0** (`src/codigos_pago.py`, meses de mayo a septiembre):

| Código | Resumen anterior en 0 | Pagó el total | Pago mediano / resumen | Default |
|---|---|---|---|---|
| −2 | 53% | 95% | 100% | 18,2% |
| −1 | 15% | 77% | 100% | 16,1% |
| 0 | 4% | 5% | 4,9% | 16,8% |
| 2 | 4% | 7% | 4,3% | 56,0% |

El 0 es **crédito rotativo al día**: tenía deuda, pagó el mínimo. Su default es como el de −1 y −2, así que
tratarlo como "sin atraso" está justificado y el 35% de silenciosos se sostiene. Si se excluye el 0
(solo −2 y −1), los silenciosos son el 11,1% de los defaults, pero eso mide otra cosa: clientes que nunca
financiaron deuda. El código 2 paga una fracción parecida al 0 y cae 56%: la diferencia está en el estado,
no en el monto pagado.

## 5. Supuestos y limitaciones (escribir en el TP)

1. **El hallazgo principal es en buena parte persistencia.** El atraso de septiembre solo hace casi el
   80% del trabajo. Por eso el TP no termina ahí: el bloque 5 existe para mirar más allá de lo obvio.
2. **La etiqueta no está definida** en la fuente original. No se sabe a cuántos días de atraso
   corresponde "default".
3. **El canal de atraso está codificado distinto en septiembre.** El código "1 mes de atraso" aparece
   3.688 veces en septiembre y casi nunca en los otros meses (28, 4, 2, 0, 0). Se reporta la robustez con
   las tres variantes.
4. **Hay códigos sin documentar:** −2 y 0 en el estado de pago, y algunos valores de educación y estado
   civil. Los de pago se infieren de los datos (sección 4): −2 sin uso, −1 pagó el total, 0 pagó el mínimo.
   Es una inferencia, no la definición del banco.
5. **No es representativo.** Default del 22%, un solo banco, un solo período, selección desconocida.
6. **El ángulo PC1–Fisher depende del escalado.** Se presenta como resultado: PCA depende de la
   métrica, el AUC de Fisher es invariante a transformaciones lineales invertibles.
7. **Fisher supone normalidad y covarianzas iguales.** Por eso se transforman las variables con colas
   pesadas (log en el pago).

## 6. Próximos pasos

1. Bloque 6 con contenido de crédito: escala de ratings sobre la proyección de Fisher con PD por grado,
   curva CAP y Gini, y qué parte de la exposición (límite) queda en los silenciosos.
2. Mejorar la calibración del bloque 6: probar splines sobre la proyección (el error del decil 9 sugiere
   que el log-odds no es lineal) antes que isotónica.
3. Dar una lectura de riesgo al bloque 3 (ángulos principales) o recortarlo; k = 3 es arbitrario.
4. En el bloque 2, apoyar la conclusión en el AUC por número de componentes, no en el ángulo PC1–Fisher.
5. Notebook único con los 6 bloques y un gráfico por bloque.
6. Verificar referencias antes de citarlas (Yeh y Lien 2009; bibliografía de PCA y LDA en scoring).
7. Redactar la consigna formal.

## 7. Historia del proyecto

- **Home Credit (Kaggle):** descartado. El historial venía de préstamos anteriores y la etiqueta del
  préstamo nuevo; la señal era débil.
- **Mora como opción barrera:** descartada. Un browniano necesita un puntaje continuo, y el de pago de
  personas es casi binario (σ = 0 en el 68% de los clientes). Ver `HANDOFF.md` y `src/viabilidad.py`.
- **Cadenas de Markov:** descartadas por típicas.
