"""07 · Robustez: ¿los resultados dependen del split o de haber elegido P_2?"""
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

OTRAS = ["D_48", "D_61", "B_9"]   # otras variables mensuales con señal fuerte (grupos atraso y saldo)

r = Reporte(
    "07", "Robustez",
    pregunta="¿Los resultados del script 05 se sostienen con otras particiones train/test y con otras variables "
             "como subyacente, o son una casualidad de P_2 y de un split?",
    como=f"(a) Repetimos todo con {config.N_SPLITS_ROBUSTEZ} splits distintos (incluido el variograma). "
         f"(b) Repetimos el modelo usando {', '.join(OTRAS)} en lugar de P_2, orientadas para que alto = sano.")

graficos.estilo()
r.paso("cargando datos")
panel = datos.cargar_panel([config.VARIABLE, *OTRAS])
lab = datos.cargar_etiquetas()
fin = datos.fecha_final(panel)
base = series.resumen_por_cliente(panel)
completos = datos.clientes_completos(panel)


def correr(resumen, train_ids, completos_col, col):
    cli = series.preparar_clientes(resumen, lab, fin, train_ids)
    cli, signo = series.orientar(cli)
    tr, te = cli[cli.train], cli[~cli.train]
    tr.attrs = cli.attrs
    s_diff, _ = series.difusion(series.variograma(panel, completos_col & train_ids, col))
    borrosa = modelos.barrera_borrosa(s_diff)
    t, _ = evaluacion.comparar([modelos.Logit(["S0"], nombre="logit"), modelos.Probit(nombre="probit"),
                                modelos.Logit(["S0"], spline=True, nombre="spline"),
                                modelos.barrera_clasica("comun"), borrosa], tr, te)
    ec = t["Error calibración pp"]
    return {"AUC (logit = borrosa)": t.loc[borrosa.nombre, "AUC"],
            "AUC barrera clásica": t.loc["Barrera clásica (σ común)", "AUC"],
            "error calib. borrosa (pp)": ec[borrosa.nombre], "error calib. logit (pp)": ec["logit"],
            "error calib. probit (pp)": ec["probit"], "error calib. spline (pp)": ec["spline"],
            "s_diff": s_diff, "s_link": float(np.exp(borrosa.params[1])), "B0": float(borrosa.params[0])}


# ── (a) Splits ─────────────────────────────────────────────────────────────────
filas = []
for s in range(config.N_SPLITS_ROBUSTEZ):
    r.paso(f"split {s + 1} de {config.N_SPLITS_ROBUSTEZ}")
    filas.append({"split": s + 1, **correr(base, datos.split_clientes(lab.index, semilla=1000 + s),
                                          completos, config.VARIABLE)})
sp = pd.DataFrame(filas).set_index("split")
sp["borrosa calibra mejor que logit"] = (sp["error calib. borrosa (pp)"] < sp["error calib. logit (pp)"]).astype(float)
sp["borrosa calibra mejor que probit"] = (sp["error calib. borrosa (pp)"] < sp["error calib. probit (pp)"]).astype(float)
resumen = pd.DataFrame({"media": sp.mean(), "desvío": sp.std(), "mínimo": sp.min(), "máximo": sp.max()})
r.tabla(resumen, "splits", dec=4, titulo=f"(a) P_2 en {config.N_SPLITS_ROBUSTEZ} splits distintos")

# ── (b) Otras variables ────────────────────────────────────────────────────────
filas = []
train_base = datos.split_clientes(lab.index)
for col in [config.VARIABLE, *OTRAS]:
    r.paso(f"subyacente {col}")
    filas.append({"subyacente": col, **correr(series.resumen_por_cliente(panel, col), train_base,
                                             datos.clientes_completos(panel, col), col)})
ov = pd.DataFrame(filas).set_index("subyacente")
ov["parte umbral %"] = 100 * ov.s_link ** 2 / (ov.s_link ** 2 + ov.s_diff ** 2 * config.HORIZONTE_MESES)
r.tabla(ov, "otras_variables", dec=3, titulo="(b) Otras variables como subyacente (split base)")

# ── Figura ─────────────────────────────────────────────────────────────────────
fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5))
x = np.arange(len(ov))
for k, (nombre, col, color) in enumerate([("Logit lineal", "error calib. logit (pp)", COLOR["referencia"]),
                                          ("Probit", "error calib. probit (pp)", COLOR["alterno"]),
                                          ("Barrera borrosa", "error calib. borrosa (pp)", COLOR["principal"]),
                                          ("Spline", "error calib. spline (pp)", COLOR["dato"])]):
    a1.bar(x + (k - 1.5) * 0.2, ov[col], 0.2, color=color, label=nombre)
a1.set_xticks(x, ov.index); a1.set_ylabel("Error de calibración (pp por decil)"); graficos.coma(a1)
a1.set_title("Con cada subyacente, la borrosa\ncalibra parecido al probit"); a1.legend(loc="upper left", fontsize=10)
for nombre, col, color, mk in [("Logit lineal", "error calib. logit (pp)", COLOR["referencia"], "s"),
                               ("Probit", "error calib. probit (pp)", COLOR["alterno"], "v"),
                               ("Barrera borrosa", "error calib. borrosa (pp)", COLOR["principal"], "o"),
                               ("Logit flexible (spline)", "error calib. spline (pp)", COLOR["dato"], "^")]:
    a2.plot(sp.index, sp[col], marker=mk, color=color, label=nombre)
a2.set_xlabel("Split"); a2.set_ylabel("Error de calibración (pp por decil)"); a2.set_xticks(sp.index)
a2.set_ylim(0, 1.05); graficos.coma(a2)
a2.set_title(f"P_2 en {config.N_SPLITS_ROBUSTEZ} splits: calibración estable")
graficos.nota(fig, "Cada split reparte los clientes en train (70%) y test (30%) con otra semilla; "
                   "el variograma y la calibración se rehacen en cada uno.")
r.figura(fig, "robustez", "calibración por subyacente y por split")

gana = int(sp["borrosa calibra mejor que logit"].sum())
gana_p = int(sp["borrosa calibra mejor que probit"].sum())
mejor = ov["error calib. borrosa (pp)"] < ov["error calib. logit (pp)"]
ganan, pierden = list(ov.index[mejor]), list(ov.index[~mejor])
r.conclusion(
    f"En {config.N_SPLITS_ROBUSTEZ} splits los parámetros son estables (s_link entre {num(sp.s_link.min(), 3)} y "
    f"{num(sp.s_link.max(), 3)}; s_diff = {num(sp.s_diff.mean(), 4)}). La barrera borrosa calibra mejor que el "
    f"logit lineal en {gana} de {config.N_SPLITS_ROBUSTEZ}, pero mejor que el probit solo en {gana_p} de "
    f"{config.N_SPLITS_ROBUSTEZ} (error medio {num(sp['error calib. borrosa (pp)'].mean(), 2)} contra "
    f"{num(sp['error calib. probit (pp)'].mean(), 2)} pp). El spline calibra mejor que todos.",
    f"Con otras variables, fijando la volatilidad en la observada, el umbral explica siempre más del "
    f"{num(ov['parte umbral %'].min(), 0)}%. Es el mismo patrón que con P_2, pero hereda la misma limitación: "
    "la división sale de fijar la volatilidad, no la deciden los datos (script 05). Lo robusto es que en todas "
    "las variables el movimiento observado en 4 meses es chico frente a la dispersión que hace falta para "
    "explicar los defaults.",
    "En calibración contra el logit lineal, la barrera borrosa gana con "
    + (", ".join(ganan) if ganan else "ninguna variable") + " y pierde con "
    + (", ".join(pierden) if pierden else "ninguna") + ": esa ventaja depende del subyacente.",
    "P_2 es la variable que mejor ordena el riesgo de las probadas, por eso es el subyacente del TP.")
