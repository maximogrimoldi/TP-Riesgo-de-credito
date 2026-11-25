"""06 · Los horizontes: calibrar una vez y predecir a 6, 8 y 10 meses."""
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

CORTES = [13, 11, 9, 7]   # usar los primeros j resúmenes: el horizonte pasa a ser 4 + (13 − j) meses

r = Reporte(
    "06", "Los horizontes",
    pregunta="La ventaja de un modelo de opciones es que el horizonte T es un insumo: calibrado una vez, "
             "debería servir para cualquier plazo. ¿Funciona si lo calibramos a 4 meses y lo usamos a 6, 8 y 10?",
    como="Clientes con los 13 resúmenes. Calibramos todo con la historia completa (T = 4 meses) y después "
         "'volvemos en el tiempo': usamos solo los primeros 11, 9 o 7 resúmenes, de modo que el default queda a "
         "6, 8 o 10 meses. Los modelos de opciones solo cambian T; el logit no sabe del horizonte. Como techo, un "
         "logit reentrenado para cada horizonte.")

graficos.estilo()
r.paso("cargando datos")
panel = datos.cargar_panel()
lab = datos.cargar_etiquetas()
train_ids = datos.split_clientes(lab.index)
completos = datos.clientes_completos(panel)
p13 = panel[panel.customer_ID.isin(completos)]
fin = datos.fecha_final(p13)
s_diff, _ = series.difusion(series.variograma(panel, completos & train_ids))
C = {j: series.preparar_clientes(series.resumen_por_cliente(p13, hasta=j), lab, fin, train_ids) for j in CORTES}
r.dato("Clientes con 13 resúmenes completos", len(C[13]))

r.paso("calibrando con la historia completa (j = 13, T = 4)")
tr13 = C[13][C[13].train]; tr13.attrs = C[13].attrs
fijos = [modelos.barrera_clasica("comun"), modelos.barrera_borrosa(s_diff), modelos.digital_borrosa(s_diff),
         modelos.Logit(["S0"], nombre="Logit calibrado a 4 meses (ignora T)")]
for m in fijos:
    m.ajustar(tr13)

filas, estatica = [], {}
for j in CORTES:
    r.paso(f"evaluando con {j} resúmenes")
    te, trj = C[j][~C[j].train], C[j][C[j].train]
    oraculo = modelos.Logit(["S0"], nombre="Logit reentrenado para cada horizonte (techo)").ajustar(trj)
    for m in fijos + [oraculo]:
        e = evaluacion.evaluar(m.predecir(te), te)
        filas.append({"horizonte (meses)": round(te["T"].mean()), "modelo": m.nombre, **e})
    p_T, p_0 = fijos[1].predecir(te), fijos[1].predecir(te.assign(T=1e-9))
    estatica[round(te["T"].mean())] = np.average(p_0, weights=te.w) / np.average(p_T, weights=te.w) * 100
res = pd.DataFrame(filas)
tabla = res.pivot(index="modelo", columns="horizonte (meses)", values="PD media predicha %")
tabla["default observado %"] = res.groupby("modelo")["Default observado %"].first()
r.tabla(tabla, "pd_media", dec=2, titulo="PD media predicha (%) según el horizonte")
r.tabla(res.pivot(index="modelo", columns="horizonte (meses)", values="AUC"), "auc", dec=3,
        titulo="AUC según el horizonte")
r.tabla(res.pivot(index="modelo", columns="horizonte (meses)", values="Error calibración pp"), "error_calibracion",
        dec=2, titulo="Error de calibración por decil (puntos porcentuales)")
est = pd.Series(estatica, name="% de la PD que ya está en T = 0").to_frame()
est.index.name = "horizonte (meses)"
r.tabla(est, "parte_estatica", dec=0,
        titulo="Barrera borrosa: parte de la PD media que no depende del horizonte")

# ── Figura ─────────────────────────────────────────────────────────────────────
estilos = {fijos[0].nombre: (COLOR["falla"], "o", "-"), fijos[1].nombre: (COLOR["principal"], "o", "-"),
           fijos[2].nombre: (COLOR["alterno"], "^", "-"), fijos[3].nombre: (COLOR["referencia"], "s", "-"),
           "Logit reentrenado para cada horizonte (techo)": (COLOR["dato"], "", ":")}
fig, (a1, a2) = plt.subplots(1, 2, figsize=(13.5, 5.4))
for nombre, (color, mk, ls) in estilos.items():
    q = res[res.modelo == nombre].sort_values("horizonte (meses)")
    a1.plot(q["horizonte (meses)"], q["PD media predicha %"], marker=mk, ls=ls, color=color, lw=2, label=nombre)
    a2.plot(q["horizonte (meses)"], q["AUC"], marker=mk, ls=ls, color=color, lw=2)
obs = res["Default observado %"].iloc[0]
a1.axhline(obs, color=COLOR["dato"], lw=1, ls="--")
a1.text(3.9, obs * 0.82, "default observado", va="top", fontsize=10)
a1.set_xlabel("Horizonte (meses)"); a1.set_ylabel("PD media predicha (%)")
a1.set_title("Calibrado a 4 meses, usado a más plazo"); a1.set_xticks([4, 6, 8, 10])
a2.set_xlabel("Horizonte (meses)"); a2.set_ylabel("AUC")
a2.set_title("Capacidad de ordenar\n(borrosa, digital y logits: idénticos, todos ordenan por P_2)", fontsize=12)
graficos.coma(a1); graficos.coma(a2)
a2.set_xticks([4, 6, 8, 10])
fig.legend(loc="lower center", ncol=3, fontsize=10, bbox_to_anchor=(0.5, 0.0))
graficos.nota(fig, "Clientes de test con 13 resúmenes. Límite del test: la etiqueta es la misma en todos los "
                   "horizontes, por eso el default observado no cambia.")
fig.subplots_adjust(bottom=0.27)
r.figura(fig, "horizontes", "PD media y AUC según el horizonte, con una sola calibración")

pd10 = tabla[10]
ec10 = res[res["horizonte (meses)"] == 10].set_index("modelo")["Error calibración pp"]
r.conclusion(
    f"La barrera clásica, que necesitaba inflar la volatilidad, se desborda al alargar el plazo: a 10 meses "
    f"predice {num(pd10[fijos[0].nombre], 1)}% contra {num(obs, 1)}% observado. La volatilidad inventada se "
    "multiplica por √T, y además ordena peor.",
    f"La barrera borrosa no se desborda ({num(pd10[fijos[1].nombre], 2)}% a 10 meses, error de calibración "
    f"{num(ec10[fijos[1].nombre], 2)} pp, parecido al del logit que ignora el horizonte: "
    f"{num(ec10[fijos[3].nombre], 2)} pp). Pero no es porque acierte cómo crece el riesgo: entre el "
    f"{num(min(estatica.values()), 0)}% y el {num(max(estatica.values()), 0)}% de su PD ya está en T = 0 y no "
    "depende del plazo, así que crece poco con el horizonte y se comporta parecido al logit.",
    f"La digital borrosa calibra algo mejor a plazos largos ({num(ec10[fijos[2].nombre], 2)} pp), por la misma "
    "razón: crece todavía menos con T.",
    "Límite: este test no puede validar la estructura temporal. Al recortar la historia, la etiqueta sigue "
    "siendo 'default en los 4 meses posteriores a marzo de 2018', y todos los clientes sobrevivieron hasta "
    "entonces. El modelo predice 'tocar el borde en cualquier momento antes de T'; lo observado es 'caer en una "
    "ventana al final, habiendo sobrevivido antes'. Por eso la tasa observada no cambia con el horizonte. El "
    "test descarta modelos que exageran (la clásica), pero no prueba nada sobre la barrera borrosa.")
