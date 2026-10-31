"""Viabilidad del TP "¿En qué dirección vive el riesgo?" (UCI Taiwán).
Uso: python3 src/viabilidad_geometria.py data/taiwan_credit_card.csv

Criterios fijados ANTES de correr:
 B1 forma:     rango efectivo estable entre bootstraps.
 B2 var/riesgo: ángulo PC1-Fisher > 60° en >= 95% de los splits y con distintos escalados;
               AUC Fisher 1D a <= 0,01 del logit completo; PCA necesita >= 5 componentes para igualarlo.
 B3 ángulos:   el ángulo "grande" buenos vs morosos debe ser mayor que el percentil 95 de un nulo
               (dos grupos de buenos pagadores elegidos al azar, mismo tamaño) y estable entre bootstraps.
 B4 PD:        calibración por deciles en test: |observado - predicho| promedio < 2 pp.
"""
import sys
import numpy as np, pandas as pd
from sklearn.model_selection import StratifiedShuffleSplit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
np.set_printoptions(precision=3, suppress=True)
rng = np.random.default_rng(0)

d = pd.read_csv(sys.argv[1]).rename(columns={"default payment next month": "T", "PAY_0": "PAY_1"})
y = d["T"].values
L = d.LIMIT_BAL.values[:, None]
M = range(6, 0, -1)  # abr..sep

def features(variant="base"):
    pay = np.maximum(d[[f"PAY_{k}" for k in M]].values, 0).astype(float)
    if variant == "atraso_binario":      # neutraliza la anomalía del código 1
        pay = (pay > 0).astype(float)
    if variant == "sin_sep":             # saca el mes con la anomalía
        pay = pay[:, :5]
    util = d[[f"BILL_AMT{k}" for k in M]].values / L
    amt = np.log1p(d[[f"PAY_AMT{k}" for k in M]].values / L * 100)
    return np.hstack([pay, util, amt])

def unit(v): return v / np.linalg.norm(v)
def angle(a, b): return np.degrees(np.arccos(np.clip(abs(unit(a) @ unit(b)), 0, 1)))
def fisher(Z, yy):
    m0, m1 = Z[yy == 0].mean(0), Z[yy == 1].mean(0)
    Sw = np.cov(Z[yy == 0].T) * (yy == 0).sum() + np.cov(Z[yy == 1].T) * (yy == 1).sum()
    return unit(np.linalg.solve(Sw, m1 - m0))
def pcs(Z): return np.linalg.svd(Z - Z.mean(0), full_matrices=False)
def princ_angles(A, B, k):
    _, _, Va = pcs(A); _, _, Vb = pcs(B)
    s = np.linalg.svd(Va[:k] @ Vb[:k].T, compute_uv=False)
    return np.sort(np.degrees(np.arccos(np.clip(s, -1, 1))))
def auc(s): return max(roc_auc_score(yte, s), roc_auc_score(yte, -s))

splits = list(StratifiedShuffleSplit(20, test_size=0.3, random_state=42).split(d, y))

for variant in ["base", "atraso_binario", "sin_sep"]:
    X = features(variant); p = X.shape[1]
    print("\n" + "#" * 72 + f"\n# Variante de features: {variant} ({p} dimensiones)\n" + "#" * 72)

    # ---------- B1 ----------
    Z = (X - X.mean(0)) / X.std(0)
    _, S, _ = pcs(Z)
    er = lambda S: np.exp(-(lambda q: (q * np.log(q)).sum())(S**2 / (S**2).sum()))  # rango efectivo (entropía)
    boots = [er(pcs(Z[rng.integers(0, len(Z), len(Z))])[1]) for _ in range(30)]
    print(f"B1 rango efectivo: {er(S):.2f} de {p} | bootstrap p5-p95: {np.percentile(boots,[5,95]).round(2)} "
          f"| número de condición: {S[0]/S[-1]:.1f}")

    # ---------- B2 ----------
    angs = {"estandarizado": [], "robusto (mediana/IQR)": [], "rangos": []}
    a_fl, res = [], {"fisher1": [], "logit": [], "pca": {k: [] for k in [1, 2, 3, 5, 8, 12]}}
    for tr, te in splits:
        Xtr, Xte, ytr, yte = X[tr], X[te], y[tr], y[te]
        for name, f in [("estandarizado", lambda A: (A - Xtr.mean(0)) / Xtr.std(0)),
                        ("robusto (mediana/IQR)", lambda A: (A - np.median(Xtr, 0)) /
                         (lambda q: np.where(q > 0, q, Xtr.std(0)))(np.subtract(*np.percentile(Xtr, [75, 25], 0)))),
                        ("rangos", lambda A: pd.DataFrame(A).rank(pct=True).values)]:
            Ztr = f(Xtr)
            angs[name].append(angle(pcs(Ztr)[2][0], fisher(Ztr, ytr)))
        mu_, sd_ = Xtr.mean(0), Xtr.std(0); Ztr, Zte = (Xtr - mu_) / sd_, (Xte - mu_) / sd_
        w = fisher(Ztr, ytr)
        lg = LogisticRegression(max_iter=5000).fit(Ztr, ytr)
        a_fl.append(angle(w, lg.coef_[0]))
        res["fisher1"].append(auc(Zte @ w)); res["logit"].append(roc_auc_score(yte, lg.predict_proba(Zte)[:, 1]))
        _, _, Vt = pcs(Ztr)
        for k in res["pca"]:
            m = LogisticRegression(max_iter=5000).fit(Ztr @ Vt[:k].T, ytr)
            res["pca"][k].append(roc_auc_score(yte, m.predict_proba(Zte @ Vt[:k].T)[:, 1]))
    for name, a in angs.items():
        a = np.array(a); print(f"B2 ángulo PC1-Fisher [{name:22s}]: media {a.mean():5.1f}°, min {a.min():5.1f}°, "
                               f"% splits > 60°: {(a>60).mean():.0%}")
    print(f"B2 ángulo Fisher-logit: media {np.mean(a_fl):.1f}° (chico = LDA y logit ven la misma dirección)")
    print(f"B2 AUC Fisher 1D: {np.mean(res['fisher1']):.4f} ± {np.std(res['fisher1']):.4f} | "
          f"logit completo: {np.mean(res['logit']):.4f} ± {np.std(res['logit']):.4f}")
    print("B2 AUC logit sobre k PCs:", {k: round(np.mean(v), 4) for k, v in res["pca"].items()})

    # ---------- B3 ----------
    Z = (X - X.mean(0)) / X.std(0)
    G, B = Z[y == 0], Z[y == 1]
    for k in [2, 3, 4]:
        obs = princ_angles(G, B, k)
        null = np.array([princ_angles(G[i[:len(B)]], G[i[len(B):2*len(B)]], k)
                         for i in (rng.permutation(len(G)) for _ in range(200))])
        boot = np.array([princ_angles(G[rng.integers(0, len(G), len(G))], B[rng.integers(0, len(B), len(B))], k)
                         for _ in range(100)])
        print(f"B3 k={k}: observado {obs.round(1)} | nulo p95 {np.percentile(null,95,0).round(1)} "
              f"| bootstrap p5-p95 del mayor: {np.percentile(boot[:,-1],[5,95]).round(1)}")
    for nm, A in [("buenos", G), ("morosos", B)]:
        _, s, _ = pcs(A); ev = s**2 / (s**2).sum()
        print(f"B3 autovalores (proporción) {nm:7s}: {ev[:5].round(3)}")

    # ---------- B4 ----------
    tr, te = splits[0]
    mu_, sd_ = X[tr].mean(0), X[tr].std(0); Ztr, Zte = (X[tr] - mu_) / sd_, (X[te] - mu_) / sd_
    w = fisher(Ztr, y[tr])
    cal = LogisticRegression().fit((Ztr @ w)[:, None], y[tr])
    p_ = cal.predict_proba((Zte @ w)[:, None])[:, 1]
    dec = pd.qcut(pd.Series(p_).rank(method="first"), 10, labels=False)
    tab = pd.DataFrame({"pred": p_, "obs": y[te], "dec": dec}).groupby("dec").mean()
    print(f"B4 calibración por deciles (Fisher 1D + logística): |obs-pred| medio = "
          f"{(tab.obs-tab.pred).abs().mean()*100:.2f} pp, máx = {(tab.obs-tab.pred).abs().max()*100:.2f} pp")
    if variant == "base":
        print((tab * 100).round(1).T.to_string())
