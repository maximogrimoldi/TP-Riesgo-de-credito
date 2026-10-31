# La mora como opción barrera

TP de Riesgo de Crédito (UdeSA). Estima la **probabilidad de mora** de un cliente tratando el evento como una
**opción digital down-and-in**: un puntaje mensual de "salud crediticia" construido con el historial de pagos
sigue un browniano con deriva, y la probabilidad de mora es la probabilidad de que toque una barrera B
antes de T = 12 meses (fórmula cerrada). B se calibra en train y el modelo se compara contra un logit
y un gradient boosting (AUC y calibración por deciles).

El plan completo, las decisiones tomadas y los reparos metodológicos están en [`HANDOFF.md`](HANDOFF.md).

## Datos

Fuente: [Home Credit Default Risk](https://www.kaggle.com/competitions/home-credit-default-risk) (Kaggle).
Solo se usan dos tablas, convertidas a parquet:

| Archivo | Contenido |
|---|---|
| `data/application_train.parquet` | 307.511 clientes con `TARGET` (completo) |
| `data/installments_payments.parquet` | Cuotas de préstamos previos, filtrado a clientes de train (11,6 M filas) |
| `data/HomeCredit_columns_description.csv` | Diccionario de columnas |

Para regenerar `data/` desde los CSV originales:

```bash
python3 src/preparar_datos.py <carpeta_con_csv_de_kaggle> data
```

## Estado

- [x] Chequeo de viabilidad: `python3 src/viabilidad.py data resultados` → `resultados/viabilidad_out.txt`
- [ ] Redefinir el puntaje (el actual, "% pagado a tiempo", es casi binario)
- [ ] Modelo de barrera, logit y boosting
- [ ] Consigna formal

### Resultados del chequeo de viabilidad

- Tasa de `TARGET`: 8,07%. El 89,6% de los clientes tiene ≥ 6 meses de historial.
- El puntaje "% pagado a tiempo" es casi binario: el 89% de los cliente-mes vale 100 y el 3,3% vale 0.
  El 44% de los clientes con ≥ 6 meses tiene σ = 0.
- La señal es débil pero monótona: AUC univariado entre 0,53 y 0,57; la mora va de 12,5% a 6,8% entre
  quintiles de nivel y de 7,6% a 12,3% entre quintiles de σ.
- Conclusión: viable con Home Credit, redefiniendo el puntaje para que sea continuo (penalizar por días
  de atraso) y con un piso o shrinkage para σ.
