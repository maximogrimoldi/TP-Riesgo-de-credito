"""La barrera como alerta temprana: P(el score cruza un umbral CONOCIDO antes de h meses).

Protocolo pre-registrado en PROTOCOLO_08.md. Todas las funciones trabajan sobre una matriz X de
(clientes × resúmenes) con la variable ya limpia y sin faltantes.

Modelos:
  browniano   primer paso de un browniano sin deriva, con corrección BGK por monitoreo mensual
  markov      cadena de Markov en tramos, con el umbral como estado absorbente
  cohorte     tasa empírica de cruce por tramo de partida y horizonte
"""
import numpy as np

import config
from barrera.modelos import prob_barrera

ANCHO_TRAMO = 0.05


# ── Utilidades ─────────────────────────────────────────────────────────────────
def percentil_ponderado(x, w, q):
    orden = np.argsort(x)
    x, w = x[orden], w[orden]
    acum = (np.cumsum(w) - 0.5 * w) / w.sum()
    return float(np.interp(q / 100, acum, x))


def cruzo(X, L, desde, h):
    """1 si la variable quedó ≤ L en algún resumen desde+1, …, desde+h."""
    return (X[:, desde + 1: desde + h + 1].min(axis=1) <= L).astype(float)


def tramos(L):
    """Bordes de los tramos por encima de L (ancho 0,05); el último incluye el tope en 1."""
    bordes = list(np.arange(L, 1.0, ANCHO_TRAMO)) + [1.0 + 1e-6]
    return np.array(bordes)


def estado(x, L, bordes):
    """0 = absorbente (≤ L); 1, 2, … = tramos por encima de L."""
    s = np.digitize(x, bordes[1:-1]) + 1
    return np.where(x <= L, 0, s)


# ── Volatilidades (sin ponderar, como el variograma del TP) ────────────────────
def sigma_observada(X, tmax):
    """Desvío de los cambios a 1 mes del score observado (con su ruido), resúmenes 0..tmax."""
    return float(np.diff(X[:, : tmax + 1], axis=1).std())


def sigma_variograma(X, tmax):
    """s_diff: √pendiente del variograma con h = 2..tmax (descarta h = 1, que incluye el ruido)."""
    V = X[:, : tmax + 1]
    h = np.arange(2, tmax + 1)
    v = [np.var(V[:, k:] - V[:, :-k]) for k in h]
    pendiente = np.polyfit(h, v, 1)[0] if len(h) > 1 else v[0] / h[0]
    return float(np.sqrt(max(pendiente, 0.0)))


def sigma_por_tramo(X, tmax, cortes):
    """σ de los cambios a 1 mes según el tramo de nivel del que parte (cortes del script 03)."""
    nivel = X[:, :tmax].ravel()
    cambio = np.diff(X[:, : tmax + 1], axis=1).ravel()
    idx = np.digitize(nivel, cortes[1:-1])
    s = np.array([cambio[idx == k].std() if (idx == k).sum() > 1 else np.nan for k in range(len(cortes) - 1)])
    return np.where(np.isnan(s), np.nanmean(s), s)


# ── Modelos ────────────────────────────────────────────────────────────────────
def prob_browniano(S0, L, sigma, h):
    """P(primer paso por L antes de h meses), monitoreo mensual vía BGK: la barrera baja 0,5826·σ."""
    return prob_barrera(S0 - (L - config.BETA_BGK * sigma), 0.0, sigma, h)


def prob_browniano_discreto(S0, L, sigma, h, paso=0.002, dmax=1.5):
    """P(cruce) EXACTA para un paseo gaussiano observado una vez por mes (sin aproximación BGK).

    Se calcula la supervivencia en una grilla de distancias d = S0 − L y se itera mes a mes:
        sobrevive_k(d) = E[ sobrevive_{k−1}(d + σ·Z) ; d + σ·Z > 0 ]
    (cada mes el paso es Normal(0, σ²) y el cliente cruza si cae a ≤ 0). Después se interpola.
    """
    d = np.arange(0, dmax + paso / 2, paso)
    n = int(np.ceil(8 * sigma / paso))
    k = np.exp(-(np.arange(-n, n + 1) * paso / sigma) ** 2 / 2)     # núcleo simétrico, largo impar
    k /= k.sum()
    surv = np.ones_like(d)                                           # surv[0] = supervivencia justo encima de L
    for _ in range(int(h)):
        celda0 = 0.5 * surv[0]                                       # la celda de d = 0 está mitad debajo de L
        ext = np.r_[np.zeros(n), celda0, surv[1:], np.ones(n)]       # ≤ 0 cruzó; muy lejos sobrevive
        surv = np.convolve(ext, k, mode="valid")
    dist = np.clip(np.asarray(S0, dtype=float) - L, 0, dmax)
    return np.clip(1 - np.interp(dist, d, surv), 1e-9, 1 - 1e-9)


def matriz_markov(X, w, L, tmax):
    """Matriz de transición mensual (ponderada) con estado absorbente 0 = '≤ L'."""
    b = tramos(L)
    n = len(b)                      # estados: 0 absorbente + (n − 1) tramos
    P = np.zeros((n, n))
    for t in range(tmax):
        a, d = estado(X[:, t], L, b), estado(X[:, t + 1], L, b)
        np.add.at(P, (a, d), w)
    P[0] = 0.0
    P[0, 0] = 1.0
    for i in range(1, n):
        if P[i].sum() == 0:
            P[i, i] = 1.0
    return P / P.sum(axis=1, keepdims=True), b


def prob_markov(S0, L, P, bordes, h):
    s = estado(S0, L, bordes)
    return np.linalg.matrix_power(P, h)[s, 0]


def tasas_cohorte(X, w, L, hmax):
    """Tasa de cruce por tramo de partida (t = 0) y horizonte, ponderada. Devuelve (tasas, bordes)."""
    b = tramos(L)
    s = estado(X[:, 0], L, b)
    tasas = np.full((len(b), hmax + 1), np.nan)
    for h in range(1, hmax + 1):
        y = cruzo(X, L, 0, h)
        for k in range(1, len(b)):
            m = s == k
            if m.any():
                tasas[k, h] = np.average(y[m], weights=w[m])
    return tasas, b


def prob_cohorte(S0, L, tasas, bordes, h):
    """Tasa del tramo de partida; si el tramo no tuvo clientes, la del tramo más cercano con datos."""
    s = estado(S0, L, bordes)
    con_datos = np.where(~np.isnan(tasas[:, h]))[0]
    cercano = con_datos[np.abs(con_datos[None, :] - s[:, None]).argmin(axis=1)]
    return tasas[cercano, h]


def brier(p, y, w):
    return float(np.average((p - y) ** 2, weights=w))
