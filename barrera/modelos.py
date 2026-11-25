"""Modelos de probabilidad de default.

Fórmulas (sin descuento: el "precio" de la opción es una probabilidad):

  Barrera (down-and-in, primer paso), browniano con deriva mu y volatilidad sigma,
  distancia d = S0 − B > 0, horizonte T:
      P = N((−d − mu·T)/(sigma·√T)) + exp(−2·mu·d/sigma²) · N((−d + mu·T)/(sigma·√T))

  Digital europea (solo mira dónde está al vencimiento):
      P = N((−d − mu·T)/(sigma·√T))

  Barrera BORROSA: el umbral de cada cliente no se conoce con exactitud,
      B ~ Normal(B0, s_link²), y la probabilidad es el promedio sobre esa incertidumbre.
      sigma = s_diff: el movimiento real del puntaje (medido con el variograma, no ajustado a defaults).

Todos los modelos comparten la interfaz:  modelo.ajustar(train)  →  modelo.predecir(clientes)
"""
import numpy as np
from scipy.optimize import minimize
from scipy.special import owens_t
from scipy.stats import norm
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler

import config
from barrera.reporte import num

EPS = 1e-9


# ── Fórmulas ───────────────────────────────────────────────────────────────────
def prob_barrera(d, mu, sigma, T):
    """P(tocar la barrera antes de T). Se calcula en logaritmos para evitar desbordes."""
    d, mu, sigma, T = (np.asarray(a, dtype=float) for a in (d, mu, sigma, T))
    s = sigma * np.sqrt(T)
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        a = norm.cdf((-d - mu * T) / s)
        log_b = -2 * mu * d / sigma ** 2 + norm.logcdf((-d + mu * T) / s)
        p = a + np.exp(np.minimum(log_b, 0.0))
    return np.clip(np.where(d <= 0, 1.0, p), EPS, 1 - EPS)


def prob_digital(d, mu, sigma, T):
    """P(estar debajo de la barrera en T)."""
    d, mu, sigma, T = (np.asarray(a, dtype=float) for a in (d, mu, sigma, T))
    return np.clip(norm.cdf((-d - mu * T) / (sigma * np.sqrt(T))), EPS, 1 - EPS)


def normal_bivariada(h, k, rho):
    """P(X < h, Y < k) para normales estándar con correlación rho.

    Fórmula exacta de Owen (1956) con su función T (scipy.special.owens_t).
    """
    h, k = np.broadcast_arrays(np.asarray(h, dtype=float), np.asarray(k, dtype=float))
    h = np.where(h == 0, 1e-15, h)
    k = np.where(k == 0, 1e-15, k)
    r = np.sqrt(1 - rho ** 2)
    beta = np.where(h * k > 0, 0.0, 0.5)
    return (0.5 * norm.cdf(h) + 0.5 * norm.cdf(k)
            - owens_t(h, (k - rho * h) / (h * r)) - owens_t(k, (h - rho * k) / (k * r)) - beta)


# Grilla para integrar sobre la barrera cuando hay tendencia (no hay forma cerrada)
_Z = np.linspace(-8, 8, config.PUNTOS_INTEGRACION)
_W = norm.pdf(_Z) / norm.pdf(_Z).sum()


def prob_barrera_borrosa(S0, B0, s_link, s_diff, T, mu=0.0, bgk=False):
    """Promedio de prob_barrera sobre B ~ Normal(B0, s_link²).

    Sin tendencia (mu = 0) hay forma cerrada exacta. Con b = (S0 − B0)/s_link,
    s = s_diff·√T y rho = s_link/√(s_link² + s²):
        P = 1 + N(b) − 2·N2(rho·b, b; rho)
    (sale de escribir P(tocar) = P(B ≥ S0) + 2·P(B < S0, S0 − B < s·Z) y reordenar).
    Con tendencia se integra numéricamente sobre una grilla fina (error relativo < 0,3%).

    bgk: corre la barrera hacia abajo en 0,5826·s_diff·√(1 mes) por monitoreo mensual.
    """
    S0 = np.asarray(S0, dtype=float)
    B0 = B0 - (config.BETA_BGK * s_diff if bgk else 0.0)
    if np.isscalar(mu) and mu == 0:
        s = s_diff * np.sqrt(np.asarray(T, dtype=float))
        b = (S0 - B0) / s_link
        rho = s_link / np.sqrt(s_link ** 2 + s ** 2)
        p = 1 + norm.cdf(b) - 2 * normal_bivariada(rho * b, b, rho)
    else:
        p = np.zeros_like(S0)
        for z, w in zip(_Z, _W):
            p += w * prob_barrera(S0 - (B0 + s_link * z), mu, s_diff, T)
    return np.clip(p, EPS, 1 - EPS)


def prob_digital_borrosa(S0, B0, s_link, s_diff, T, mu=0.0):
    """Digital con barrera borrosa: forma cerrada, la incertidumbre del umbral suma varianza."""
    S0, T = np.asarray(S0, dtype=float), np.asarray(T, dtype=float)
    m = S0 + mu * T
    return np.clip(norm.cdf((B0 - m) / np.sqrt(s_link ** 2 + s_diff ** 2 * T)), EPS, 1 - EPS)


# ── Calibración por máxima verosimilitud ───────────────────────────────────────
def log_verosimilitud_negativa(p, y, w):
    return -np.average(y * np.log(p) + (1 - y) * np.log(1 - p), weights=w)


def calibrar(prob, train, grilla, semilla=config.SEMILLA):
    """Busca los parámetros que maximizan la verosimilitud ponderada en (una submuestra de) train.

    Primero recorre una grilla para arrancar cerca del óptimo y después afina con Nelder-Mead.
    """
    m = train.sample(min(config.TAMANIO_CALIBRACION, len(train)), random_state=semilla)
    y, w = m.target.values, m.w.values
    objetivo = lambda th: log_verosimilitud_negativa(prob(th, m), y, w)
    inicio = min(grilla, key=objetivo)
    r = minimize(objetivo, inicio, method="Nelder-Mead",
                 options={"xatol": 1e-6, "fatol": 1e-10, "maxiter": 800})
    return r.x


class ModeloOpcion:
    """Modelo de opción con dos parámetros que se calibran con los defaults de train."""

    def __init__(self, nombre, prob, grilla, describir):
        self.nombre, self._prob, self._grilla, self._describir = nombre, prob, grilla, describir
        self.params = None

    def ajustar(self, train):
        self.params = calibrar(self._prob, train, self._grilla(train))
        return self

    def predecir(self, clientes):
        return self._prob(self.params, clientes)

    def describir(self):
        return self._describir(self.params)


def _grilla_barrera(train, centro_escala):
    niveles = list(np.quantile(train.S0, [0.001, 0.01, 0.05, 0.1, 0.2])) + [train.S0.min() - train.S0.std()]
    return [(b, l) for b in niveles for l in centro_escala + np.linspace(-0.5, 3.5, 17)]


def barrera_clasica(sigma="comun"):
    """Barrera de libro: volatilidad de cada cliente (×k) o una común para todos.

    Parámetros: B (barrera) y log de la escala de volatilidad.
    """
    if sigma == "individual":
        prob = lambda th, c: prob_barrera(c.S0 - th[0], c.mu, c.sig * np.exp(th[1]), c["T"])
        desc = lambda th: f"B = {num(th[0], 3)}; volatilidad = {num(np.exp(th[1]), 2)} × la histórica de cada cliente"
        grilla = lambda tr: _grilla_barrera(tr, 0.0)
    else:
        prob = lambda th, c: prob_barrera(c.S0 - th[0], c.mu, np.exp(th[1]), c["T"])
        desc = lambda th: f"B = {num(th[0], 3)}; volatilidad común = {num(np.exp(th[1]), 4)} por mes"
        grilla = lambda tr: _grilla_barrera(tr, np.log(tr.attrs["sigma_tipica"]))
    return ModeloOpcion(f"Barrera clásica (σ {'individual' if sigma == 'individual' else 'común'})", prob, grilla, desc)


def _grilla_borrosa(train):
    """Grilla en la escala de la variable: barreras en la cola baja de S0, borrosidad relativa a su desvío."""
    niveles = list(np.quantile(train.S0, np.linspace(0.001, 0.3, 12))) + [train.S0.min() - train.S0.std()]
    return [(b, l) for b in niveles for l in np.log(train.S0.std()) + np.linspace(-4, 1, 13)]


def barrera_borrosa(s_diff, usar_tendencia=False, bgk=False):
    """EL MODELO PRINCIPAL. Parámetros: B0 (barrera central) y log s_link (cuán borrosa es).

    La volatilidad NO se calibra: es s_diff, el movimiento real del puntaje.
    """
    prob = lambda th, c: prob_barrera_borrosa(c.S0, th[0], np.exp(th[1]), s_diff, c["T"],
                                              mu=c.mu.values if usar_tendencia else 0.0, bgk=bgk)
    desc = lambda th: f"B0 = {num(th[0], 3)}; borrosidad s_link = {num(np.exp(th[1]), 3)}; movimiento s_diff = {num(s_diff, 4)}/mes"
    extra = (" + tendencia" if usar_tendencia else "") + (" + BGK" if bgk else "")
    return ModeloOpcion("Barrera borrosa" + extra, prob, _grilla_borrosa, desc)


def digital_borrosa(s_diff):
    prob = lambda th, c: prob_digital_borrosa(c.S0, th[0], np.exp(th[1]), s_diff, c["T"])
    desc = lambda th: f"B0 = {num(th[0], 3)}; borrosidad s_link = {num(np.exp(th[1]), 3)}"
    return ModeloOpcion("Digital borrosa", prob, _grilla_borrosa, desc)


# ── Modelos de referencia ──────────────────────────────────────────────────────
class Logit:
    """Regresión logística ponderada: el modelo estadístico estándar contra el que comparamos."""

    def __init__(self, columnas=("S0",), spline=False, nombre=None):
        self.columnas, self.spline = list(columnas), spline
        partes = [("spline(S0)" if (spline and c == "S0") else c) for c in self.columnas]
        self.nombre = nombre or f"Logit ({', '.join(partes)})"

    def ajustar(self, train):
        if self.spline:
            pasos = [ColumnTransformer(
                [("s", SplineTransformer(n_knots=8, degree=3), ["S0"])] +
                [("o", StandardScaler(), [c for c in self.columnas if c != "S0"])] * (len(self.columnas) > 1))]
        else:
            pasos = [StandardScaler()]
        self.m = make_pipeline(*pasos, LogisticRegression(max_iter=5000))
        self.m.fit(train[self.columnas], train.target, logisticregression__sample_weight=train.w)
        return self

    def predecir(self, clientes):
        return self.m.predict_proba(clientes[self.columnas])[:, 1]

    def describir(self):
        return ""


class Probit:
    """Probit ponderado sobre el nivel: P = N(a + b·S0). Dos parámetros, sin opción ni horizonte.

    Es el benchmark justo para la barrera borrosa: con s_diff chico frente a s_link, la borrosa es casi
    exactamente una curva normal en S0, así que su ventaja sobre el logit puede venir solo de la forma
    de la curva (normal en lugar de logística) y no de la opción.
    """

    def __init__(self, nombre="Probit (solo nivel)"):
        self.nombre = nombre

    def ajustar(self, train):
        x, y, w = train.S0.values, train.target.values, train.w.values
        self.media, self.desvio = x.mean(), x.std()
        z = (x - self.media) / self.desvio
        objetivo = lambda th: -np.average(y * norm.logcdf(th[0] + th[1] * z)
                                          + (1 - y) * norm.logcdf(-(th[0] + th[1] * z)), weights=w)
        self.params = minimize(objetivo, [-2.0, -1.0], method="BFGS").x
        return self

    def predecir(self, clientes):
        z = (clientes.S0.values - self.media) / self.desvio
        return np.clip(norm.cdf(self.params[0] + self.params[1] * z), EPS, 1 - EPS)

    def describir(self):
        return ""
