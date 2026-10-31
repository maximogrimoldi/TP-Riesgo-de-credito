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
         "con los 13 resúmenes completos.")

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

r.conclusion(
    f"La varianza del cambio crece casi exactamente en línea recta con el horizonte (R² {num(r2, 3)}): "
    "en escalas de meses, P_2 se comporta como un browniano. Eso habilita la matemática de la opción.",
    f"El paso típico es chico: s_diff = {num(s_diff, 3)} por mes, con P_2 entre 0 y 1. Este número NO se ajusta "
    "a los defaults: es el movimiento real del puntaje, y es el que usa el modelo.",
    f"Los cambios tienen colas pesadas (curtosis {num(curt, 0)}; los movimientos de más de 3 desvíos son "
    f"{num(mas3 / 0.0027, 0)} veces más frecuentes que en una normal): además del paseo al azar hay saltos.")
