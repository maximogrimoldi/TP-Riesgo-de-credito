"""Métricas, siempre ponderadas (pesos x20 a los que no caen) para estar en la escala real.

AUC          ¿ordena bien? (0,5 = azar, 1 = perfecto)
logloss      error de las probabilidades (más bajo = mejor)
PD media     probabilidad promedio predicha contra la tasa de default observada
error calib. diferencia promedio entre predicho y observado en los 10 deciles de riesgo (puntos porcentuales)
"""
import numpy as np
import pandas as pd
from sklearn.metrics import log_loss, roc_auc_score


def tabla_calibracion(p, clientes, n=10):
    """PD predicha y observada (ponderadas) por decil de riesgo predicho."""
    dec = pd.qcut(pd.Series(p).rank(method="first"), n, labels=False).values
    df = pd.DataFrame({"p": p, "y": clientes.target.values, "w": clientes.w.values, "decil": dec + 1})
    return df.groupby("decil")[["p", "y", "w"]].apply(lambda q: pd.Series({
        "predicho_%": np.average(q.p, weights=q.w) * 100,
        "observado_%": np.average(q.y, weights=q.w) * 100,
    }))


def evaluar(p, clientes):
    y, w = clientes.target.values, clientes.w.values
    cal = tabla_calibracion(p, clientes)
    return {
        "AUC": roc_auc_score(y, p, sample_weight=w),
        "logloss": log_loss(y, np.clip(p, 1e-9, 1 - 1e-9), sample_weight=w),
        "PD media predicha %": np.average(p, weights=w) * 100,
        "Default observado %": np.average(y, weights=w) * 100,
        "Error calibración pp": (cal["observado_%"] - cal["predicho_%"]).abs().mean(),
    }


def comparar(modelos, train, test):
    """Ajusta cada modelo en train y lo evalúa en test. Devuelve (tabla, predicciones)."""
    filas, pred = {}, {}
    for m in modelos:
        m.ajustar(train)
        pred[m.nombre] = m.predecir(test)
        filas[m.nombre] = evaluar(pred[m.nombre], test)
    return pd.DataFrame(filas).T, pred
