"""Qué significan los códigos de estado de pago sin documentar (−2, −1, 0) (UCI Taiwán).
Uso: python3 src/codigos_pago.py data/taiwan_credit_card.csv

Para cada código y mes (1 = sep ... 5 = may) cruza el pago del mes (PAY_AMTk) con el resumen
del mes anterior (BILL_AMT(k+1)), contra el que se paga. Promedio ponderado por clientes.
"""
import sys
import numpy as np, pandas as pd

d = pd.read_csv(sys.argv[1]).rename(columns={"default payment next month": "T", "PAY_0": "PAY_1"})
rows = []
for k in range(1, 6):
    e, prev, pag = d[f"PAY_{k}"], d[f"BILL_AMT{k+1}"], d[f"PAY_AMT{k}"]
    for c in [-2, -1, 0, 1, 2]:
        m = e == c
        if m.sum() < 50: continue
        p, q = prev[m], pag[m]; pos = p > 0
        rows.append(dict(mes=k, cod=c, n=m.sum(), resumen_prev_0=(p <= 0).mean(), pago_0=(q == 0).mean(),
                         pago_total=(q[pos] >= 0.99 * p[pos]).mean(),
                         pago_med_sobre_resumen=np.median(q[pos] / p[pos]), default=d["T"][m].mean()))
r = pd.DataFrame(rows)
cols = r.columns[3:]
pd.set_option("display.width", 200); pd.set_option("display.precision", 3)
print(r.to_string(index=False))
print("\nAgregado meses 1 a 5:")
print(pd.DataFrame({c: r.groupby("cod").apply(lambda g: np.average(g[c], weights=g.n), include_groups=False)
                    for c in cols}).to_string())
