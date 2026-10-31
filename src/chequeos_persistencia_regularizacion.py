"""Chequeos complementarios (UCI Taiwán).
Uso: python3 src/chequeos_persistencia_regularizacion.py data/taiwan_credit_card.csv

1. Persistencia: cuánto del poder predictivo viene del atraso (5-fold CV, semilla 42).
2. Defaults silenciosos: clientes sin atraso en los 6 meses.
3. Ridge y Lasso: AUC según penalización, camino de Lasso, pesos de Ridge en la base de PCs
   y estabilidad de la selección de Lasso (split 70/30, semilla 42).
"""
import sys, warnings
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.metrics import roc_auc_score
warnings.filterwarnings("ignore")
np.set_printoptions(precision=3, suppress=True)

d = pd.read_csv(sys.argv[1]).rename(columns={"default payment next month": "T", "PAY_0": "PAY_1"})
y = d["T"].values; L = d.LIMIT_BAL.values[:, None]; M = range(6, 0, -1)
meses = "abr may jun jul ago sep".split()
names = [f"{c}_{m}" for c in ["atraso", "uso", "pago"] for m in meses]
atr = np.maximum(d[[f"PAY_{k}" for k in M]].values, 0).astype(float)
uso = d[[f"BILL_AMT{k}" for k in M]].values / L
pag = np.log1p(d[[f"PAY_AMT{k}" for k in M]].values / L * 100)
X = np.hstack([atr, uso, pag])
std = lambda A: (A - A.mean(0)) / A.std(0)
cv = StratifiedKFold(5, shuffle=True, random_state=42)
def cv_auc(A, yy=y):
    return roc_auc_score(yy, cross_val_predict(LogisticRegression(max_iter=5000), std(A), yy,
                                               cv=cv, method="predict_proba")[:, 1])

print("== 1. Persistencia (AUC 5-fold CV) ==")
print(f"Solo atraso de septiembre:        {cv_auc(atr[:, [-1]]):.4f}")
print(f"Canal atraso (6 vars):            {cv_auc(atr):.4f}")
print(f"Uso + pago, sin atraso (12 vars): {cv_auc(np.hstack([uso, pag])):.4f}")
print(f"Todo (18 vars):                   {cv_auc(X):.4f}")

print("\n== 2. Defaults silenciosos ==")
never = atr.sum(1) == 0
print(f"Nunca atrasados: {never.mean():.1%} de clientes, default {y[never].mean():.1%}, "
      f"{y[never].sum() / y.sum():.1%} de todos los defaults")
print(f"AUC dentro de los nunca atrasados (uso + pago): {cv_auc(np.hstack([uso, pag])[never], y[never]):.4f}")

print("\n== 3. Ridge y Lasso (test 30%) ==")
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.3, stratify=y, random_state=42)
mu, sd = Xtr.mean(0), Xtr.std(0); Ztr, Zte = (Xtr - mu) / sd, (Xte - mu) / sd
for C in [1e-4, 1e-3, 1e-2, 1e-1, 1, 100]:
    r = LogisticRegression(C=C, max_iter=5000).fit(Ztr, ytr)
    l = LogisticRegression(C=C, penalty="l1", solver="liblinear", max_iter=5000).fit(Ztr, ytr)
    print(f"C={C:<7g} ridge {roc_auc_score(yte, r.predict_proba(Zte)[:, 1]):.4f} | "
          f"lasso {roc_auc_score(yte, l.predict_proba(Zte)[:, 1]):.4f} ({(np.abs(l.coef_) > 1e-8).sum()} vars)")
entra = {}
for C in np.logspace(-4, 0, 60):
    c = LogisticRegression(C=C, penalty="l1", solver="liblinear", max_iter=5000).fit(Ztr, ytr).coef_[0]
    for j in np.where(np.abs(c) > 1e-8)[0]: entra.setdefault(names[j], C)
print("Orden de entrada en el camino de Lasso:", [k for k, _ in sorted(entra.items(), key=lambda t: t[1])][:8])
_, S, Vt = np.linalg.svd(Ztr - Ztr.mean(0), full_matrices=False)
for C in [1e-3, 1e-2, 1]:
    w = LogisticRegression(C=C, max_iter=5000).fit(Ztr, ytr).coef_[0]
    print(f"Ridge C={C:<5g}: |peso| en PCs 1..6 = {np.abs(Vt @ w)[:6].round(3)}")
rng = np.random.default_rng(0); sel = np.zeros(18)
for _ in range(50):
    i = rng.integers(0, len(Ztr), len(Ztr))
    sel += np.abs(LogisticRegression(C=3e-3, penalty="l1", solver="liblinear").fit(Ztr[i], ytr[i]).coef_[0]) > 1e-8
print("Frecuencia de selección Lasso (C=0,003, 50 bootstraps):", {n: f"{s/50:.0%}" for n, s in zip(names, sel)})
