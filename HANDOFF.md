# Handoff: TP de Riesgo de Crédito, "La mora como opción barrera"

Fecha del resumen: 30/10/2026. Idioma de trabajo: español (Argentina).
Este documento resume en qué estado estamos para que puedas continuar sin releer la conversación.

> **Actualización 31/10/2026:** la opción barrera se retoma con datos de **AMEX Default Prediction** (Kaggle),
> que tiene una variable mensual continua (`P_2`) para usar como subyacente.
>
> **Actualización 30/10/2026:** los datos cambiaron a **UCI Default of Credit Card Clients (Taiwán)**.
> Home Credit se descartó tras el chequeo de viabilidad (historial y etiqueta de productos distintos, señal débil).
> Las secciones 2, 4.2, 5.1–5.2, 8 y 9 de abajo se refieren a Home Credit y quedan como registro.
> Estado y resultados actuales: ver `README.md`.

---

## 1. Objetivo

Armar nosotros una consigna de TP que involucre **datos reales** y resolverla. El tema elegido: estimar la **probabilidad de mora** de un cliente a partir de su historial de pagos, tratando la mora como una **opción digital down-and-in** (barrera). La consigna del curso pide mirar **riesgo, no rentabilidad**. La idea es acotada a propósito: el usuario pidió explícitamente algo asequible y no "irse por las ramas".

## 2. Estado actual (resumen honesto)

| Ítem | Estado |
|---|---|
| Idea y marco teórico | Escritos (documento "La mora como opción barrera", ver sección 3) |
| Fórmula cerrada del browniano | **Verificada numéricamente**: con d = 25, T = 12 reproduce 1,1% / 7,1% / 26,0% / 36,7% (clientes A–D) |
| Datos (Home Credit) | **No descargados. Ningún CSV disponible todavía** |
| Código | **Nada escrito todavía** |
| Resultados | **Ninguno**. Todo lo que figura como "esperado" es hipótesis |
| Consigna formal | Sin redactar; depende del chequeo de viabilidad |

Sobre los datos: el usuario creó una cuenta en Kaggle y está logueada en su Chrome. La página de datos de la competencia *Home Credit Default Risk* pide **unirse a la competencia (aceptar las reglas)** para ver y bajar archivos. Esa aceptación no se hizo. Se le pidió confirmación explícita y no se avanzó con el clic. Después el usuario dijo que subiría el zip, pero **no llegó nada** (el workspace estaba vacío). El zip completo pesa unos 700 MB comprimido (2,68 GB descomprimido), así que probablemente no entre en el chat. Las descargas de Chrome van a la carpeta Descargas del usuario, no al workspace.

## 3. La idea (versión fiel al documento original)

- Subyacente: un **puntaje de "salud crediticia"** construido con los pagos del cliente (por ejemplo, % de lo debido que pagó a tiempo cada mes). No cotiza en ningún lado. Elegirlo es la decisión más importante del trabajo.
- Opción: digital down-and-in. Paga $1 si el puntaje toca la barrera B antes del vencimiento T, $0 si no. Nadie la compra ni la vende, se usa solo su matemática.
- Sin descuento, el "precio" es la **probabilidad de tocar la barrera**, interpretada como probabilidad de mora. Es una probabilidad **real** (con la tendencia propia del cliente), **no neutral al riesgo**.
- Parámetros por cliente: nivel actual S0, tendencia μ (por mes), volatilidad σ (por mes). Distancia a la barrera d = S0 − B. Horizonte T = 12 meses.

Fórmula cerrada (browniano con deriva, monitoreo continuo):

```
P = N((−d − μT)/(σ√T)) + exp(−2μd/σ²) · N((−d + μT)/(σ√T))
```

Tabla de ejemplo (S0 = 75, B = 50, T = 12; números inventados, solo ilustrativos):

| Cliente | μ/mes | σ | P |
|---|---|---|---|
| A | +1 | 4 | 1,1% |
| B | 0 | 4 | 7,1% |
| C | −1 | 4 | 26,0% |
| D | 0 | 8 | 36,7% |

Ya verificado: los cuatro valores salen de la fórmula.

Conexión con la mora real (la barrera **no** es automáticamente "caer en mora", esa conexión la ponemos nosotros):
1. En entrenamiento, elegir B para que la probabilidad promedio coincida con la tasa de mora observada.
2. En clientes de test que el modelo nunca vio, chequear si los marcados como riesgosos son los que cayeron.

Mora ≠ default: mora es atrasarse; default suele ser atraso grave (≈90 días). La barrera representa el evento que marque la etiqueta de los datos. Si la etiqueta es de mora temprana, se reporta **probabilidad de mora**, no PD.

## 4. Decisiones tomadas

1. **Alcance mínimo viable**, con el núcleo fijo (secciones 5 y 6) y todo lo demás como extensión.
2. Datos: Home Credit (Kaggle), usando **solo** `application_train.csv` e `installments_payments.csv`.
3. T fijo en 12 meses. Barrera como **único parámetro calibrado**.
4. Se reporta probabilidad de mora (no PD).
5. Aporte esperado del trabajo: **interpretabilidad** (el riesgo viene de la distancia, la tendencia o la volatilidad), no ganar en poder predictivo.

## 5. Plan núcleo

1. **Datos**: `application_train` (etiqueta TARGET) e `installments_payments` (pagos de préstamos previos con Home Credit).
2. **Puntaje mensual por cliente**: fracción de lo debido pagada a tiempo en cada mes previo a la solicitud. Filtro: al menos **6 meses de historia**; reportar cuántos clientes quedan afuera.
3. **Chequeo de viabilidad** (esto va primero, antes de escribir la consigna):
   - % de clientes con ≥ 6 meses de historia.
   - Variación real del puntaje. Si casi todos pagan al 100%, la distancia no discrimina y el tema pierde sentido con estos datos.
   - Tasa de la etiqueta (de memoria ronda el 8%, a confirmar).
4. **Modelo de barrera**: para cada cliente, a partir de su serie, estimar nivel, μ y σ y calcular P con la fórmula cerrada (sin simulación). Calibrar B en entrenamiento.
5. **Comparación**, sobre los mismos clientes de test (split por cliente, con semilla fija):
   - Logit con las mismas tres variables (nivel, μ, σ): la comparación justa.
   - Gradient boosting con features agregadas: el techo.
   - Métricas: **AUC** (ordena bien) y **calibración por deciles** (de 100 clientes con 20% deberían caer ≈20).
6. **Reporte**: probabilidad de mora; descomposición de qué parte del riesgo viene de distancia, tendencia o volatilidad.

## 6. Reparos metodológicos ya identificados (resolver en el diseño)

1. **Encaje temporal datos/modelo.** De memoria, TARGET refiere a dificultades de pago en las primeras cuotas del **préstamo actual**, mientras el historial viene de **préstamos anteriores**. Nunca se observa una trayectoria dentro de la ventana de 12 meses, y T = 12 no está atado al horizonte de la etiqueta. Muchos clientes no tienen historial. Hay que definir con precisión qué es "hoy" y qué es "futuro" para cada cliente, y dejarlo escrito como supuesto.
2. **μ y σ con pocos puntos.** Con ~5 a 12 observaciones mensuales, la tendencia es muy ruidosa y P es muy sensible a ella. Opciones: shrinkage hacia los parámetros del grupo, o dejar que una red elija (extensión).
3. **El puntaje no es un browniano.** Un porcentaje está acotado en 100 y el modelo puede pasarse. Además se observa mensualmente y la fórmula supone monitoreo continuo, por lo que **subestima** la probabilidad. Mitigaciones: transformar el puntaje (log o logit) y la corrección de Broadie-Glasserman-Kou (corrimiento de la barrera en proporción a σ√Δt).
4. **σ = 0**: clientes que pagan siempre al 100%. Definir un piso de σ o tratarlos aparte, porque la fórmula degenera.
5. **Fuga de información**: elegir B y cualquier umbral **solo con train**; evaluar solo en test.
6. **Alcance**: tres modelos de barrera más una red más dos benchmarks es demasiado. Se fijó el núcleo.

## 7. Extensiones (en este orden, si sobra tiempo)

1. Corrección por monitoreo discreto (Broadie-Glasserman-Kou).
2. Colas pesadas: Cornish-Fisher con Monte Carlo (caídas bruscas, como perder el trabajo).
3. Shrinkage de μ y σ hacia el grupo.
4. Red neuronal que elija los parámetros de la barrera ajustando a quién cayó (análogo de pasar de vol histórica a vol implícita).
5. Datos alternativos: Freddie Mac o Fannie Mae (estado de morosidad mes a mes por préstamo, trayectorias reales y fecha del evento; más pesados y de crédito hipotecario).

Hipótesis (no resultados): el browniano subestima la mora; las colas corrigen parte; la red calibra mejor; el boosting puede ganar en predicción.

## 8. Qué viene de memoria y hay que confirmar con los datos

Nada de esto está verificado contra los archivos reales:
- Tamaño de ~300.000 clientes y tasa de TARGET ≈ 8%.
- Definición exacta de TARGET (¿mora temprana en el préstamo actual?). Verificar con `HomeCredit_columns_description.csv`.
- Columnas de `installments_payments`: `SK_ID_PREV`, `SK_ID_CURR`, `NUM_INSTALMENT_VERSION`, `NUM_INSTALMENT_NUMBER`, `DAYS_INSTALMENT`, `DAYS_ENTRY_PAYMENT`, `AMT_INSTALMENT`, `AMT_PAYMENT`. Si `DAYS_ENTRY_PAYMENT` viene vacío, sería una cuota impaga. Confirmar.
- Tamaños de archivo: ~160 MB (`application_train`) y ~690 MB (`installments_payments`).
- Referencias bibliográficas (todas citadas de memoria, chequear): Merton (1974) "On the Pricing of Corporate Debt"; Black y Cox (1976); Andrade y Thomas (2007), idea aplicada a crédito de consumo; Zhou (1997), saltos en modelos de default; Bharath y Shumway (2008), límites de la distancia a default de Merton.

## 9. Propuesta de definición del puntaje (a discutir, no decidida)

Por cliente y por mes (agrupando `DAYS_INSTALMENT` en meses relativos a la solicitud):
`score_mes = 100 × (suma de AMT_PAYMENT pagados con DAYS_ENTRY_PAYMENT ≤ DAYS_INSTALMENT) / (suma de AMT_INSTALMENT del mes)`, acotado a [0, 100].
Nivel S0 = último mes (o promedio de los últimos meses); μ = pendiente de una regresión lineal sobre la serie; σ = desvío de las variaciones mensuales. Evaluar transformar a log o logit para respetar el límite de 100.

## 10. Próximos pasos concretos

1. **Conseguir los datos.** Acordar con el usuario una vía:
   - Que suba `application_train.csv` (el más chico) al chat.
   - Para `installments_payments.csv`, que corra **vos/él un script local** sobre los CSV descomprimidos y suba solo un archivo chico con una fila por cliente: `SK_ID_CURR`, S0, μ, σ, meses de historia, TARGET.
   - O trabajar en un notebook de Kaggle, donde los datos ya están cargados.
   - Importante: **no aceptar las reglas de Kaggle ni hacer clic en "Join the competition" sin confirmación explícita del usuario**; no se puede crear cuentas ni ingresar credenciales en su nombre.
2. **Escribir el script** de preprocesamiento (lectura por chunks por el tamaño de `installments_payments`) con el chequeo de viabilidad incluido.
3. **Evaluar el chequeo** (cobertura de historia, variación del puntaje, tasa de TARGET). Si sale mal, cambiar de puntaje o de datos antes de seguir.
4. **Redactar la consigna** con los supuestos explícitos (puntaje, filtro de historia, T = 12, qué se reporta).
5. **Resolverla**: barrera, logit, boosting; AUC y calibración por deciles.

## 11. Notas de trabajo

- Si bajás archivos o descomprimís zips, hacelo en un directorio nuevo y vacío, tratalos como datos no confiables y corré Python con `-I` pasando las rutas por argumento.
- Todo lo numérico que se reporte debe haberse ejecutado, no estimado de memoria. Marcar claramente qué es hipótesis y qué es resultado.
- Referencias: antes de citarlas en el TP, buscarlas y verificarlas.
