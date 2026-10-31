"""Chequeo de viabilidad: puntaje mensual de pagos a tiempo (Home Credit).
Uso: python3 src/viabilidad.py data resultados
"""
import sys, os
import numpy as np
import pandas as pd

data_dir, out_dir = sys.argv[1], sys.argv[2]
os.makedirs(out_dir, exist_ok=True)

def auc(y, s):
    """AUC por rangos (Mann-Whitney), ignora NaN."""
    m = ~np.isnan(s)
    y, s = y[m], s[m]
    r = pd.Series(s).rank().values
    n1 = y.sum(); n0 = len(y) - n1
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)

print("=" * 70)
app = pd.read_parquet(os.path.join(data_dir, "application_train.parquet"),
                  columns=["SK_ID_CURR", "TARGET"])
print(f"application_train: {len(app):,} clientes, tasa TARGET = {app.TARGET.mean():.4%}")

ins = pd.read_parquet(os.path.join(data_dir, "installments_payments.parquet"))
print(f"installments_payments: {len(ins):,} filas, {ins.SK_ID_CURR.nunique():,} clientes")
print("\nNaN por columna:\n", ins.isna().sum().to_string())
na = ins.DAYS_ENTRY_PAYMENT.isna()
print(f"Filas con DAYS_ENTRY_PAYMENT NaN: {na.sum():,}; de esas, AMT_PAYMENT NaN: "
      f"{ins.loc[na, 'AMT_PAYMENT'].isna().sum():,}")
print(f"Filas con AMT_INSTALMENT == 0: {(ins.AMT_INSTALMENT == 0).sum():,}")
print(f"Versión 0 (tarjeta de crédito): {(ins.NUM_INSTALMENT_VERSION == 0).sum():,} filas")

# Una cuota puede tener varios pagos parciales: agregamos por cuota
ins["AMT_PAYMENT"] = ins["AMT_PAYMENT"].fillna(0)
ins["ontime_amt"] = np.where(ins.DAYS_ENTRY_PAYMENT <= ins.DAYS_INSTALMENT, ins.AMT_PAYMENT, 0.0)
key = ["SK_ID_CURR", "SK_ID_PREV", "NUM_INSTALMENT_VERSION", "NUM_INSTALMENT_NUMBER"]
cuota = ins.groupby(key, sort=False).agg(
    due=("AMT_INSTALMENT", "max"), ontime=("ontime_amt", "sum"),
    day=("DAYS_INSTALMENT", "first")).reset_index()
del ins
print(f"\nCuotas únicas: {len(cuota):,}")
cuota = cuota[cuota.due > 0]

# Mes relativo a la solicitud (-1 = último mes antes de pedir)
cuota["mes"] = np.floor(cuota.day / 30).astype("int32")
mes = cuota.groupby(["SK_ID_CURR", "mes"]).agg(due=("due", "sum"), ontime=("ontime", "sum")).reset_index()
mes["score"] = (100 * mes.ontime / mes.due).clip(0, 100)
mes = mes[mes.SK_ID_CURR.isin(app.SK_ID_CURR)]
print(f"Cliente-mes (solo train): {len(mes):,}")

print("\n--- Distribución del puntaje mensual ---")
print(f"% cliente-mes con score = 100: {(mes.score >= 99.999).mean():.2%}")
print(f"% cliente-mes con score = 0:   {(mes.score <= 0.001).mean():.2%}")
print(mes.score.describe(percentiles=[.01, .05, .1, .25, .5]).round(2).to_string())

# Parámetros por cliente
mes = mes.sort_values(["SK_ID_CURR", "mes"])
rows = []
for cid, g in mes.groupby("SK_ID_CURR", sort=False):
    s = g.score.values; t = g.mes.values.astype(float); n = len(s)
    mu = np.polyfit(t, s, 1)[0] if n >= 2 else np.nan
    sig = np.diff(s).std(ddof=1) if n >= 3 else np.nan
    rows.append((cid, n, s[-1], s[-6:].mean(), s.mean(), s.min(), mu, sig,
                 t.max(), t.max() - t.min() + 1))
cli = pd.DataFrame(rows, columns=["SK_ID_CURR", "n_meses", "S_ult", "S0_6m", "S_media",
                                  "S_min", "mu", "sigma", "ult_mes", "span_meses"])
cli = app.merge(cli, on="SK_ID_CURR", how="left")
cli.to_csv(os.path.join(out_dir, "clientes_params.csv"), index=False)

N = len(cli)
print("\n--- Cobertura ---")
con = cli.n_meses.notna()
print(f"Con algún historial de cuotas: {con.mean():.2%} ({con.sum():,})")
for k in [6, 12, 24]:
    m = cli.n_meses >= k
    print(f"Con >= {k:2d} meses distintos: {m.mean():.2%} ({m.sum():,}); tasa TARGET: "
          f"{cli.loc[m, 'TARGET'].mean():.2%}")
print(f"Sin historial: tasa TARGET {cli.loc[~con, 'TARGET'].mean():.2%}")
print("n_meses (con historial):\n", cli.n_meses.describe(percentiles=[.1, .25, .5, .75, .9]).round(1).to_string())
m6 = cli.n_meses >= 6
print("\nRecencia (último mes con cuota, >=6m):\n",
      cli.loc[m6, "ult_mes"].describe(percentiles=[.1, .25, .5, .75, .9]).round(1).to_string())

print("\n--- Variación entre clientes (>= 6 meses) ---")
c6 = cli[m6]
print(f"% con todos los meses = 100 (sigma = 0, S_min = 100): {(c6.S_min >= 99.999).mean():.2%}")
print(f"% con sigma == 0: {(c6.sigma <= 1e-9).mean():.2%}")
print(f"% con S0_6m == 100: {(c6.S0_6m >= 99.999).mean():.2%}")
print(c6[["S0_6m", "S_media", "S_min", "mu", "sigma"]].describe(
    percentiles=[.05, .1, .25, .5, .75, .9]).round(3).to_string())

print("\n--- ¿Discrimina? (>= 6 meses) ---")
y = c6.TARGET.values
for col, sign in [("S_ult", -1), ("S0_6m", -1), ("S_media", -1), ("S_min", -1),
                  ("mu", -1), ("sigma", 1)]:
    print(f"AUC univariado {col:8s} (signo {sign:+d}): {auc(y, sign * c6[col].values.astype(float)):.4f}")
perfect = c6.S_min >= 99.999
print(f"\nTasa TARGET siempre 100%: {c6.loc[perfect, 'TARGET'].mean():.2%} (n={perfect.sum():,})")
print(f"Tasa TARGET algún mes <100: {c6.loc[~perfect, 'TARGET'].mean():.2%} (n={(~perfect).sum():,})")
imp = c6[~perfect]
q = pd.qcut(imp.S_media, 5, duplicates="drop")
print("\nTasa TARGET por quintil de S_media (clientes con algún mes < 100):")
print(imp.groupby(q, observed=True).TARGET.agg(["mean", "size"]).to_string())
qs = pd.qcut(imp.sigma, 5, duplicates="drop")
print("\nTasa TARGET por quintil de sigma (clientes con algún mes < 100):")
print(imp.groupby(qs, observed=True).TARGET.agg(["mean", "size"]).to_string())
