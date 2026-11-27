"""03 · El movimiento: ¿P_2 se mueve como un browniano? ¿Cuánto se mueve por mes?"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import norm  # noqa: E402

from barrera import datos, graficos, series  # noqa: E402
from barrera.graficos import COLOR  # noqa: E402
from barrera.reporte import Reporte, num  # noqa: E402

r = Reporte(
    "03", "El movimiento",
    pregunta="La opción supone que la salud crediticia camina al azar (browniano). ¿Es razonable para P_2? "
             "¿Y de qué tamaño es el paso típico por mes (la volatilidad)?",
    como="Variograma: medimos cuánto cambia P_2 en 1, 2, …, 12 meses. En un browniano la varianza del cambio "
         "crece en línea recta con el tiempo, y la pendiente es la volatilidad² por mes. Solo clientes de train "
         "con los 13 resúmenes completos. Al final, si el paso es el mismo en todos los niveles de P_2 (el modelo "
         "usa una sola volatilidad para todos).")

graficos.estilo()
r.paso("cargando panel")
panel = datos.cargar_panel()
lab = datos.cargar_etiquetas()
train = datos.split_clientes(lab.index)
ids = datos.clientes_completos(panel) & train

vario = series.variograma(panel, ids)
s_diff, ruido = series.difusion(vario)
pend = s_diff ** 2
vario["recta browniana"] = pend * vario.h + ruido
vario["razón vs h=1"] = vario.varianza / vario.varianza.iloc[0]
r.dato("Clientes usados (train, 13 resúmenes)", len(ids))
r.tabla(vario.set_index("h"), "variograma", dec=5, titulo="Varianza del cambio de P_2 según el horizonte h (meses)")
resid = vario.varianza[vario.h >= 2] - vario["recta browniana"][vario.h >= 2]
r2 = 1 - (resid ** 2).sum() / ((vario.varianza[vario.h >= 2] - vario.varianza[vario.h >= 2].mean()) ** 2).sum()
r.dato("Ajuste lineal (R², h = 2 a 12)", r2, 4)
r.dato("Volatilidad mensual s_diff = √pendiente", s_diff, 4)
r.dato("Ruido de medición (varianza que no se acumula)", ruido, 5)

# ── Saltos: ¿los cambios mensuales son normales? ──────────────────────────────
d = panel[panel.customer_ID.isin(ids)]
dx = d.groupby("customer_ID")[config.VARIABLE].diff().dropna()
z = (dx - dx.mean()) / dx.std()
curt = float(pd.Series(dx).kurt())
mas3 = float((z.abs() > 3).mean())
r.dato("Curtosis en exceso de los cambios (normal = 0)", curt, 1)
r.dato("Cambios de más de 3 desvíos (normal = 0,27%)", mas3 * 100, 2, "%")
lag = d.assign(dx=d.groupby("customer_ID")[config.VARIABLE].diff())
lag["dx_prev"] = lag.groupby("customer_ID").dx.shift()
lag = lag.dropna(subset=["dx", "dx_prev"])
rho = float(np.corrcoef(lag.dx, lag.dx_prev)[0, 1])
r.dato("Correlación entre un cambio y el siguiente", rho, 3)


# ── ¿La volatilidad es la misma en todos los niveles? ─────────────────────────
# El modelo usa una sola s_diff para todos. P_2 está acotada (tope en 1), así que es esperable que cerca de
# los bordes se mueva distinto. Lo que importa es la zona donde está la barrera (P_2 bajo).
r.paso("midiendo el movimiento por tramo de nivel")
CORTES = [-1, 0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.999, 1.01]
pn = series.movimiento_por_nivel(panel, ids, CORTES)
pn.index = ["menor a 0", *pn.index[1:-2], "0,9 a 1", "1 (tope)"]
pn.index.name = "nivel de P_2 al partir"
pn["σ ÷ s_diff"] = pn["σ mensual"] / s_diff
r.tabla(pn, "movimiento_por_nivel", dec=4, titulo="Movimiento de P_2 según el nivel del que parte")
zona = pn.iloc[:3]                                   # P_2 < 0,2: la zona de la barrera (B0 ≈ −0,1 en el script 05)
s_zona = float(np.sqrt(np.average(zona["σ mensual"] ** 2, weights=zona.filas)))
r.dato("σ mensual en la zona de la barrera (P_2 < 0,2)", s_zona, 4)
r.dato("σ en esa zona ÷ s_diff", s_zona / s_diff, 1, " veces")

# ── Figura ─────────────────────────────────────────────────────────────────────
fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5))
a1.plot(vario.h, vario.varianza, "o", color=COLOR["dato"], ms=7, label="Observado")
hh = np.linspace(0, 12, 50)
a1.plot(hh, pend * hh + ruido, color=COLOR["principal"], lw=2.5, label=f"Browniano + ruido (σ = {num(s_diff, 3)}/mes)")
a1.set_xlabel("Horizonte h (meses)"); a1.set_ylabel("Var[P_2(t+h) − P_2(t)]")
a1.set_title("La varianza crece en línea recta: browniano")
a1.legend(loc="upper left"); a1.set_xlim(0, 12.5); a1.set_ylim(0, None)
bins = np.linspace(-8, 8, 81)
a2.hist(z[z.abs() <= 8], bins=bins, density=True, color=COLOR["principal"], alpha=0.6, label="Cambios mensuales observados")
a2.plot(bins, norm.pdf(bins), color=COLOR["falla"], lw=2, label="Normal")
a2.set_yscale("log"); a2.set_ylim(1e-5, 1)
a2.set_xlabel("Cambio mensual de P_2 (en desvíos)"); a2.set_ylabel("Densidad (escala log)")
a2.set_title("…pero con colas pesadas: hay saltos")
a2.legend(loc="upper left", fontsize=10)
graficos.coma(a1)
graficos.nota(fig, "Clientes de train con 13 resúmenes completos. La recta se ajusta con h = 2 a 12 "
                   "(el punto h = 1 incluye ruido mes a mes que no se acumula).")
r.figura(fig, "movimiento", "variograma y distribución de los cambios mensuales")

fig, ax = plt.subplots(figsize=(10, 5.2))
xs = np.arange(len(pn))
ax.bar(xs, pn["σ mensual"], color=COLOR["principal"])
ax.axhline(s_diff, color=COLOR["falla"], ls="--", lw=2, label=f"s_diff común del modelo ({num(s_diff, 3)})")
ax.set_xticks(xs); ax.set_xticklabels(pn.index, rotation=35, ha="right")
ax.set_xlabel("Nivel de P_2 del que parte"); ax.set_ylabel("σ mensual (sin ruido de medición)")
ax.set_title("Cerca del borde P_2 se mueve más")
ax.legend(loc="upper right"); graficos.coma(ax)
graficos.nota(fig, "Clientes de train con 13 resúmenes. σ = pendiente del variograma entre h = 1 y h = 3 "
                   "en cada tramo de nivel de partida.", y=-0.1)
r.figura(fig, "nivel", "volatilidad de P_2 según el nivel")

r.conclusion(
    f"La varianza del cambio crece casi exactamente en línea recta con el horizonte (R² {num(r2, 3)}): "
    "en escalas de meses, P_2 se comporta como un browniano. Eso habilita la matemática de la opción.",
    f"El paso típico es chico: s_diff = {num(s_diff, 3)} por mes, con P_2 entre 0 y 1. Este número NO se ajusta "
    "a los defaults: es el movimiento real del puntaje, y es el que usa el modelo.",
    f"Los cambios tienen colas pesadas (curtosis {num(curt, 0)}; los movimientos de más de 3 desvíos son "
    f"{num(mas3 / 0.0027, 0)} veces más frecuentes que en una normal): además del paseo al azar hay saltos.",
    f"El paso no es igual en todos los niveles: cerca del borde (P_2 < 0,2) es {num(s_zona, 3)} por mes, "
    f"{num(s_zona / s_diff, 1)} veces la s_diff común, y cerca del tope es menor. La volatilidad única es una "
    "simplificación, pero no cambia el ajuste: el script 05 muestra que cualquier volatilidad entre 0,25 y "
    "2 veces s_diff ajusta igual.",
    "Además hay algo de vuelta a la media en los extremos: desde P_2 < 0 el cambio medio es "
    f"+{num(pn['cambio medio a 1 mes'].iloc[0], 3)} por mes y desde el tope, {num(pn['cambio medio a 1 mes'].iloc[-1], 3)}. "
    "En el medio, donde está casi toda la población, el cambio medio es prácticamente cero, como supone el modelo.")
