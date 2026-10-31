"""04 · La barrera clásica: ¿funciona la opción "de libro"?"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from barrera import datos, evaluacion, graficos, modelos, series  # noqa: E402
from barrera.graficos import COLOR  # noqa: E402
from barrera.reporte import Reporte, num  # noqa: E402

r = Reporte(
    "04", "La barrera clásica",
    pregunta="Si aplicamos la opción barrera como en Merton / Black-Cox, con la volatilidad histórica de cada "
             "cliente, ¿predice bien el default a 4 meses?",
    como="Para cada cliente: nivel actual S0, tendencia mu y volatilidad sigma de su P_2. Calibramos la barrera "
         "(y un factor de escala de la volatilidad) por máxima verosimilitud en train y evaluamos en clientes de "
         "test que el modelo nunca vio. Comparamos con una regresión logística.")

graficos.estilo()
r.paso("cargando datos y armando insumos por cliente")
panel = datos.cargar_panel()
lab = datos.cargar_etiquetas()
train_ids = datos.split_clientes(lab.index)
cli = series.preparar_clientes(series.resumen_por_cliente(panel), lab, datos.fecha_final(panel), train_ids)
tr, te = cli[cli.train], cli[~cli.train]
tr.attrs = cli.attrs
s_diff, _ = series.difusion(series.variograma(panel, datos.clientes_completos(panel) & train_ids))
r.dato("Clientes con 6+ resúmenes (train / test)", f"{num(len(tr))} / {num(len(te))}")

r.paso("ajustando modelos")
logit = modelos.Logit(["S0"], nombre="Logit (solo nivel)")
logit3 = modelos.Logit(["S0", "mu", "sig"], nombre="Logit (nivel, tendencia, volatilidad)")
indiv = modelos.barrera_clasica("individual")
comun = modelos.barrera_clasica("comun")
tabla, pred = evaluacion.comparar([logit, logit3, indiv, comun], tr, te)
r.tabla(tabla, "comparacion", dec=3, titulo="Clientes de test")

k_indiv = float(np.exp(indiv.params[1]))
sig_comun = float(np.exp(comun.params[1]))
r.dato("Barrera, σ individual", indiv.describir())
r.dato("Barrera, σ común", comun.describir())
r.dato("σ común ÷ movimiento real de P_2 (s_diff del script 03)", sig_comun / s_diff, 1, " veces")

# ── ¿La volatilidad individual no sirve, o la tapa el nivel? ──────────────────
rho = cli[["sig", "S0"]].corr(method="spearman").iloc[0, 1]
cli["decil"] = pd.qcut(cli.S0.rank(method="first"), 10, labels=range(1, 11))
dentro = cli.groupby("decil", observed=True).apply(lambda q: pd.Series({
    "default real %": np.average(q.target, weights=q.w) * 100,
    "σ mediana": q.sig.median(),
    "AUC de σ": roc_auc_score(q.target, q.sig, sample_weight=q.w)}), include_groups=False)
dentro.index.name = "decil de nivel"
r.dato("Correlación entre volatilidad y nivel", rho, 2)
r.tabla(dentro, "sigma_dentro_de_deciles", dec=3,
        titulo="Dentro de cada decil de nivel: ¿más volatilidad = más default? (AUC > 0,5 = sí)")

# ── Figura ─────────────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(7.5, 6.5))
graficos.diagonal(ax)
for m, color, mk in [(logit, COLOR["referencia"], "s"), (indiv, COLOR["falla"], "o"), (comun, COLOR["alterno"], "^")]:
    graficos.calibracion(ax, evaluacion.tabla_calibracion(pred[m.nombre], te),
                         f"{m.nombre} · AUC {num(tabla.loc[m.nombre, 'AUC'], 3)}", color, mk)
ax.set_title("Barrera clásica: la σ de cada cliente arruina el modelo")
ax.legend(loc="upper left", fontsize=10)
graficos.nota(fig, "Cada punto es un decil de riesgo predicho (clientes de test). Escalas logarítmicas.")
r.figura(fig, "barrera_clasica", "calibración de la barrera clásica contra el logit")

auc = tabla["AUC"]
r.conclusion(
    f"Con la volatilidad de cada cliente, la barrera ordena peor (AUC {num(auc[indiv.nombre], 2)} contra "
    f"{num(auc[logit.nombre], 2)} del logit) y exagera el riesgo de los peores deciles. La σ estimada con 13 "
    "meses es demasiado ruidosa para el papel que le da la fórmula (la distancia se mide en unidades de σ).",
    f"Con una σ común para todos, la barrera casi iguala al logit (AUC {num(auc[comun.nombre], 3)}) y calibra bien.",
    f"Pero esa σ común es {num(sig_comun / s_diff, 1)} veces el movimiento real de P_2. La opción necesita "
    "'inventar' volatilidad para explicar los defaults: algo del riesgo no es movimiento. Eso motiva el modelo del script 05.",
    "Matiz: la volatilidad no es irrelevante. Dentro de cada decil de nivel predice un poco (AUC por encima de 0,5 "
    "en la mayoría), pero en el total queda tapada por el nivel, con el que está correlacionada.")
