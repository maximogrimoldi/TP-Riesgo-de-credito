"""05 · La barrera borrosa: el modelo del TP."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from barrera import datos, evaluacion, graficos, modelos, series  # noqa: E402
from barrera.graficos import COLOR  # noqa: E402
from barrera.reporte import Reporte, num  # noqa: E402

r = Reporte(
    "05", "La barrera borrosa",
    pregunta="Si separamos lo que el cliente se MUEVE (volatilidad real de P_2) de lo que NO SABEMOS sobre su "
             "umbral de quiebre (barrera borrosa), ¿la opción predice bien sin inventar volatilidad?",
    como="Opción barrera down-and-in sobre P_2. Volatilidad = s_diff (script 03), fija, igual para todos y NO "
         "ajustada a los defaults. La barrera de cada cliente es incierta: B ~ Normal(B0, s_link²). Solo se calibran "
         "dos números en train: B0 (dónde está el borde en promedio) y s_link (cuán borroso es).")

graficos.estilo()
r.paso("cargando datos y armando insumos por cliente")
panel = datos.cargar_panel()
lab = datos.cargar_etiquetas()
train_ids = datos.split_clientes(lab.index)
cli = series.preparar_clientes(series.resumen_por_cliente(panel), lab, datos.fecha_final(panel), train_ids)
tr, te = cli[cli.train], cli[~cli.train]
tr.attrs = cli.attrs
s_diff, _ = series.difusion(series.variograma(panel, datos.clientes_completos(panel) & train_ids))
r.dato("Movimiento real de P_2, s_diff (del variograma, train)", s_diff, 4, " por mes")

r.paso("ajustando modelos")
logit = modelos.Logit(["S0"], nombre="Logit (solo nivel)")
spline = modelos.Logit(["S0"], spline=True, nombre="Logit flexible (spline del nivel)")
clasica = modelos.barrera_clasica("comun")
borrosa = modelos.barrera_borrosa(s_diff)
con_mu = modelos.barrera_borrosa(s_diff, usar_tendencia=True)
tabla, pred = evaluacion.comparar([logit, spline, clasica, borrosa, con_mu], tr, te)
r.tabla(tabla, "comparacion", dec=3, titulo="Clientes de test (horizonte de la etiqueta: 4 meses)")
r.dato("Parámetros de la barrera borrosa", borrosa.describir())
r.dato("¿Por qué el AUC es idéntico al del logit (solo nivel)?",
       "ambos son funciones crecientes del nivel S0: ordenan igual por construcción")

# ── ¿De dónde viene el riesgo? ────────────────────────────────────────────────
s_link = float(np.exp(borrosa.params[1]))
mov = s_diff * np.sqrt(config.HORIZONTE_MESES)
parte_umbral = s_link ** 2 / (s_link ** 2 + mov ** 2)
r.dato("Incertidumbre del umbral (s_link)", s_link, 3)
r.dato("Movimiento en 4 meses (s_diff·√4)", mov, 3)
r.dato("Parte de la incertidumbre total que es del umbral", parte_umbral * 100, 0, "%")

# ── Cobertura: clientes con poca historia (el modelo solo necesita el nivel actual) ──
r.paso("evaluando sobre clientes con 1 a 5 resúmenes")
pocos = panel.dropna(subset=[config.VARIABLE]).groupby("customer_ID").agg(
    S0=(config.VARIABLE, "last"), n=(config.VARIABLE, "size")).join(lab)
pocos = pocos[(pocos.n < config.MIN_RESUMENES) & ~pocos.index.isin(train_ids)].assign(T=config.HORIZONTE_MESES)
cob = pd.DataFrame({
    "clientes de test con 6+ resúmenes": evaluacion.evaluar(pred[borrosa.nombre], te),
    "clientes de test con 1 a 5 resúmenes": evaluacion.evaluar(borrosa.predecir(pocos), pocos)}).T
r.tabla(cob, "cobertura", dec=3, titulo="Cobertura: la misma barrera (calibrada con 6+) sobre clientes con poca historia")

cal = evaluacion.tabla_calibracion(pred[borrosa.nombre], te)
cal.index.name = "decil de riesgo"
r.tabla(cal, "calibracion_borrosa", dec=3, titulo="Barrera borrosa: PD predicha vs default observado por decil")

# ── Figura 1: resultados ───────────────────────────────────────────────────────
fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5.6), gridspec_kw={"width_ratios": [1.15, 1]})
graficos.diagonal(a1)
for m, color, mk in [(logit, COLOR["referencia"], "s"), (borrosa, COLOR["principal"], "o")]:
    graficos.calibracion(a1, evaluacion.tabla_calibracion(pred[m.nombre], te),
                         f"{m.nombre} · AUC {num(tabla.loc[m.nombre, 'AUC'], 3)}", color, mk)
a1.set_title("Mismo orden, mejor calibración que el logit"); a1.legend(loc="upper left", fontsize=10)
a2.barh(["Movimiento del\ncliente en 4 meses", "Incertidumbre\ndel umbral"], [mov, s_link],
        color=[COLOR["alterno"], COLOR["principal"]])
for i, v in enumerate([mov, s_link]):
    a2.text(v + 0.005, i, num(v, 3), va="center", fontsize=12)
a2.set_xlabel("Desvío (unidades de P_2)"); a2.set_xlim(0, max(mov, s_link) * 1.25); graficos.coma(a2, "x")
a2.set_title("El riesgo es sobre todo no saber\ndónde está el borde")
graficos.nota(fig, "Clientes de test. Izquierda: cada punto es un decil de riesgo predicho (escalas log).")
r.figura(fig, "barrera_borrosa", "calibración y descomposición de la incertidumbre")

# ── Figura 2: la idea (para la primera diapositiva) ───────────────────────────
rng = np.random.default_rng(3)
B0 = float(borrosa.params[0])
fig, ax = plt.subplots(figsize=(10, 5.2))
meses = np.arange(0, 13)
for i in range(12):
    camino = 0.45 + np.cumsum(np.r_[0, s_diff * 1.6 * rng.standard_normal(12)])
    ax.plot(meses, camino, color=COLOR["principal"], alpha=0.55, lw=1.4)
for k, a in [(2, 0.08), (1, 0.14), (0.5, 0.22)]:
    ax.axhspan(B0 - k * s_link, B0 + k * s_link, color=COLOR["falla"], alpha=a, lw=0)
ax.axhline(B0, color=COLOR["falla"], lw=2, ls="--")
ax.text(12.2, B0, "barrera\n(borrosa)", color=COLOR["falla"], va="center", fontsize=12)
ax.plot(0, 0.45, "o", color=COLOR["dato"], ms=10)
ax.text(0.2, 0.49, "cliente hoy (P_2)", fontsize=12)
ax.set_xlim(0, 13.8); ax.set_ylim(B0 - 2 * s_link, 0.85)
ax.set_xlabel("Meses"); ax.set_ylabel("Salud crediticia (P_2)"); graficos.coma(ax)
ax.set_title("La idea: un paseo al azar hacia un borde que no vemos con nitidez")
graficos.nota(fig, "Ilustración: trayectorias simuladas. La franja roja representa la incertidumbre sobre "
                   "dónde está el umbral de quiebre de cada cliente.")
r.figura(fig, "idea", "diagrama conceptual del modelo")

auc = tabla["AUC"]
ec = tabla["Error calibración pp"]
r.conclusion(
    f"El AUC de la barrera borrosa ({num(auc[borrosa.nombre], 3)}) es idéntico al del logit con el nivel por "
    "construcción: los dos ordenan a los clientes por P_2. Lo que distingue a los modelos es si las "
    "probabilidades son correctas (calibración), no el orden.",
    f"En calibración, la barrera borrosa (error {num(ec[borrosa.nombre], 2)} pp por decil) mejora al logit lineal "
    f"({num(ec[logit.nombre], 2)} pp) con solo dos parámetros y sin inventar volatilidad. Un logit flexible "
    f"(spline) calibra todavía mejor ({num(ec[spline.nombre], 2)} pp), pero no tiene interpretación ni horizonte.",
    f"La incertidumbre del umbral (s_link = {num(s_link, 2)}) es mucho mayor que lo que el cliente se mueve en 4 "
    f"meses ({num(mov, 2)}): el {num(parte_umbral * 100, 0)}% de la incertidumbre es 'dónde está el borde'. "
    "Dos personas con el mismo P_2 caen en lugares distintos según cosas que P_2 no ve.",
    "Sumar la tendencia de cada cliente no ayuda: extrapolar una tendencia estimada con pocos meses agrega ruido.",
    f"Funciona también con clientes de poca historia (AUC {num(cob.iloc[1]['AUC'], 3)}, PD "
    f"{num(cob.iloc[1]['PD media predicha %'], 2)}% vs {num(cob.iloc[1]['Default observado %'], 2)}% observado): "
    "el modelo solo necesita el nivel actual, así que cubre al 99,5% de los clientes.",
    "El aporte no es predecir mejor: es interpretar. Separa movimiento de incertidumbre del umbral y, por ser "
    "un modelo de opciones, puede responder para cualquier horizonte (script 06).")
