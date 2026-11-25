"""02 · El subyacente: ¿P_2 sirve como "salud crediticia" mensual?"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from barrera import datos, graficos, series  # noqa: E402
from barrera.graficos import COLOR  # noqa: E402
from barrera.reporte import Reporte, num  # noqa: E402

r = Reporte(
    "02", "El subyacente",
    pregunta="Para usar una opción necesitamos un 'precio' de cada persona: una variable mensual, continua, "
             "que se mueva y que esté relacionada con el default. ¿P_2 cumple?",
    como="Miramos la estructura del panel de AMEX (resúmenes mensuales por cliente) y, para P_2, si es continua, "
         "si se mueve mes a mes y cuánto separa a los que caen de los que no. Después, si además del nivel "
         "importa la tendencia: a igual nivel, ¿caen más los que vienen bajando?")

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
r.dato("P_2: resolución sin el ruido de AMEX", "0,01")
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


# ── ¿Importa la tendencia, a igual nivel? ──────────────────────────────────────
# Comparar tendencias entre todos los clientes mezcla dos cosas: los que caen están más abajo Y vienen bajando.
# Para aislar la tendencia, la comparamos DENTRO de cada decil del nivel actual.
r.paso("midiendo la tendencia dentro de cada decil de nivel")
UMBRAL = 0.05     # cambio en 3 meses ≈ 2/3 del movimiento típico en ese plazo (0,037·√3 ≈ 0,065)
res = series.resumen_por_cliente(panel)[["S0", "mu"]].join(series.cambio_reciente(panel).rename("d3"), how="inner")
res = res.join(lab, how="inner")
r.dato("Clientes con 6+ resúmenes", len(res))
r.dato("Tendencia mediana (por mes), cayeron / no cayeron",
       f"{num(res[res.target == 1].mu.median(), 4)} / {num(res[res.target == 0].mu.median(), 4)}")
res["decil"] = pd.qcut(res.S0.rank(method="first"), 10, labels=range(1, 11))
res["rumbo"] = np.select([res.d3 <= -UMBRAL, res.d3 >= UMBRAL], ["bajó", "subió"], "estable")


def _por_decil(q):
    tasa = lambda z: np.average(z.target, weights=z.w) * 100 if len(z) else np.nan
    return pd.Series({
        "default real %": tasa(q),
        "bajó %": tasa(q[q.rumbo == "bajó"]),
        "estable %": tasa(q[q.rumbo == "estable"]),
        "subió %": tasa(q[q.rumbo == "subió"]),
        "AUC del cambio en 3 meses": roc_auc_score(q.target, -q.d3, sample_weight=q.w),
        "AUC de la tendencia (13 meses)": roc_auc_score(q.target, -q.mu, sample_weight=q.w),
    })


tend = res.groupby("decil", observed=True).apply(_por_decil, include_groups=False)
tend.index.name = "decil de nivel"
r.tabla(tend, "tendencia_dentro_de_deciles", dec=3,
        titulo=f"A igual nivel: default real según el rumbo de los últimos 3 meses (bajó/subió más de "
               f"{num(UMBRAL, 2)}; AUC > 0,5 = bajar predice default)")
riesgo_bajo = tend.loc[1, "bajó %"] / tend.loc[1, "subió %"]
r.dato("Decil 1: default de los que bajaron ÷ los que subieron", riesgo_bajo, 1, " veces")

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

fig, ax = plt.subplots(figsize=(10, 5.2))
ancho = 0.27
for k, (col, color) in enumerate([("bajó %", COLOR["falla"]), ("estable %", COLOR["referencia"]),
                                  ("subió %", COLOR["principal"])]):
    ax.bar(tend.index.astype(int) + (k - 1) * ancho, tend[col], ancho, color=color,
           label=col.replace(" %", "") + " en los últimos 3 meses")
ax.set_yscale("log"); graficos.pct_log(ax); ax.set_xticks(range(1, 11))
ax.set_xlabel("Decil del nivel actual de P_2 (1 = peor)"); ax.set_ylabel("Default real (escala log)")
ax.set_title("A igual nivel, bajar importa solo cerca del borde")
ax.legend(loc="upper right")
graficos.nota(fig, f"Clientes con 6+ resúmenes. Bajó/subió: cambio de P_2 en los últimos 3 meses de más de "
                   f"{num(UMBRAL, 2)}. Tasas reponderadas a la escala real.")
r.figura(fig, "tendencia", "default por decil de nivel según el rumbo reciente")

r.conclusion(
    "Sin el ruido de AMEX, P_2 tiene una resolución de 0,01: frente a un movimiento mensual de casi 0,04 se "
    "puede tratar como continua. Casi no tiene faltantes y se mueve todos los meses: "
    "prácticamente ningún cliente la tiene constante. Es lo que faltaba en los datos de pagos sí/no.",
    f"Sola, ordena muy bien el riesgo (AUC {num(auc, 2)}): el default real cae de forma monótona a lo largo de los deciles.",
    f"La tendencia importa, pero solo cerca del borde. En el peor decil de nivel, los que bajaron más de "
    f"{num(UMBRAL, 2)} en 3 meses caen {num(riesgo_bajo, 1)} veces más que los que subieron "
    f"({num(tend.loc[1, 'bajó %'], 0)}% contra {num(tend.loc[1, 'subió %'], 0)}%), y el efecto se apaga hasta el "
    "decil 3. Del decil 4 en adelante no hay diferencia, y en los deciles altos hasta se invierte levemente (con "
    "tasas de default de décimas de punto). El nivel separa muchísimo más (de 25% a 0,015%), así que en el total "
    "la tendencia agrega poco y el modelo usa solo el nivel (script 05). Lo que queda sin usar está en los "
    "clientes más riesgosos.",
    "Conclusión: P_2 puede jugar el papel del 'precio' de la opción, la salud crediticia del cliente. "
    "Limitación: es anónima; AMEX solo dice que pertenece al grupo de variables de pago.")
