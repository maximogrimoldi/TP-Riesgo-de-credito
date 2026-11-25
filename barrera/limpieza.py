"""Limpieza y diagnóstico de calidad de los datos.

Reglas que se APLICAN (en datos.cargar_panel):
  1. Quitar el ruido Uniforme(0; 0,01) que AMEX sumó a todas las variables: x_limpio = piso(100·x)/100.
     Evidencia: en las variables que en realidad son enteras (R_2, R_4, D_92) el 100% de los valores cae en
     [k, k + 0,01). En P_2, los valores apenas mayores a 1 eran el tope (1,00) más ruido.
     Es la misma limpieza que usaron las soluciones ganadoras de la competencia. Costo: resolución de 0,01.

Reglas que se DECIDIERON NO aplicar (con su evidencia en analisis/01_calidad_datos.py):
  - Valores de P_2 menores a 0: no son errores (el ruido solo suma); son los clientes de más riesgo.
  - Picos aislados / saltos: son raros y son parte del fenómeno (colas pesadas), no ruido a borrar.
  - Suavizar el nivel actual: el último valor ordena mejor que promedios o medianas recientes.
  - Medir el tiempo en días reales en vez de contar resúmenes: no cambia los resultados.
Faltantes: se descartan las filas sin P_2 (el 0,8%) y se documenta que no son aleatorios.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

import config


# ── Reglas aplicadas ───────────────────────────────────────────────────────────
def quitar_ruido_amex(x):
    """AMEX sumó ruido Uniforme(0; 0,01) a cada valor. El piso a 2 decimales recupera el valor original.

    Se calcula en float64: en float32, 1,0099999·100 redondea a 101 y el piso daría 1,01 en vez de 1,00.
    """
    return np.floor(np.asarray(x, dtype="float64") * 100) / 100 if not hasattr(x, "astype") \
        else np.floor(x.astype("float64") * 100) / 100


def limpiar(panel, columnas):
    if config.QUITAR_RUIDO_AMEX:
        for c in columnas:
            panel[c] = quitar_ruido_amex(panel[c])
    return panel


# ── Diagnósticos (para documentar cada decisión) ──────────────────────────────
def _tasa(q):
    """Tasa de default real (ponderada). Grupo vacío → NaN, en lugar de dividir por cero."""
    return np.average(q.target, weights=q.w) * 100 if len(q) else np.nan


def integridad(panel, etiquetas):
    dias = panel.groupby("customer_ID").S_2.diff().dt.days
    return pd.Series({
        "Filas duplicadas (cliente, fecha)": int(panel.duplicated(["customer_ID", "S_2"]).sum()),
        "Clientes del panel sin etiqueta": len(set(panel.customer_ID) - set(etiquetas.index)),
        "Etiquetas sin datos en el panel": len(set(etiquetas.index) - set(panel.customer_ID)),
        "Clientes cuyo último resumen no es de marzo 2018":
            int((panel.groupby("customer_ID").S_2.max().dt.to_period("M") != pd.Period("2018-03", "M")).sum()),
        "Intervalos entre resúmenes > 45 días (%)": (dias > 45).mean() * 100,
        "Intervalos entre resúmenes < 20 días (%)": (dias < 20).mean() * 100,
    })


def firma_ruido(panel_crudo, enteras=("R_2", "R_4", "D_92")):
    """En variables que en realidad son enteras, el ruido deja una firma: todo valor cae en [k, k + 0,01)."""
    filas = {}
    for c in enteras:
        x = panel_crudo[c].dropna()
        frac = x - np.floor(x)
        filas[c] = {"valores enteros distintos": int(np.floor(x).nunique()),
                    "% de valores en [k, k + 0,01)": (frac < 0.01).mean() * 100,
                    "parte decimal máxima": float(frac.max())}
    t = pd.DataFrame(filas).T
    t.index.name = "variable entera"
    return t


def ruido_en_p2(x_crudo):
    x = x_crudo.dropna()
    limpio = quitar_ruido_amex(x)
    return pd.Series({
        "Filas con P_2 crudo > 1 (%)": (x > 1).mean() * 100,
        "Máximo crudo": float(x.max()),
        "Filas con P_2 limpio > 1 (%)": (limpio > 1.0001).mean() * 100,
        "Máximo limpio": float(limpio.max()),
        "Filas en el tope (P_2 limpio = 1) (%)": (limpio > 0.9999).mean() * 100,
        "Mínimo (el ruido solo suma: los negativos son reales)": float(x.min()),
    })


def faltantes(panel, etiquetas, col=config.VARIABLE):
    falta = panel[col].isna().groupby(panel.customer_ID).agg(["sum", "size"])
    cat = np.select([falta["sum"] == 0, falta["sum"] == falta["size"]], ["nunca falta", "falta siempre"], "falta a veces")
    j = pd.DataFrame({"grupo": cat}, index=falta.index).join(etiquetas)
    t = j.groupby("grupo").apply(lambda q: pd.Series({"clientes": len(q), "default real %": _tasa(q)}), include_groups=False)
    t.index.name = f"faltantes de {col}"
    return t


def rangos(panel, etiquetas, col=config.VARIABLE):
    ult = panel.groupby("customer_ID")[col].last().to_frame("x").join(etiquetas).dropna(subset=["x"])
    tope = 0.9999   # P_2 limpio = 1,00 (máximo de la escala)
    cortes = [(-np.inf, 0, "menor a 0"), (0, 0.1, "0 a 0,1"), (0.1, 0.9, "0,1 a 0,9"),
              (0.9, tope, "0,9 a 0,99"), (tope, np.inf, "1 (tope)")]
    filas = {nombre: {"clientes": int(((ult.x >= a) & (ult.x < b)).sum()),
                      "default real %": _tasa(ult[(ult.x >= a) & (ult.x < b)])} for a, b, nombre in cortes}
    t = pd.DataFrame(filas).T
    t.index.name = f"último {col}"
    return t


def picos(panel, col=config.VARIABLE, k=4):
    """Picos aislados: sube (o baja) más de k desvíos y vuelve al mes siguiente."""
    g = panel.groupby("customer_ID")[col]
    d1, d2 = panel[col] - g.shift(1), g.shift(-1) - panel[col]
    sd = d1.std()
    es_pico = (d1.abs() > k * sd) & (d2.abs() > k * sd) & (np.sign(d1) != np.sign(d2))
    return pd.Series({f"Filas con pico aislado (> {k} desvíos ida y vuelta) %": es_pico.mean() * 100,
                      "Clientes con al menos un pico %": es_pico.groupby(panel.customer_ID).any().mean() * 100})


def opciones_de_nivel(panel, etiquetas, train_ids, col=config.VARIABLE):
    """¿Qué resumen de los últimos meses mide mejor el 'nivel actual'? (AUC ponderado, solo clientes de train).

    Es una decisión del modelo, así que se toma sin mirar test.
    """
    d = panel[panel.customer_ID.isin(train_ids)]
    g = d.dropna(subset=[col]).groupby("customer_ID")[col]
    niveles = pd.DataFrame({
        "último valor": g.last(),
        "promedio últimos 3": g.apply(lambda s: s.values[-3:].mean()),
        "mediana últimos 3": g.apply(lambda s: np.median(s.values[-3:])),
        "promedio exponencial (α = 0,6)": g.apply(lambda s: s.ewm(alpha=0.6).mean().values[-1]),
    }).join(etiquetas)
    t = pd.DataFrame({"AUC": {c: roc_auc_score(niveles.target, -niveles[c], sample_weight=niveles.w)
                              for c in niveles.columns if c not in ("target", "w")}})
    t.index.name = "nivel actual medido como"
    return t


def cobertura(panel, etiquetas, col=config.VARIABLE):
    n = panel.dropna(subset=[col]).groupby("customer_ID").size().reindex(etiquetas.index).fillna(0)
    grupos = [("sin ningún P_2", n == 0), ("1 a 5 resúmenes", (n >= 1) & (n < 6)),
              ("6 a 12 resúmenes", (n >= 6) & (n < 13)), ("13 resúmenes", n == 13)]
    t = pd.DataFrame({nombre: {"clientes": int(m.sum()), "% de clientes": m.mean() * 100,
                               "default real %": _tasa(etiquetas[m.values])} for nombre, m in grupos}).T
    t.index.name = "historia disponible"
    return t


def espaciado(panel, etiquetas, train_ids, col=config.VARIABLE):
    """¿Importa que los resúmenes no sean exactamente mensuales?

    Compara tendencia y volatilidad medidas por número de resumen (lo que usa el modelo) contra medidas
    en meses calendario. Se evalúa con los dos modelos que usan tendencia y volatilidad.
    """
    from barrera import datos, evaluacion, modelos, series
    fin = datos.fecha_final(panel)
    filas = {}
    for tiempo in ("resumen", "calendario"):
        c = series.preparar_clientes(series.resumen_por_cliente(panel, col, tiempo=tiempo), etiquetas, fin, train_ids)
        tr, te = c[c.train], c[~c.train]
        tr.attrs = c.attrs
        t, _ = evaluacion.comparar([modelos.Logit(["S0", "mu", "sig"], nombre="logit"),
                                    modelos.barrera_clasica("individual")], tr, te)
        filas[f"por {tiempo}"] = {"AUC logit (nivel, tendencia, volatilidad)": t.iloc[0]["AUC"],
                                  "AUC barrera clásica (σ individual)": t.iloc[1]["AUC"],
                                  "error calib. barrera clásica (pp)": t.iloc[1]["Error calibración pp"],
                                  "volatilidad típica": c.attrs["sigma_tipica"]}
    t = pd.DataFrame(filas).T
    t.index.name = "tiempo medido"
    return t


def deriva(panel, col=config.VARIABLE):
    m = panel.groupby(panel.S_2.dt.to_period("M"))[col].mean()
    pendiente = np.polyfit(np.arange(len(m)), m.values, 1)[0]
    return m, float(pendiente)
