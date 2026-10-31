"""Chequeo de viabilidad sobre UCI "Default of Credit Card Clients" (Taiwán, 2005).

Uso: python3 src/viabilidad.py data/taiwan_credit_card.csv resultados

Columnas: PAY_0, PAY_2..PAY_6 = estado de pago (sep -> abr 2005, -1 pagó en término,
1..9 meses de atraso; -2 y 0 no documentados). BILL_AMT1..6 = facturado (sep -> abr).
PAY_AMT1..6 = pagado (sep -> abr). Etiqueta: default en octubre 2005.
"""
import sys, os
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score

path, out_dir = sys.argv[1], sys.argv[2]
os.makedirs(out_dir, exist_ok=True)
SEED = 42

df = pd.read_csv(path).rename(columns={"default payment next month": "TARGET", "PAY_0": "PAY_1"})
y = df.TARGET.values
PAY = [f"PAY_{k}" for k in range(1, 7)]          # k=1 es septiembre, k=6 abril
BILL = [f"BILL_AMT{k}" for k in range(1, 7)]
AMT = [f"PAY_AMT{k}" for k in range(1, 7)]

def h(t): print("\n" + "=" * 70 + f"\n{t}\n" + "=" * 70)

h("1. Integridad")
print(f"Filas: {len(df):,} | IDs duplicados: {df.ID.duplicated().sum()} | NaN totales: {df.isna().sum().sum()}")
print(f"Tasa de default (octubre 2005): {y.mean():.2%}")
print("EDUCATION:", df.EDUCATION.value_counts().sort_index().to_dict(), "(documentados 1-4)")
print("MARRIAGE:", df.MARRIAGE.value_counts().sort_index().to_dict(), "(documentados 1-3)")
vc = pd.concat([df[c].value_counts() for c in PAY], axis=1, keys=PAY).fillna(0).astype(int)
print("Valores de estado de pago por mes (col = mes, 1 = sep):\n", vc.to_string())
print(f"Facturas negativas (saldo a favor): {(df[BILL] < 0).mean().mean():.2%} de cliente-mes")
print(f"Facturas = 0: {(df[BILL] == 0).mean().mean():.2%} de cliente-mes")

h("2. Desfase pago/factura (¿PAY_AMT_k paga BILL_AMT_k o BILL_AMT_{k+1}?)")
for lag in [0, 1]:
    m = [((df[AMT[k]] == df[BILL[k + lag]]) & (df[AMT[k]] > 0)).mean() for k in range(5)]
    print(f"PAY_AMT_k == BILL_AMT_(k+{lag}) y > 0: {np.mean(m):.2%} de cliente-mes")

# ---- Puntajes mensuales (columna 0 = mes más viejo, última = más reciente) ----
# A) Ratio de pago: % de la factura anterior que se pagó (5 meses: may..sep)
ratio = []
for k in range(5, 0, -1):                 # de may (k=5) a sep (k=1)
    bill_prev = df[BILL[k]].values        # factura del mes anterior
    paid = df[AMT[k - 1]].values
    r = np.where(bill_prev <= 0, 100.0, 100 * np.clip(paid / np.where(bill_prev > 0, bill_prev, 1), 0, 1))
    ratio.append(r)
SA = np.column_stack(ratio)
# B) Estado: 100 si no hay atraso, -33 por cada mes de atraso (piso 0) (6 meses: abr..sep)
SB = np.column_stack([100 * np.clip(1 - np.maximum(df[c].values, 0) / 3, 0, 1) for c in PAY[::-1]])

def params(S):
    t = np.arange(S.shape[1], dtype=float)
    tc = t - t.mean()
    mu = (S * tc).sum(1) / (tc ** 2).sum()            # pendiente MCO por mes
    sig = np.diff(S, axis=1).std(1, ddof=1)            # desvío de las variaciones
    return pd.DataFrame({"S_ult": S[:, -1], "S_media": S.mean(1), "S_min": S.min(1),
                         "mu": mu, "sigma": sig})

def auc_dir(v, sign):
    return roc_auc_score(y, sign * v)

res = {}
for name, S in [("A: ratio pagado/facturado", SA), ("B: estado de atraso", SB)]:
    h(f"3. Puntaje {name}")
    flat = S.ravel()
    print(f"Meses por cliente: {S.shape[1]}")
    print(f"% cliente-mes = 100: {(flat >= 99.999).mean():.2%} | = 0: {(flat <= 0.001).mean():.2%} | "
          f"intermedio: {((flat > 0.001) & (flat < 99.999)).mean():.2%}")
    print("Percentiles del puntaje mensual:", np.percentile(flat, [5, 10, 25, 50, 75, 90]).round(1).tolist())
    P = params(S); res[name] = P
    print(f"% clientes con sigma = 0: {(P.sigma <= 1e-9).mean():.2%}; tasa default de esos: "
          f"{y[P.sigma <= 1e-9].mean():.2%} vs resto {y[P.sigma > 1e-9].mean():.2%}")
    print(P.describe(percentiles=[.05, .25, .5, .75, .95]).round(2).to_string())
    print("\nAUC univariado (signo según riesgo esperado):")
    for col, s in [("S_ult", -1), ("S_media", -1), ("S_min", -1), ("mu", -1), ("sigma", 1)]:
        print(f"  {col:8s} ({s:+d}): {auc_dir(P[col].values, s):.4f}")
    for col in ["S_media", "sigma"]:
        q = pd.qcut(P[col].rank(method="first"), 5, labels=[f"Q{i}" for i in range(1, 6)])
        print(f"Tasa de default por quintil de {col} (Q1 = más bajo):",
              pd.Series(y).groupby(q.values, observed=True).mean().round(4).to_dict())

h("4. Poder predictivo preliminar (5-fold CV estratificado, semilla 42)")
cv = StratifiedKFold(5, shuffle=True, random_state=SEED)
def cv_auc(model, X):
    return roc_auc_score(y, cross_val_predict(model, X, y, cv=cv, method="predict_proba")[:, 1])
logit = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
for name, P in res.items():
    X = P[["S_ult", "mu", "sigma"]].values
    print(f"Logit (nivel, mu, sigma) con puntaje {name}: AUC {cv_auc(logit, X):.4f}")
X_all = df.drop(columns=["ID", "TARGET"]).values
print(f"Logit con todas las variables crudas:   AUC {cv_auc(logit, X_all):.4f}")
gb = HistGradientBoostingClassifier(random_state=SEED)
print(f"Boosting con todas las variables crudas: AUC {cv_auc(gb, X_all):.4f}  (techo)")

out = pd.concat([df[["ID", "TARGET"]]] +
                [P.add_prefix("A_" if n.startswith("A") else "B_") for n, P in res.items()], axis=1)
out.to_csv(os.path.join(out_dir, "clientes_params.csv"), index=False)
