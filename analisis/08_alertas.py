"""08 · La barrera como alerta temprana (protocolo pre-registrado en PROTOCOLO_08.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from barrera import alertas, datos, evaluacion, graficos  # noqa: E402
from barrera.graficos import COLOR  # noqa: E402
from barrera.reporte import Reporte, num  # noqa: E402

ORIGEN = 6                                   # t0: el resumen 7 es "hoy"
PERCENTILES = [10, 20, 30]                   # umbrales de acción (políticas más o menos agresivas)
CORTES = np.array([-1, 0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.999, 1.01])   # tramos del script 03
NOMBRES = {"B2": "B2 · browniano BGK (principal)", "B2d": "B2d · browniano exacto mensual",
           "B1": "B1 · browniano σ variograma", "B3": "B3 · browniano σ por nivel",
           "M": "M · matriz de transición", "C": "C · cohorte empírica"}

r = Reporte(
    "08", "La barrera como alerta temprana",
    pregunta="Un banco fija un umbral de acción sobre el score (reducir límite, cobranza preventiva, Stage 2). "
             "¿La fórmula de primer paso de un browniano predice la probabilidad de que cada cliente cruce ese "
             "umbral en 1 a 6 meses tan bien como una matriz de transición? ¿Extrapola mejor a horizontes no "
             "observados? Acá la barrera es CONOCIDA: la fija el banco.",
    como="Protocolo pre-registrado (PROTOCOLO_08.md, commiteado antes de correr). Clientes con 13 resúmenes. "
         "Se estima con clientes de train y resúmenes 1 a 7; se evalúa en clientes de test desde el resumen 7 "
         "hacia adelante (fuera de muestra y fuera de tiempo). Umbrales: percentiles 10, 20 y 30 de P_2. "
         "C1: precisión a 1-6 meses. C2: se estima solo con 4 resúmenes y se predice a 4-6 meses.")

graficos.estilo()
r.paso("cargando datos")
panel = datos.cargar_panel()
lab = datos.cargar_etiquetas()
train_ids = datos.split_clientes(lab.index)
ids = sorted(datos.clientes_completos(panel))
d = panel[panel.customer_ID.isin(set(ids))]
X = d[config.VARIABLE].values.reshape(-1, config.RESUMENES_COMPLETOS).astype(float)
cid = d.customer_ID.values[:: config.RESUMENES_COMPLETOS]
w = lab.w.reindex(cid).values.astype(float)
es_train = pd.Index(cid).isin(train_ids)        # np.isin con texto es cuadrático
Xtr, wtr, Xte, wte = X[es_train], w[es_train], X[~es_train], w[~es_train]
r.dato("Clientes con 13 resúmenes (train / test)", f"{num(len(Xtr))} / {num(len(Xte))}")

umbrales = {f"p{q}": alertas.percentil_ponderado(Xtr[:, ORIGEN], wtr, q) for q in PERCENTILES}
r.dato("Umbrales de acción (P_2)", " · ".join(f"{k} = {num(v, 2)}" for k, v in umbrales.items()))


def correr(tmax, horizontes):
    """Estima todo con los resúmenes 0..tmax de train y evalúa en test desde ORIGEN."""
    s_obs = alertas.sigma_observada(Xtr, tmax)
    s_var = alertas.sigma_variograma(Xtr, tmax)
    s_tramo = alertas.sigma_por_tramo(Xtr, tmax, CORTES)
    filas = []
    for nombre_L, L in umbrales.items():
        P, bM = alertas.matriz_markov(Xtr, wtr, L, tmax)
        tasas, bC = alertas.tasas_cohorte(Xtr, wtr, L, tmax)
        arriba = Xte[:, ORIGEN] > L
        S0, wv, Xv = Xte[arriba, ORIGEN], wte[arriba], Xte[arriba]
        sig3 = s_tramo[np.digitize(S0, CORTES[1:-1])]
        for h in horizontes:
            y = alertas.cruzo(Xv, L, ORIGEN, h)
            pred = {"B2": alertas.prob_browniano(S0, L, s_obs, h),
                    "B2d": alertas.prob_browniano_discreto(S0, L, s_obs, h),
                    "B1": alertas.prob_browniano(S0, L, s_var, h),
                    "B3": alertas.prob_browniano(S0, L, sig3, h),
                    "M": alertas.prob_markov(S0, L, P, bM, h)}
            if h <= tmax:
                pred["C"] = alertas.prob_cohorte(S0, L, tasas, bC, h)
            cli = pd.DataFrame({"target": y, "w": wv})
            for m, p in pred.items():
                cal = evaluacion.tabla_calibracion(p, cli)
                filas.append({"umbral": nombre_L, "h": h, "modelo": m,
                              "Brier": alertas.brier(p, y, wv),
                              "predicho %": np.average(p, weights=wv) * 100,
                              "observado %": np.average(y, weights=wv) * 100,
                              "error calib. pp": (cal["observado_%"] - cal["predicho_%"]).abs().mean(),
                              "AUC": roc_auc_score(y, p, sample_weight=wv)})
    return pd.DataFrame(filas), {"σ observada": s_obs, "σ variograma": s_var}


# ── C1: precisión en el rango observado ────────────────────────────────────────
r.paso("C1: estimando con resúmenes 1 a 7, evaluando a 1-6 meses")
c1, sig1 = correr(ORIGEN, range(1, 7))
r.dato("σ observada / σ variograma (ventana 1-7)", f"{num(sig1['σ observada'], 4)} / {num(sig1['σ variograma'], 4)}")
t1 = c1.pivot_table(index="modelo", columns="h", values="Brier", aggfunc="mean").reindex(list(NOMBRES))
t1["media"] = t1.mean(axis=1)
t1.index = [NOMBRES[m] for m in t1.index]
t1.index.name = "Brier (prom. 3 umbrales) · horizonte"
r.tabla(t1 * 1000, "c1_brier", dec=2, titulo="C1 · Brier score × 1000 (más bajo = mejor)")
cal1 = c1.pivot_table(index="modelo", columns="h", values="error calib. pp", aggfunc="mean").reindex(list(NOMBRES))
cal1.index = [NOMBRES[m] for m in cal1.index]
cal1.index.name = "error de calibración (pp) · horizonte"
r.tabla(cal1, "c1_calibracion", dec=2, titulo="C1 · Error de calibración por decil (pp, prom. 3 umbrales)")
niv = c1[c1.h == 6].pivot_table(index="modelo", columns="umbral", values=["predicho %", "observado %"])
niv = niv.reindex(list(NOMBRES))
niv.index = [NOMBRES[m] for m in niv.index]
niv.columns = [f"{a} · {b}" for a, b in niv.columns]
niv.index.name = "a 6 meses"
r.tabla(niv, "c1_nivel_6m", dec=2, titulo="C1 · Probabilidad media de cruce a 6 meses: predicha vs observada")

# ── C2: extrapolación ──────────────────────────────────────────────────────────
r.paso("C2: estimando solo con resúmenes 1 a 4, evaluando a 4-6 meses")
c2, sig2 = correr(3, range(4, 7))
t2 = c2.pivot_table(index="modelo", columns="h", values="Brier", aggfunc="mean").reindex(
    [m for m in NOMBRES if m != "C"])
t2["media"] = t2.mean(axis=1)
t2.index = [NOMBRES[m] for m in t2.index]
t2.index.name = "Brier (prom. 3 umbrales) · horizonte"
r.tabla(t2 * 1000, "c2_brier", dec=2, titulo="C2 · Brier score × 1000, extrapolando (estimado con 4 resúmenes)")

# ── Veredicto (reglas fijadas en el protocolo) ────────────────────────────────
b2_1, m_1 = t1.loc[NOMBRES["B2"], "media"], t1.loc[NOMBRES["M"], "media"]
b2_2, m_2 = t2.loc[NOMBRES["B2"], "media"], t2.loc[NOMBRES["M"], "media"]
C1 = b2_1 <= 1.05 * m_1
C2 = b2_2 < m_2
veredicto = {(True, True): "la barrera es útil para alertas tempranas",
             (False, True): "útil solo para extrapolar horizontes",
             (True, False): "tan buena como la matriz con un parámetro, pero sin ventaja al extrapolar",
             (False, False): "no útil: la matriz de transición es mejor para este uso"}[(C1, C2)]
crit = pd.DataFrame({
    "B2 (Brier×1000)": [b2_1 * 1000, b2_2 * 1000], "M (Brier×1000)": [m_1 * 1000, m_2 * 1000],
    "B2 ÷ M": [b2_1 / m_1, b2_2 / m_2], "regla": ["B2 ≤ 1,05 × M", "B2 < M"],
    "cumple": ["sí" if C1 else "no", "sí" if C2 else "no"]}, index=["C1 · precisión", "C2 · extrapolación"])
crit.index.name = "criterio pre-registrado"
r.tabla(crit, "veredicto", dec=3, titulo="Criterios pre-registrados (modelo principal B2 contra la matriz M)")
r.dato("VEREDICTO (según el protocolo)", veredicto)
b2d_1, b2d_2 = t1.loc[NOMBRES["B2d"], "media"], t2.loc[NOMBRES["B2d"], "media"]
r.dato("Exploratorio · B2d ÷ M en C1 y C2", f"{num(b2d_1 / m_1, 3)} y {num(b2d_2 / m_2, 3)}")

# ── Figura ─────────────────────────────────────────────────────────────────────
fig, (a1, a2) = plt.subplots(1, 2, figsize=(13.5, 5.4))
q = c1[c1.umbral == "p20"]
obs = q[q.modelo == "M"].set_index("h")["observado %"]
a1.plot(obs.index, obs.values, "o", color=COLOR["dato"], ms=9, label="Observado (test)", zorder=5)
for m, color, ls in [("B2", COLOR["principal"], "-"), ("B2d", COLOR["principal"], ":"),
                     ("B1", COLOR["falla"], "-"), ("M", COLOR["referencia"], "-"), ("C", COLOR["alterno"], "--")]:
    s = q[q.modelo == m].set_index("h")["predicho %"]
    a1.plot(s.index, s.values, ls=ls, color=color, lw=2.2, label=NOMBRES[m])
a1.set_xlabel("Horizonte (meses)"); a1.set_ylabel("P(cruzar el umbral) media, %")
a1.set_title(f"Umbral p20 (P_2 ≤ {num(umbrales['p20'], 2)}): predicho vs observado")
a1.legend(loc="upper left", fontsize=9.5); graficos.coma(a1)
for m, color, mk in [("B2", COLOR["principal"], "o"), ("B2d", COLOR["alterno"], "^"),
                     ("B1", COLOR["falla"], "s"), ("B3", COLOR["dato"], "D")]:
    for c, tabla, ls in [("C1", c1, "-"), ("C2", c2, "--")]:
        rel = (tabla[tabla.modelo == m].groupby("h").Brier.mean()
               / tabla[tabla.modelo == "M"].groupby("h").Brier.mean())
        a2.plot(rel.index, rel.values, ls=ls, marker=mk, color=color, lw=1.8,
                label=f"{NOMBRES[m].split(' · ')[0]} {c}")
a2.axhline(1, color=COLOR["referencia"], lw=1.5)
a2.axhline(1.05, color=COLOR["referencia"], lw=1, ls=":")
a2.set_xlabel("Horizonte (meses)"); a2.set_ylabel("Brier ÷ Brier de la matriz (1 = empate)")
a2.set_title("Barrera contra matriz de transición\n(— estimado con 7 meses · - - con 4, extrapolando)", fontsize=12)
a2.legend(loc="upper right", fontsize=8.5, ncol=2); graficos.coma(a2)
graficos.nota(fig, "Clientes de test con 13 resúmenes, desde el resumen 7. Pesos ×20 a los que no caen en default. "
                   "Línea punteada: margen de 5% del criterio C1.")
r.figura(fig, "alertas", "probabilidad de cruzar un umbral de acción: barrera contra matriz de transición")

mejor_C1 = t1["media"].idxmin()
r.conclusion(
    f"Veredicto pre-registrado: {veredicto}. En C1, el Brier de la barrera principal (B2) es "
    f"{num(b2_1 / m_1, 2)} veces el de la matriz de transición (regla: ≤ 1,05). En C2, extrapolando a 4-6 "
    f"meses con solo 4 resúmenes, es {num(b2_2 / m_2, 2)} veces (regla: < 1).",
    f"El mejor modelo en C1 es {mejor_C1}. La expectativa escrita antes de correr era que la matriz ganara en "
    f"C1 {'y así fue' if not C1 else 'y no fue así'}.",
    f"Exploratorio (no cuenta para el veredicto): con la probabilidad exacta para monitoreo mensual (B2d), la "
    f"razón contra la matriz es {num(b2d_1 / m_1, 2)} en C1 y {num(b2d_2 / m_2, 2)} en C2.",
    f"Exploratorio, y es lo más importante para lo que sigue: la barrera con la volatilidad del variograma (B1, "
    f"sin el ruido de medición) casi empata con la matriz: {num(t1.loc[NOMBRES['B1'], 'media'] / m_1, 3)} en C1 y "
    f"{num(t2.loc[NOMBRES['B1'], 'media'] / m_2, 3)} en C2, con un solo parámetro contra una matriz de 100 a 150 valores. B2 "
    "exagera los cruces porque su σ incluye ruido que no se acumula (el script 03 ya lo mostraba): elegirla como "
    "principal fue un error de diseño del protocolo. Pero el veredicto se respeta: confirmar B1 requiere un test "
    "nuevo, registrado antes, sobre datos que no se hayan mirado.",
    "Este test valida (o no) la dinámica del score para un umbral que fija el banco. No dice nada de la "
    "relación entre cruzar un umbral y caer en default, que para provisiones de toda la vida (IFRS 9) "
    "necesitaría datos con fecha de default.")
