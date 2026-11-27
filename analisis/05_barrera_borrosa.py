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
             "umbral de quiebre (barrera borrosa), ¿la opción predice bien sin inventar volatilidad? ¿Y aporta algo "
             "más que una curva bien elegida sobre P_2?",
    como="Opción barrera down-and-in sobre P_2. Volatilidad = s_diff (script 03), fija, igual para todos y NO "
         "ajustada a los defaults. La barrera de cada cliente es incierta: B ~ Normal(B0, s_link²). Solo se calibran "
         "dos números en train: B0 (dónde está el borde en promedio) y s_link (cuán borroso es). La comparamos con un "
         "logit y con un probit sobre el nivel, que tienen también dos parámetros pero ninguna opción detrás.")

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
probit = modelos.Probit()
clasica = modelos.barrera_clasica("comun")
borrosa = modelos.barrera_borrosa(s_diff)
con_mu = modelos.barrera_borrosa(s_diff, usar_tendencia=True)
tabla, pred = evaluacion.comparar([logit, probit, spline, clasica, borrosa, con_mu], tr, te)
r.tabla(tabla, "comparacion", dec=3, titulo="Clientes de test (horizonte de la etiqueta: 4 meses)")
r.dato("Parámetros de la barrera borrosa", borrosa.describir())
r.dato("¿Por qué el AUC es idéntico al del logit y al del probit?",
       "los tres son funciones crecientes del nivel S0: ordenan igual por construcción")
corr_probit = float(np.corrcoef(pred[borrosa.nombre], pred[probit.nombre])[0, 1])
r.dato("Correlación entre las PD de la barrera borrosa y del probit (test)", corr_probit, 5)

# ── ¿De dónde viene el riesgo? ────────────────────────────────────────────────
s_link = float(np.exp(borrosa.params[1]))
mov = s_diff * np.sqrt(config.HORIZONTE_MESES)
parte_umbral = s_link ** 2 / (s_link ** 2 + mov ** 2)
r.dato("Incertidumbre del umbral (s_link)", s_link, 3)
r.dato("Movimiento en 4 meses (s_diff·√4)", mov, 3)
r.dato("Parte de la incertidumbre total que es del umbral", parte_umbral * 100, 0, "%")

# ── ¿Los datos separan movimiento de umbral? ──────────────────────────────────
# La división "umbral vs movimiento" depende de haber FIJADO la volatilidad en s_diff. Para ver si los datos
# la sostienen, fijamos la volatilidad en distintos múltiplos de s_diff, recalibramos B0 y s_link cada vez y
# miramos el ajuste. Si el ajuste es igual para muchos valores, la división no la deciden los datos.
r.paso("perfil de verosimilitud: recalibrando con distintas volatilidades fijas")
nll = lambda p_, c: modelos.log_verosimilitud_negativa(p_, c.target.values, c.w.values)
perfil = {}
for k in [0.25, 0.5, 1, 2, 3, 5]:
    m = modelos.barrera_borrosa(s_diff * k).ajustar(tr)
    sl, mv = float(np.exp(m.params[1])), s_diff * k * np.sqrt(config.HORIZONTE_MESES)
    perfil[f"{num(k, 2)} × s_diff"] = {"volatilidad mensual": s_diff * k, "s_link": sl,
                                       "parte del umbral %": sl ** 2 / (sl ** 2 + mv ** 2) * 100,
                                       "logloss train": nll(m.predecir(tr), tr), "logloss test": nll(m.predecir(te), te)}
perfil = pd.DataFrame(perfil).T
perfil.index.name = "volatilidad fija"
r.tabla(perfil, "perfil_volatilidad", dec=5,
        titulo="Perfil: el ajuste casi no cambia con la volatilidad que se fije (B0 y s_link se recalibran)")
plano = perfil[perfil["logloss test"] <= perfil["logloss test"].min() * 1.001]
r.dato("Rango de volatilidades con ajuste a menos de 0,1% del mejor",
       f"{plano.index[0]} a {plano.index[-1]} (parte del umbral: {num(plano['parte del umbral %'].min(), 0)}% a "
       f"{num(plano['parte del umbral %'].max(), 0)}%)")

# ── ¿Cuánto de la PD depende del horizonte? ───────────────────────────────────
# Con B ~ Normal(B0, s_link²), parte de los clientes tiene su barrera POR ENCIMA del nivel actual: para el
# modelo ya cayeron en T = 0. Esa parte de la PD no depende del horizonte.
p0 = borrosa.predecir(te.assign(T=1e-9))
parte_estatica = float(np.average(p0, weights=te.w) / np.average(pred[borrosa.nombre], weights=te.w))
r.dato("Parte de la PD media que ya está en T = 0 (no depende del horizonte)", parte_estatica * 100, 0, "%")

# ── Sensibilidad: ¿y si el cliente se mueve más cerca del borde? (script 03) ──
# P_2 se mueve más en la zona baja, que es donde está la barrera. Rehacemos el modelo con la volatilidad de esa
# zona en lugar de la común, para ver si la conclusión "el riesgo es sobre todo el umbral" depende de eso.
r.paso("rehaciendo la barrera borrosa con la volatilidad de la zona baja")
pn = series.movimiento_por_nivel(panel, datos.clientes_completos(panel) & train_ids, [-1, 0, 0.1, 0.2])
s_zona = float(np.sqrt(np.average(pn["σ mensual"] ** 2, weights=pn.filas)))
zona = modelos.barrera_borrosa(s_zona)
zona.nombre = "Barrera borrosa (σ de la zona baja)"
zona.ajustar(tr)
p_zona = zona.predecir(te)
s_link_z = float(np.exp(zona.params[1]))
mov_z = s_zona * np.sqrt(config.HORIZONTE_MESES)
sens = pd.DataFrame({
    "σ común (s_diff)": {"σ mensual": s_diff, "B0": float(borrosa.params[0]), "s_link": s_link,
                         "parte del umbral %": parte_umbral * 100,
                         **{k: evaluacion.evaluar(pred[borrosa.nombre], te)[k] for k in ("AUC", "Error calibración pp")}},
    "σ de la zona baja (P_2 < 0,2)": {"σ mensual": s_zona, "B0": float(zona.params[0]), "s_link": s_link_z,
                                      "parte del umbral %": s_link_z ** 2 / (s_link_z ** 2 + mov_z ** 2) * 100,
                                      **{k: evaluacion.evaluar(p_zona, te)[k] for k in ("AUC", "Error calibración pp")}},
}).T
r.tabla(sens, "sensibilidad_volatilidad", dec=3,
        titulo="Sensibilidad: la misma barrera borrosa con la volatilidad de la zona donde está el borde")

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
for m, color, mk in [(logit, COLOR["referencia"], "s"), (probit, COLOR["alterno"], "^"),
                     (borrosa, COLOR["principal"], "o")]:
    graficos.calibracion(a1, evaluacion.tabla_calibracion(pred[m.nombre], te),
                         f"{m.nombre} · AUC {num(tabla.loc[m.nombre, 'AUC'], 3)}", color, mk)
a1.set_title("Mismo orden; calibra como un probit"); a1.legend(loc="upper left", fontsize=10)
a2.barh(["Movimiento del\ncliente en 4 meses", "Incertidumbre\ndel umbral"], [mov, s_link],
        color=[COLOR["alterno"], COLOR["principal"]])
for i, v in enumerate([mov, s_link]):
    a2.text(v + 0.005, i, num(v, 3), va="center", fontsize=12)
a2.set_xlabel("Desvío (unidades de P_2)"); a2.set_xlim(0, max(mov, s_link) * 1.25); graficos.coma(a2, "x")
a2.set_title("Con la volatilidad observada, casi toda\nla incertidumbre queda en el umbral")
graficos.nota(fig, "Clientes de test. Izquierda: cada punto es un decil de riesgo predicho (escalas log). "
                   "Derecha: la división depende de fijar la volatilidad en s_diff (ver tabla de perfil).")
r.figura(fig, "barrera_borrosa", "calibración y descomposición de la incertidumbre")

# ── Figura 2: la idea, con los números reales ─────────────────────────────────
# Todo a escala: trayectorias con la volatilidad REAL de P_2 (s_diff) durante el horizonte de 4 meses, y la
# franja del borde con su incertidumbre calibrada (s_link). Es la imagen del resultado: el abanico de
# movimiento es chico frente a lo que no sabemos sobre dónde está el borde.
rng = np.random.default_rng(3)
B0 = float(borrosa.params[0])
T = config.HORIZONTE_MESES
fig, ax = plt.subplots(figsize=(10, 5.6))
for k, a in [(2, 0.07), (1, 0.13), (0.5, 0.2)]:
    ax.axhspan(B0 - k * s_link, B0 + k * s_link, color=COLOR["falla"], alpha=a, lw=0)
ax.axhline(B0, color=COLOR["falla"], lw=2, ls="--")
ax.text(T + 0.15, B0, "borde medio\n(± incertidumbre\nde cada cliente)", color=COLOR["falla"], va="center",
        fontsize=10.5, bbox=dict(facecolor="white", edgecolor="none", alpha=0.9, pad=2))
meses = np.arange(0, T + 1)
tt = np.linspace(0, T, 50)
for S0_ in [0.15, 0.45, 0.8]:
    ax.fill_between(tt, S0_ - 1.96 * s_diff * np.sqrt(tt), S0_ + 1.96 * s_diff * np.sqrt(tt),
                    color=COLOR["principal"], alpha=0.18, lw=0)
    for _ in range(6):
        ax.plot(meses, S0_ + np.cumsum(np.r_[0, s_diff * rng.standard_normal(int(T))]),
                color=COLOR["principal"], alpha=0.6, lw=1.2)
    pd_ = float(borrosa.predecir(pd.DataFrame({"S0": [S0_], "T": [T]}))[0])
    ax.plot(0, S0_, "o", color=COLOR["dato"], ms=8)
    ax.text(-0.12, S0_, f"P_2 = {num(S0_, 2)}\nPD {num(pd_ * 100, 1)}%", ha="right", va="center", fontsize=10.5)
ax.set_xlim(-1.3, T + 1.6); ax.set_ylim(B0 - 2.2 * s_link, 1.0)
ax.set_xticks(range(0, int(T) + 1))
ax.set_xlabel("Meses (horizonte de la etiqueta)"); ax.set_ylabel("Salud crediticia (P_2)"); graficos.coma(ax)
ax.set_title("En 4 meses el cliente se mueve poco;\nlo que no sabemos es dónde está su borde")
graficos.nota(fig, f"Todo a escala real: trayectorias y abanico (95%) con la volatilidad medida de P_2 "
                   f"({num(s_diff, 3)} por mes); franjas del borde: ±0,5, ±1 y ±2 veces s_link = {num(s_link, 2)}. "
                   "PD calculada con la barrera borrosa calibrada.")
r.figura(fig, "idea", "el movimiento real del cliente contra la incertidumbre del borde, a escala")

# ── Calibración en la cola: ¿sigue al probit también en los clientes más riesgosos? ──
cortes_cola = [-1, -0.1, 0, 0.1, 0.2, 0.3, 0.5, 0.7, 1.01]
etiquetas_cola = ["< −0,1", "−0,1 a 0", "0 a 0,1", "0,1 a 0,2", "0,2 a 0,3", "0,3 a 0,5", "0,5 a 0,7", "> 0,7"]
g = pd.cut(te.S0, cortes_cola, right=False, labels=etiquetas_cola)
base = pd.DataFrame({"g": g, "y": te.target.values, "w": te.w.values,
                     **{m.nombre: pred[m.nombre] for m in (borrosa, probit, logit, spline)}})
cola = base.groupby("g", observed=True).apply(lambda q: pd.Series({
    "clientes": len(q), "% de la población": q.w.sum() / base.w.sum() * 100,
    "observado %": np.average(q.y, weights=q.w) * 100,
    **{n: np.average(q[n], weights=q.w) * 100 for n in (borrosa.nombre, probit.nombre, logit.nombre, spline.nombre)}}),
    include_groups=False)
cola.index.name = "nivel de P_2"
r.tabla(cola, "cola", dec=2, titulo="PD media predicha vs default observado por nivel de P_2 (incluye la cola)")

auc = tabla["AUC"]
ec = tabla["Error calibración pp"]
r.conclusion(
    f"El AUC de la barrera borrosa ({num(auc[borrosa.nombre], 3)}) es idéntico al del logit y al del probit por "
    "construcción: los tres ordenan a los clientes por P_2. Lo que los distingue es la calibración.",
    f"La barrera borrosa calibra mejor que el logit lineal ({num(ec[borrosa.nombre], 2)} contra "
    f"{num(ec[logit.nombre], 2)} pp por decil), pero NO mejor que un probit sobre el nivel "
    f"({num(ec[probit.nombre], 2)} pp en este split; en 10 splits empatan, script 07), que tiene los mismos dos "
    f"parámetros y ninguna opción detrás. Sus predicciones tienen correlación {num(corr_probit, 5)}: a 4 meses, "
    "la barrera borrosa ES casi exactamente "
    "un probit. Su ventaja sobre el logit viene de la forma de la curva (normal en lugar de logística), no de la "
    f"opción. El spline calibra mejor que todos ({num(ec[spline.nombre], 2)} pp).",
    f"Con la volatilidad fijada en el movimiento real de P_2, la incertidumbre del umbral (s_link = "
    f"{num(s_link, 2)}) es mucho mayor que lo que el cliente se mueve en 4 meses ({num(mov, 2)}): el "
    f"{num(parte_umbral * 100, 0)}% sería 'dónde está el borde'. Pero los datos no deciden esa división: "
    f"fijando la volatilidad entre {plano.index[0]} y {plano.index[-1]}, el ajuste es prácticamente el mismo y "
    f"la parte del umbral va de {num(plano['parte del umbral %'].min(), 0)}% a "
    f"{num(plano['parte del umbral %'].max(), 0)}%. El {num(parte_umbral * 100, 0)}% es una consecuencia de usar "
    "la volatilidad observada, no una medición. Lo que sí muestran los datos es que a 4 meses la dinámica no "
    f"hace falta: el mejor ajuste se logra con la volatilidad más chica probada ({perfil['logloss test'].idxmin()}).",
    f"Coherente con eso, el {num(parte_estatica * 100, 0)}% de la PD media ya está en T = 0: son clientes cuya "
    "barrera, para el modelo, ya quedó por encima de su nivel actual. Esa parte no cambia con el horizonte.",
    f"Usar la volatilidad de la zona baja ({num(s_zona, 3)} por mes, donde P_2 se mueve más) tampoco cambia el "
    f"ajuste: el umbral explicaría el {num(sens.iloc[1]['parte del umbral %'], 0)}% y el error de calibración "
    f"queda en {num(sens.iloc[1]['Error calibración pp'], 2)} pp.",
    "Sumar la tendencia de cada cliente no ayuda en el total: aunque en el peor decil de nivel informa (script 02), "
    "extrapolarla en línea recta con una pendiente estimada con pocos meses agrega ruido.",
    f"Funciona también con clientes de poca historia (AUC {num(cob.iloc[1]['AUC'], 3)}, PD "
    f"{num(cob.iloc[1]['PD media predicha %'], 2)}% vs {num(cob.iloc[1]['Default observado %'], 2)}% observado): "
    "el modelo solo necesita el nivel actual, así que cubre al 99,5% de los clientes.",
    f"En la cola sigue al probit: con P_2 < −0,1 predice {num(cola.iloc[0][borrosa.nombre], 0)}% contra "
    f"{num(cola.iloc[0][probit.nombre], 0)}% del probit y {num(cola.iloc[0]['observado %'], 0)}% observado (el logit, "
    f"{num(cola.iloc[0][logit.nombre], 0)}%). Comparte con el probit una sobreestimación en ese extremo, que es el "
    f"{num(cola.iloc[0]['% de la población'], 2)}% de la población.",
    "La idea de un umbral incierto con distribución normal no es nueva: es la interpretación original del probit "
    "(Bliss, 1934: cada individuo tiene un umbral de tolerancia y 'cae' si lo supera). Lo que agrega la opción es "
    "el movimiento del cliente y el horizonte, y eso es justamente lo que estos datos no identifican.",
    "Qué aporta entonces: predice igual que un probit, de forma robusta (splits, subyacentes, poca historia, "
    "cola). Lo que agrega es una regla en unidades del score: en 4 meses el cliente se mueve "
    f"{num(mov, 2)}, frente a {num(s_link, 2)} de incertidumbre sobre su borde. A corto plazo, el riesgo es "
    "dónde está cada cliente y no cuánto se mueve. Y da una PD coherente para cualquier horizonte, que acá queda "
    "como supuesto explícito porque no se puede validar.")
