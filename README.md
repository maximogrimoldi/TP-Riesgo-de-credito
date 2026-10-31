# La mora como opción barrera

TP de Riesgo de Crédito (UdeSA). Estima la **probabilidad de mora** de un cliente tratando el evento como una
**opción digital down-and-in**: un puntaje mensual de "salud crediticia" construido con el historial de pagos
sigue un browniano con deriva, y la probabilidad de mora es la probabilidad de que toque una barrera B
antes del horizonte T (fórmula cerrada). B se calibra en train y el modelo se compara contra un logit
y un gradient boosting (AUC y calibración por deciles).

El plan original, las decisiones y los reparos metodológicos están en [`HANDOFF.md`](HANDOFF.md).

## Datos

**UCI – Default of Credit Card Clients** (Yeh y Lien, 2009). 30.000 tarjetas de crédito de un banco de Taiwán,
abril a septiembre de 2005, con etiqueta de default en octubre 2005. Licencia
[CC BY 4.0](https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients).

`data/taiwan_credit_card.csv` es el `.xls` original convertido a CSV, sin otros cambios. Por mes trae:

| Columnas | Contenido (1 = septiembre … 6 = abril) |
|---|---|
| `PAY_0`, `PAY_2`…`PAY_6` | Estado de pago: −2, −1, 0 = sin atraso; 1…9 = meses de atraso |
| `BILL_AMT1`…`BILL_AMT6` | Monto facturado |
| `PAY_AMT1`…`PAY_AMT6` | Monto pagado (`PAY_AMT_k` paga la factura `BILL_AMT_(k+1)`) |
| `default payment next month` | Etiqueta |

> Antes se usó Home Credit (Kaggle). Se descartó: el historial venía de préstamos anteriores y la etiqueta del
> préstamo nuevo, y la señal era débil (mejor AUC univariado 0,575). Ver historial de commits.

## Estado

- [x] Chequeo de viabilidad: `python3 src/viabilidad.py data/taiwan_credit_card.csv resultados`
  → [`resultados/viabilidad_out.txt`](resultados/viabilidad_out.txt)
- [ ] Definir puntaje final y tratamiento de σ = 0 (shrinkage)
- [ ] Modelo de barrera, logit y boosting con split train/test
- [ ] Consigna formal

### Resultados del chequeo de viabilidad

- Datos limpios: 30.000 filas, sin NaN ni duplicados. Default: **22,1%**.
- Se probaron dos puntajes mensuales:
  - **A, % pagado de la factura anterior:** casi todos pagan el mínimo (mediana 9%); mide si el cliente
    financia saldo, no si se atrasa. Señal débil: logit (nivel, μ, σ) AUC 0,58. **Descartado.**
  - **B, estado de atraso** (100 sin atraso, −33 por mes de atraso): logit (nivel, μ, σ) **AUC 0,73**,
    igual que un logit con las 23 variables crudas (0,72). El techo (boosting) da 0,78.
- Reparos del puntaje B: toma solo 4 valores; el 68% de los clientes tiene σ = 0 y aun así cae un 13,5%
  (shrinkage obligatorio); el código "1 mes de atraso" casi no aparece salvo en septiembre, lo que puede
  inventar tendencia; con 6 meses μ es ruidosa (AUC 0,59). Horizonte T = 1 mes.
