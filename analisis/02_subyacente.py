"""02 · El subyacente: ¿P_2 sirve como "salud crediticia" mensual?"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from barrera import datos, graficos  # noqa: E402
from barrera.graficos import COLOR  # noqa: E402
from barrera.reporte import Reporte, num  # noqa: E402

r = Reporte(
    "02", "El subyacente",
    pregunta="Para usar una opción necesitamos un 'precio' de cada persona: una variable mensual, continua, "
             "que se mueva y que esté relacionada con el default. ¿P_2 cumple?",
    como="Miramos la estructura del panel de AMEX (resúmenes mensuales por cliente) y, para P_2, si es continua, "
         "si se mueve mes a mes y cuánto separa a los que caen de los que no.")

graficos.estilo()
r.paso("cargando panel y etiquetas")
panel = datos.cargar_panel()
lab = datos.cargar_etiquetas()
x = panel[config.VARIABLE]

# ── Estructura del panel ───────────────────────────────────────────────────────
n_res = panel.groupby("customer_ID").size()
dias = panel.groupby("customer_ID").S_2.diff().dt.days.dropna()
r.dato("Clientes", len(lab))
r.dato("Resúmenes mensuales (filas)", len(panel))
r.dato("Clientes con los 13 resúmenes", (n_res == 13).mean() * 100, 1, "%")
r.dato("Días entre resúmenes (mediana)", float(dias.median()), 0)
r.dato("Default en el archivo (submuestreado por Kaggle)", lab.target.mean() * 100, 1, "%")
r.dato("Default real (pesando ×20 a los que no caen)", np.average(lab.target, weights=lab.w) * 100, 2, "%")

# ── ¿Continua? ¿Se mueve? ──────────────────────────────────────────────────────
cambios = panel.groupby("customer_ID")[config.VARIABLE].diff()
desvio = panel.groupby("customer_ID")[config.VARIABLE].std().dropna()   # clientes con >= 2 resúmenes
constantes = desvio.eq(0).mean()
r.dato("P_2: niveles distintos (sin el ruido de AMEX)", int(x.nunique()))
r.dato("P_2: faltantes", x.isna().mean() * 100, 2, "%")
r.dato("P_2: rango (percentil 1 a 99)", f"{num(np.nanpercentile(x, 1), 2)} a {num(np.nanpercentile(x, 99), 2)}")
r.dato("Clientes con P_2 constante (σ = 0, entre los de 2+ resúmenes)", constantes * 100, 2, "%")
r.dato("Cambio mensual típico de P_2 (desvío)", float(cambios.std()), 4)

# ── ¿Se relaciona con el default? ──────────────────────────────────────────────
ultimo = panel.groupby("customer_ID").tail(1).set_index("customer_ID")[[config.VARIABLE]].join(lab).dropna()
auc = roc_auc_score(ultimo.target, -ultimo[config.VARIABLE], sample_weight=ultimo.w)
r.dato("AUC del último P_2 (solo, sin modelo)", auc, 3)
ultimo["decil"] = pd.qcut(ultimo[config.VARIABLE], 10, labels=range(1, 11))
tabla = ultimo.groupby("decil", observed=True).apply(lambda q: pd.Series({
    "P_2 desde": q[config.VARIABLE].min(), "P_2 hasta": q[config.VARIABLE].max(),
    "default real %": np.average(q.target, weights=q.w) * 100}), include_groups=False)
tabla.index.name = "decil de P_2"
r.tabla(tabla, "default_por_decil", dec=3, titulo="Default real por decil del último P_2 (1 = más bajo)")

# ── Figura ─────────────────────────────────────────────────────────────────────
r.paso("armando figura")
completos = datos.clientes_completos(panel)
tray = panel[panel.customer_ID.isin(completos)].join(lab, on="customer_ID")
fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5))
a1.bar(tabla.index.astype(int), tabla["default real %"], color=COLOR["principal"])
a1.set_yscale("log"); graficos.pct_log(a1); a1.set_xticks(range(1, 11))
a1.set_xlabel("Decil del último P_2 (1 = peor)"); a1.set_ylabel("Default real (escala log)")
a1.set_title("Más P_2, menos default")
for y_, nombre, color in [(1, "Cayeron en default", COLOR["falla"]), (0, "No cayeron", COLOR["principal"])]:
    g = tray[tray.target == y_].groupby("t")[config.VARIABLE]
    q25, q50, q75 = g.quantile(0.25), g.median(), g.quantile(0.75)
    meses = q50.index + 1
    a2.plot(meses, q50, color=color, lw=2.5, label=nombre)
    a2.fill_between(meses, q25, q75, color=color, alpha=0.15)
a2.set_xlabel("Resumen mensual"); a2.set_ylabel("P_2 (mediana y rango intercuartil)")
a2.set_title("Los que caen vienen más abajo… y bajando")
a2.legend(loc="lower left"); a2.set_xticks(range(1, 14))
graficos.nota(fig, "Fuente: AMEX Default Prediction (Kaggle). Tasas reponderadas a la escala real (negativos ×20).")
r.figura(fig, "subyacente", "default por decil de P_2 y trayectorias típicas")

r.conclusion(
    f"P_2 toma {num(int(x.nunique()))} niveles de 0,01 (ya sin el ruido de AMEX): frente a un movimiento mensual "
    "de casi 0,04 se puede tratar como continua. Casi no tiene faltantes y se mueve todos los meses: "
    "prácticamente ningún cliente la tiene constante. Es lo que faltaba en los datos de pagos sí/no.",
    f"Sola, ordena muy bien el riesgo (AUC {num(auc, 2)}): el default real cae de forma monótona a lo largo de los deciles.",
    "Conclusión: P_2 puede jugar el papel del 'precio' de la opción, la salud crediticia del cliente. "
    "Limitación: es anónima; AMEX solo dice que pertenece al grupo de variables de pago.")
