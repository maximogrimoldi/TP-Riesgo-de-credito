# ¿En qué dirección vive el riesgo de default?

TP de Riesgo de Crédito (UdeSA). El riesgo obvio entra en una línea; la borramos y buscamos si queda
alguna pista de los que caen sin avisar.

**La propuesta completa, la estructura y los resultados medidos están en [`PROPUESTA.md`](PROPUESTA.md).**

## Datos

`data/taiwan_credit_card.csv`: UCI – Default of Credit Card Clients (Yeh y Lien, 2009), 30.000 tarjetas
de Taiwán, abril–septiembre 2005, default en octubre. Licencia
[CC BY 4.0](https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients). Es el `.xls` original
convertido a CSV, sin otros cambios.

## Scripts

| Script | Qué hace | Salida |
|---|---|---|
| `src/viabilidad_geometria.py` | Viabilidad de los bloques 1, 2, 3 y 6 (20 splits, nulo al azar, bootstrap) | `resultados/viabilidad_geometria_out.txt` |
| `src/chequeos_persistencia_regularizacion.py` | Persistencia del atraso, defaults silenciosos, Ridge y Lasso | `resultados/chequeos_persistencia_regularizacion_out.txt` |
| `src/silenciosos.py` | Bloque 5: residualización, logit contra boosting, defaults silenciosos | `resultados/silenciosos_out.txt` |
| `src/codigos_pago.py` | Qué significan los códigos de pago −2, −1 y 0 | `resultados/codigos_pago_out.txt` |
| `src/viabilidad.py` | Chequeo de la propuesta anterior (opción barrera), descartada | `resultados/viabilidad_out.txt` |

```bash
pip install -r requirements.txt
python3 src/viabilidad_geometria.py data/taiwan_credit_card.csv > resultados/viabilidad_geometria_out.txt
python3 src/chequeos_persistencia_regularizacion.py data/taiwan_credit_card.csv
python3 src/silenciosos.py data/taiwan_credit_card.csv > resultados/silenciosos_out.txt
python3 src/codigos_pago.py data/taiwan_credit_card.csv > resultados/codigos_pago_out.txt
```

`HANDOFF.md` documenta la propuesta original (mora como opción barrera) y queda como registro.
