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
crudo = datos.cargar_panel(limpio=False)
lab = datos.cargar_etiquetas()
limpio = crudo.copy()
limpio[config.VARIABLE] = limpieza.quitar_ruido_amex(limpio[config.VARIABLE])

r.tabla(limpieza.integridad(crudo, lab).to_frame("valor"), "integridad", dec=2, titulo="1. Integridad del panel")
ruido = limpieza.ruido_amex(crudo[config.VARIABLE])
r.tabla(ruido.to_frame("valor"), "ruido_amex", dec=3, titulo="2. Ruido agregado por AMEX a P_2")
r.tabla(limpieza.rangos(limpio, lab), "rangos", dec=3, titulo="3. Valores fuera de [0, 1]: ¿errores o señal?")
fal = limpieza.faltantes(crudo, lab)
r.tabla(fal, "faltantes", dec=2, titulo="4. Faltantes de P_2: ¿son al azar?")
pic = limpieza.picos(limpio)
r.tabla(pic.to_frame("valor"), "picos", dec=3, titulo="5. Picos aislados (sube y vuelve al mes siguiente)")
r.paso("comparando formas de medir el nivel actual")
niv = limpieza.opciones_de_nivel(limpio, lab)
r.tabla(niv, "nivel_actual", dec=4, titulo="6. ¿Cómo medir el nivel actual? (AUC, todos los clientes)")
cob = limpieza.cobertura(limpio, lab)
r.tabla(cob, "cobertura", dec=2, titulo="7. Cobertura: historia disponible por cliente")
mens, pend = limpieza.deriva(limpio)
r.dato("8. Deriva: cambio del P_2 promedio de la población por mes", pend, 4)

decisiones = pd.DataFrame([
    ("Ruido de AMEX", f"P_2 tiene {num(ruido.iloc[0])} valores distintos, pero solo {num(ruido.iloc[1])} a 2 decimales; "
                      "la parte fraccionaria es uniforme", "Se quita: piso(100·x)/100"),
    ("Fuera de [0, 1]", "Con P_2 < 0 cae más de la mitad; con P_2 > 1 casi nadie", "Se conservan: son señal"),
    ("Faltantes", f"Si a veces falta P_2, el default es {num(fal.loc['falta a veces', 'default real %'], 1)}% "
                  f"(vs {num(fal.loc['nunca falta', 'default real %'], 1)}%)", "Se descartan las filas; se documenta el sesgo"),
    ("Picos aislados", f"{num(pic.iloc[0], 2)}% de las filas", "Se conservan: los saltos son parte del fenómeno"),
    ("Nivel actual", f"El último valor ordena mejor (AUC {num(niv.AUC.iloc[0], 3)}) que promedios recientes",
     "Se usa el último valor"),
    ("Cobertura", f"{num(cob.loc['1 a 5 resúmenes', '% de clientes'], 1)}% tiene menos de 6 resúmenes y cae más",
     "Comparaciones con 6+; la barrera borrosa se evalúa también con 1-5"),
    ("Deriva", f"El P_2 promedio baja {num(abs(pend), 4)} por mes", "Despreciable frente a la barrera borrosa; se documenta"),
], columns=["tema", "evidencia", "decisión"]).set_index("tema")
r.tabla(decisiones, "decisiones", titulo="Resumen de decisiones")

# ── Figura ─────────────────────────────────────────────────────────────────────
fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(16, 4.8))
x = crudo[config.VARIABLE].dropna()
a1.hist((x * 100) % 1, bins=40, density=True, color=COLOR["referencia"], label="Observado")
a1.axhline(1, color=COLOR["falla"], lw=2, ls="--", label="Uniforme (ruido puro)")
a1.set_ylim(0, 1.5); a1.legend(loc="upper right", fontsize=10)
a1.set_title("Ruido de AMEX: decimales al azar"); a1.set_xlabel("Parte fraccionaria de 100·P_2 crudo")
a1.set_ylabel("Densidad"); graficos.coma(a1, "ambos")
rg = limpieza.rangos(limpio, lab)
a2.bar(range(len(rg)), rg["default real %"], color=[COLOR["falla"], COLOR["falla"], COLOR["principal"],
                                                     COLOR["principal"], COLOR["principal"]])
a2.set_xticks(range(len(rg)), rg.index, rotation=20); a2.set_yscale("log"); graficos.pct_log(a2)
a2.set_title("Fuera de [0, 1] no es error: es señal"); a2.set_ylabel("Default real")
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
    f"AMEX le sumó ruido a P_2: los {num(ruido.iloc[0])} 'valores distintos' son en realidad "
    f"{num(ruido.iloc[1])} niveles de 0,01. Lo quitamos. Igual, frente a un movimiento mensual de 0,037, P_2 "
    "se puede tratar como continua.",
    "Los valores extremos y los saltos NO se limpian: son justamente los clientes y los eventos que importan "
    "para el riesgo. Recortarlos sería borrar la señal.",
    "Dos sesgos a declarar: los faltantes no son al azar y los clientes con poca historia caen más. "
    "Por eso la barrera borrosa también se evalúa sobre ellos.")
