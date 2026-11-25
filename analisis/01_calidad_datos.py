"""01 · Calidad de los datos: qué limpiamos, qué no, y por qué."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from barrera import datos, graficos, limpieza  # noqa: E402
from barrera.graficos import COLOR  # noqa: E402
from barrera.reporte import Reporte, num  # noqa: E402

r = Reporte(
    "01", "Calidad de los datos",
    pregunta="Antes de modelar: ¿los datos tienen errores, ruido, outliers o huecos que puedan sesgar los "
             "resultados? ¿Qué hay que limpiar y qué hay que dejar como está?",
    como="Revisamos integridad, ruido agregado por AMEX, valores fuera de rango, faltantes, picos aislados, "
         "cómo medir el nivel actual, cobertura y deriva. Cada regla de limpieza se decide con evidencia; "
         "las que se aplican están en barrera/limpieza.py.")

graficos.estilo()
r.paso("cargando panel crudo y etiquetas")
ENTERAS = ["R_2", "R_4", "D_92"]      # variables que en realidad son enteras: muestran el ruido sin ambigüedad
crudo = datos.cargar_panel([config.VARIABLE, *ENTERAS], limpio=False)
lab = datos.cargar_etiquetas()
train_ids = datos.split_clientes(lab.index)
limpio = crudo[["customer_ID", "S_2", "t", config.VARIABLE]].copy()
limpio[config.VARIABLE] = limpieza.quitar_ruido_amex(limpio[config.VARIABLE])

r.tabla(limpieza.integridad(crudo, lab).to_frame("valor"), "integridad", dec=2, titulo="1. Integridad del panel")
firma = limpieza.firma_ruido(crudo, ENTERAS)
r.tabla(firma, "ruido_firma", dec=4, titulo="2a. Ruido de AMEX: en variables enteras, todo valor cae en [k, k + 0,01)")
rp2 = limpieza.ruido_en_p2(crudo[config.VARIABLE])
r.tabla(rp2.to_frame("valor"), "ruido_p2", dec=4, titulo="2b. Ruido en P_2: los valores 'mayores a 1' eran el tope + ruido")
rg = limpieza.rangos(limpio, lab)
r.tabla(rg, "rangos", dec=3, titulo="3. Valores extremos de P_2 (ya limpia): ¿errores o señal?")
fal = limpieza.faltantes(crudo, lab)
r.tabla(fal, "faltantes", dec=2, titulo="4. Faltantes de P_2: ¿son al azar?")
pic = limpieza.picos(limpio)
r.tabla(pic.to_frame("valor"), "picos", dec=3, titulo="5. Picos aislados (sube y vuelve al mes siguiente)")
r.paso("comparando formas de medir el nivel actual")
niv = limpieza.opciones_de_nivel(limpio, lab, train_ids)
r.tabla(niv, "nivel_actual", dec=4, titulo="6. ¿Cómo medir el nivel actual? (AUC, clientes de train)")
r.paso("comparando tiempo por resumen contra tiempo calendario")
esp = limpieza.espaciado(limpio, lab, train_ids)
r.tabla(esp, "espaciado", dec=4, titulo="7. Resúmenes no exactamente mensuales: ¿importa? (clientes de test)")
cob = limpieza.cobertura(limpio, lab)
r.tabla(cob, "cobertura", dec=2, titulo="8. Cobertura: historia disponible por cliente")
mens, pend = limpieza.deriva(limpio)
r.dato("9. Deriva: cambio del P_2 promedio de la población por mes", pend, 4)

dif_esp = abs(esp.iloc[0, 1] - esp.iloc[1, 1])
decisiones = pd.DataFrame([
    ("Ruido de AMEX", f"En {', '.join(ENTERAS)} el {num(firma.iloc[:, 1].min(), 0)}% de los valores cae en [k, k + 0,01); "
                      f"en P_2, el {num(rp2.iloc[0], 1)}% de las filas superaba 1 solo por ruido",
     "Se quita: piso(100·x)/100 (resolución 0,01)"),
    ("Valores negativos", f"Con P_2 < 0 cae el {num(rg.loc['menor a 0', 'default real %'], 0)}%; el ruido solo suma",
     "Se conservan: son señal"),
    ("Faltantes", f"Si a veces falta P_2, el default es {num(fal.loc['falta a veces', 'default real %'], 1)}% "
                  f"(vs {num(fal.loc['nunca falta', 'default real %'], 1)}%)", "Se descartan las filas; se documenta el sesgo"),
    ("Picos aislados", f"{num(pic.iloc[0], 2)}% de las filas", "Se conservan: los saltos son parte del fenómeno"),
    ("Nivel actual", f"El último valor ordena mejor (AUC {num(niv.AUC.iloc[0], 3)}) que promedios recientes",
     "Se usa el último valor"),
    ("Espaciado irregular", f"Medir en meses calendario cambia el AUC de la barrera clásica en {num(dif_esp, 4)}",
     "Se cuenta un mes por resumen (más simple, mismo resultado)"),
    ("Cobertura", f"{num(cob.loc['1 a 5 resúmenes', '% de clientes'], 1)}% tiene menos de 6 resúmenes y cae más",
     "Comparaciones con 6+; la barrera borrosa se evalúa también con 1-5"),
    ("Deriva", f"El P_2 promedio baja {num(abs(pend), 4)} por mes", "Despreciable frente a la barrera borrosa; se documenta"),
], columns=["tema", "evidencia", "decisión"]).set_index("tema")
r.tabla(decisiones, "decisiones", titulo="Resumen de decisiones")

# ── Figura ─────────────────────────────────────────────────────────────────────
fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(16, 4.8))
x = crudo["R_2"].dropna()
a1.hist(x[x < 0.05], bins=50, color=COLOR["referencia"], label="R_2 = 0 + ruido")
a1.hist(x[x > 0.95] - 1, bins=50, color=COLOR["falla"], alpha=0.7, label="R_2 = 1 + ruido (corrido −1)")
a1.axvline(0.01, color=COLOR["dato"], ls="--", lw=1.5)
a1.text(0.0115, a1.get_ylim()[1] * 0.85, "0,01", fontsize=10)
a1.set_xlim(-0.002, 0.03); a1.set_yscale("log")
a1.set_title("Ruido de AMEX: +Uniforme(0; 0,01)"); a1.set_xlabel("R_2 crudo (variable binaria)")
a1.set_ylabel("Filas (escala log)"); a1.legend(loc="upper right", fontsize=9.5); graficos.coma(a1, "x")
a2.bar(range(len(rg)), rg["default real %"], color=[COLOR["falla"], COLOR["falla"], COLOR["principal"],
                                                     COLOR["principal"], COLOR["principal"]])
a2.set_xticks(range(len(rg)), rg.index, rotation=20); a2.set_yscale("log"); graficos.pct_log(a2)
a2.set_title("Debajo de 0 no es error: es señal"); a2.set_ylabel("Default real")
a3.bar(range(len(cob)), cob["default real %"], color=COLOR["alterno"])
for i, (n, p) in enumerate(zip(cob["% de clientes"], cob["default real %"])):
    a3.text(i, p + 0.08, f"{num(n, 1)}% de\nclientes", ha="center", fontsize=9.5)
a3.set_xticks(range(len(cob)), cob.index, rotation=20); a3.set_ylabel("Default real (%)")
a3.set_title("Poca historia, más riesgo"); a3.set_ylim(0, cob["default real %"].max() * 1.35); graficos.coma(a3)
graficos.nota(fig, "Fuente: AMEX Default Prediction (Kaggle). Tasas reponderadas a la escala real (negativos ×20).")
fig.tight_layout()
r.figura(fig, "calidad", "ruido de AMEX, valores extremos y cobertura")

r.conclusion(
    "Los datos están íntegros: sin duplicados, todas las etiquetas tienen historia y todos los clientes terminan "
    "en marzo de 2018.",
    "AMEX sumó ruido Uniforme(0; 0,01) a todas las variables: en las que son enteras se ve sin ambigüedad. "
    f"En P_2 producía valores apenas mayores a 1 ({num(rp2.iloc[0], 1)}% de las filas) que eran el tope de la "
    "escala. Lo quitamos; el costo es una resolución de 0,01, chica frente a un movimiento mensual de 0,037.",
    "Los valores negativos y los saltos NO se limpian: son justamente los clientes y los eventos que importan "
    "para el riesgo. Recortarlos sería borrar la señal.",
    f"Que los resúmenes no sean exactamente mensuales no importa: medir en días reales cambia el AUC en "
    f"{num(dif_esp, 4)}.",
    "Dos sesgos a declarar: los faltantes no son al azar y los clientes con poca historia caen más. "
    "Por eso la barrera borrosa también se evalúa sobre ellos.")
