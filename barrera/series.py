"""De trayectorias mensuales a los insumos del modelo: nivel, tendencia y volatilidad por cliente."""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

import config


def resumen_por_cliente(panel, col=config.VARIABLE, hasta=None, tiempo="resumen"):
    """Una fila por cliente con los insumos de la opción.

    S0     nivel actual (último valor observado)
    mu     tendencia: pendiente de una regresión lineal sobre los resúmenes (por mes)
    s2     varianza de los cambios mensuales (volatilidad histórica al cuadrado)
    n      cantidad de resúmenes usados
    fecha  fecha del último resumen usado ("hoy" para ese cliente)

    hasta: si se indica, usa solo los primeros `hasta` resúmenes (para mirar el pasado).
    tiempo: "resumen" cuenta un mes por resumen (lo que usa el modelo); "calendario" usa los días reales
            entre resúmenes (tendencia por mes calendario y varianza de los cambios por mes transcurrido).
    Clientes con menos de MIN_RESUMENES quedan afuera.
    """
    d = panel[["customer_ID", "S_2", "t", col]]
    if hasta is not None:
        d = d[d.t < hasta]
    d = d.dropna(subset=[col])
    n = d.groupby("customer_ID").size()
    d = d[d.customer_ID.isin(n[n >= config.MIN_RESUMENES].index)]

    g = d.groupby("customer_ID")
    x = d[col].astype(float)
    dx = x.groupby(d.customer_ID).diff()
    if tiempo == "calendario":
        meses = (d.S_2 - g.S_2.transform("min")).dt.days / config.DIAS_POR_MES
        dt = meses.groupby(d.customer_ID).diff()
        ok = dt > 0.2                      # evita dividir por intervalos ínfimos
        s2 = ((dx[ok] ** 2) / dt[ok]).groupby(d.customer_ID[ok]).mean()
    else:
        meses = g.cumcount().astype(float)
        s2 = dx.groupby(d.customer_ID).var()
    tc = meses - meses.groupby(d.customer_ID).transform("mean")
    return pd.DataFrame({
        "S0": g[col].last().astype(float),
        "mu": (tc * x).groupby(d.customer_ID).sum() / (tc ** 2).groupby(d.customer_ID).sum(),
        "s2": s2,
        "n": g.size(),
        "fecha": g.S_2.last(),
    })


def preparar_clientes(resumen, etiquetas, fecha_fin, train_ids):
    """Agrega etiqueta, peso, horizonte, marca de train y volatilidad con shrinkage.

    T     horizonte en meses: 4 meses de la etiqueta + lo que falte hasta el último resumen
    sig   volatilidad de cada cliente, combinada con la típica (shrinkage):
          sig² = (n·s2 + k·típica²) / (n + k). Con poca historia pesa más la típica.
    """
    c = resumen.join(etiquetas, how="inner")
    meses_al_final = (fecha_fin.reindex(c.index).values - c.fecha.values) / np.timedelta64(1, "D")
    c["T"] = config.HORIZONTE_MESES + meses_al_final / config.DIAS_POR_MES
    c["train"] = c.index.isin(train_ids)
    tipica2 = c.loc[c.train, "s2"].median()
    k = config.SHRINKAGE_K
    c["sig"] = np.sqrt((c.n * c.s2 + k * tipica2) / (c.n + k))
    c.attrs["sigma_tipica"] = float(np.sqrt(tipica2))
    return c


def orientar(clientes):
    """Da vuelta la serie si hace falta para que ALTO = SANO (decidido solo con train)."""
    tr = clientes[clientes.train]
    if roc_auc_score(tr.target, tr.S0, sample_weight=tr.w) > 0.5:   # alto = más default
        clientes = clientes.copy()
        clientes["S0"], clientes["mu"] = -clientes.S0, -clientes.mu
        return clientes, -1
    return clientes, +1


def variograma(panel, ids, col=config.VARIABLE):
    """Var[X(t+h) − X(t)] para h = 1..12 meses, con clientes de 13 resúmenes completos.

    En un browniano esta varianza crece en línea recta con h; su pendiente es σ² por mes.
    """
    d = panel[panel.customer_ID.isin(ids)]
    X = d[col].values.reshape(-1, config.RESUMENES_COMPLETOS)
    h = np.arange(1, config.RESUMENES_COMPLETOS)
    v = np.array([np.var(X[:, k:] - X[:, :-k]) for k in h])
    return pd.DataFrame({"h": h, "varianza": v})


def difusion(vario):
    """σ por mes desde la pendiente del variograma.

    Se descarta h = 1: el primer punto incluye ruido de medición mes a mes, que no se acumula.
    Devuelve (sigma, ruido): sigma = √pendiente; ruido = ordenada al origen (varianza que no crece).
    """
    v = vario[vario.h >= 2]
    pendiente, ordenada = np.polyfit(v.h, v.varianza, 1)
    return float(np.sqrt(pendiente)), float(ordenada)
