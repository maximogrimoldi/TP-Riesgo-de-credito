# Consigna · El default como opción barrera

> **Borrador.** Redactado a partir de lo que el trabajo resuelve; ajustar al formato que pida la cátedra.

## Contexto

Los modelos estructurales de riesgo de crédito (Merton, 1974; Black y Cox, 1976) tratan el default de una
empresa como el ejercicio de una opción: la empresa cae cuando el valor de sus activos toca una barrera. En
crédito de consumo no hay un "valor de activos" que cotice, pero los bancos sí observan cada mes un score de
comportamiento de cada cliente. La pregunta del trabajo es si esa lógica sirve para personas.

## Datos

AMEX Default Prediction (Kaggle, 2022): resúmenes mensuales de 458.913 clientes de tarjeta (marzo 2017 a marzo
2018) y una etiqueta de default (no pagar en los 120 días posteriores al último resumen). Los clientes que no
caen están submuestreados al 5%: toda tasa debe reponderarse.

## Consigna

1. **Calidad de datos.** Revisar integridad, ruido agregado, valores extremos, faltantes y cobertura. Cada regla
   de limpieza debe justificarse con evidencia, y lo que no se limpia también.
2. **Subyacente.** Elegir una variable mensual que pueda funcionar como "salud crediticia" (el precio de la
   opción) y mostrar que es continua, que se mueve y que se relaciona con el default.
3. **Dinámica.** Testear si se mueve como un browniano y medir su volatilidad **sin usar los defaults**.
4. **Modelo de libro.** Calibrar una opción barrera down-and-in (probabilidad de primer paso de un browniano)
   y evaluarla en clientes que el modelo no vio. ¿Qué volatilidad necesita para ajustar?
5. **Extensión.** Proponer una modificación que corrija la falla del punto 4 y compararla con benchmarks
   estadísticos que tengan la misma información y la misma cantidad de parámetros (logit y probit sobre el
   nivel). Reportar orden (AUC) y calibración, y discutir qué identifican los datos y qué es supuesto.
6. **Horizontes y robustez.** ¿Qué dice el modelo sobre otros plazos y qué se puede validar con estos datos?
   ¿Los resultados dependen del split o de la variable elegida?
7. **Uso.** Proponer una aplicación concreta en gestión de riesgo y testearla con un protocolo escrito antes de
   mirar los resultados, contra la herramienta estándar de la industria.

## Reglas

- Split por cliente; todo parámetro se calibra solo con train.
- Las tasas se reportan en la escala real de la población (pesos).
- Se reporta riesgo, no rentabilidad.
- Todo número que se informe debe haberse calculado; lo que es hipótesis se marca como tal.
