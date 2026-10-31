"""Bloque 5: ¿queda señal fuera de la dirección de atraso? (UCI Taiwán)
Uso: python3 src/silenciosos.py data/taiwan_credit_card.csv

1. Definición de silencioso: sensibilidad a tratar el código 0 (sin documentar) como "sin atraso".
2. Residualización: uso y pago menos su proyección (MCO) sobre el atraso. Es no supervisada, se hace
   con toda la muestra sin fuga de la etiqueta.
3. Lineal contra no lineal (boosting), en toda la muestra y dentro de los silenciosos.
Todo con AUC 5-fold CV estratificado, semilla 42.
"""
import sys, warnings
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import roc_auc_score
warnings.filterwarnings("ignore")

d = pd.read_csv(sys.argv[1]).rename(columns={"default payment next month": "T", "PAY_0": "PAY_1"})
y = d["T"].values; L = d.LIMIT_BAL.values[:, None]; M = range(6, 0, -1)
cod = d[[f"PAY_{k}" for k in M]].values
atr = np.maximum(cod, 0).astype(float)
uso = d[[f"BILL_AMT{k}" for k in M]].values / L
pag = np.log1p(d[[f"PAY_AMT{k}" for k in M]].values / L * 100)
UP = np.hstack([uso, pag])
demo = d[["LIMIT_BAL", "AGE", "SEX", "EDUCATION", "MARRIAGE"]].values.astype(float)
std = lambda A: (A - A.mean(0)) / A.std(0)
cv = StratifiedKFold(5, shuffle=True, random_state=42)
def auc(A, yy, gb=False):
    m = HistGradientBoostingClassifier(random_state=42) if gb else LogisticRegression(max_iter=5000)
    return roc_auc_score(yy, cross_val_predict(m, A if gb else std(A), yy, cv=cv, method="predict_proba")[:, 1])
def fila(txt, A, yy):
    print(f"{txt:<44} logit {auc(A, yy):.4f} | boosting {auc(A, yy, gb=True):.4f}")

print("== 1. Definición de silencioso ==")
never = atr.sum(1) == 0
estricto = (cod < 0).all(1)  # solo -2 y -1: excluye el código 0
for txt, s in [("Sin atraso (código <= 0)", never), ("Estricto (solo -2 y -1)", estricto)]:
    print(f"{txt:<26} {s.mean():6.1%} de clientes, default {y[s].mean():5.1%}, "
          f"{y[s].sum() / y.sum():5.1%} de los defaults")

print("\n== 2. Residualización sobre el atraso (toda la muestra) ==")
A1 = np.hstack([np.ones((len(atr), 1)), atr])
R = UP - A1 @ np.linalg.lstsq(A1, UP, rcond=None)[0]
print(f"Correlación máx. |residuo, atraso|: {np.abs(np.corrcoef(np.hstack([R, atr]).T)[:12, 12:]).max():.1e}")
fila("Atraso (6)", atr, y)
fila("Uso + pago, columnas quitadas (12)", UP, y)
fila("Uso + pago, residualizados (12)", R, y)
fila("Todo (18)", np.hstack([atr, UP]), y)

print("\n== 3. Dentro de los silenciosos ==")
for txt, s in [("sin atraso", never), ("estricto", estricto)]:
    print(f"-- {txt} (n = {s.sum()}, defaults = {y[s].sum()})")
    fila("Uso + pago (12)", UP[s], y[s])
    fila("Uso + pago + códigos crudos de PAY (18)", np.hstack([UP, cod])[s], y[s])
    fila("Lo anterior + límite y demografía (23)", np.hstack([UP, cod, demo])[s], y[s])

print("\n== 4. ¿El boosting reconstruye el atraso desde los residuos? ==")
for txt, t in [("Alguna vez atrasado", ~never), ("Atrasado en septiembre", atr[:, -1] > 0)]:
    print(f"Boosting sobre residuos -> {txt:<24} AUC {auc(R, t.astype(int), gb=True):.4f}")
print("Aporte sobre el atraso (boosting):")
for txt, A in [("Atraso (6)", atr), ("Atraso + residuos (18)", np.hstack([atr, R])),
               ("Atraso + uso + pago (18)", np.hstack([atr, UP]))]:
    print(f"  {txt:<26} {auc(A, y, gb=True):.4f}")
p = cross_val_predict(HistGradientBoostingClassifier(random_state=42), R, y, cv=cv, method="predict_proba")[:, 1]
print("AUC del boosting sobre residuos dentro de cada grupo:")
for txt, s in [("Nunca atrasados", never), ("Alguna vez atrasados", ~never)]:
    print(f"  {txt:<22} {roc_auc_score(y[s], p[s]):.4f}")
