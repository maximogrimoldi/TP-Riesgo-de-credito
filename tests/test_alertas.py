"""Tests de barrera/alertas.py con casos de respuesta conocida (sin datos reales)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from barrera import alertas  # noqa: E402

RNG = np.random.default_rng(7)


def _paseos(n, meses, S0, sigma):
    return S0 + np.c_[np.zeros(n), np.cumsum(sigma * RNG.standard_normal((n, meses)), axis=1)]


def test_browniano_discreto_exacto_contra_simulacion_mensual():
    """La probabilidad exacta con monitoreo mensual coincide con la simulación."""
    X = _paseos(200_000, 6, 0.5, 0.05)
    for h in (1, 3, 6):
        obs = alertas.cruzo(X, 0.4, 0, h).mean()
        pred = float(alertas.prob_browniano_discreto(np.array([0.5]), 0.4, 0.05, h)[0])
        assert abs(pred - obs) < 0.004


def test_bgk_subestima_con_pocas_fechas_de_monitoreo():
    """Documenta el límite de BGK: con 1 sola fecha de monitoreo subestima el cruce a menos de la mitad."""
    exacta = float(alertas.prob_browniano_discreto(np.array([0.5]), 0.4, 0.05, 1)[0])
    bgk = float(alertas.prob_browniano(np.array([0.5]), 0.4, 0.05, 1)[0])
    assert bgk < 0.5 * exacta


def test_markov_recupera_la_cohorte_en_una_cadena_markoviana():
    """Si los datos son un paseo al azar, la matriz elevada a h predice la cohorte empírica."""
    X = _paseos(100_000, 6, RNG.uniform(0.45, 0.6, 100_000)[:, None], 0.04)
    X = np.clip(X, -1, 1)
    w = np.ones(len(X))
    P, b = alertas.matriz_markov(X, w, 0.4, 6)
    tasas, b2 = alertas.tasas_cohorte(X, w, 0.4, 6)
    S0 = X[:, 0]
    for h in (1, 3, 6):
        pm = alertas.prob_markov(S0, 0.4, P, b, h).mean()
        pc = alertas.prob_cohorte(S0, 0.4, tasas, b2, h).mean()
        assert abs(pm - pc) < 0.02


def test_estado_absorbente_y_tramos():
    b = alertas.tramos(0.3)
    s = alertas.estado(np.array([0.2, 0.3, 0.31, 0.99, 1.0]), 0.3, b)
    assert s[0] == 0 and s[1] == 0 and s[2] == 1 and s[3] == s[4] == len(b) - 1


def test_sigma_variograma_descuenta_el_ruido():
    lat = _paseos(50_000, 12, 0.5, 0.04)
    X = lat + 0.03 * RNG.standard_normal(lat.shape)
    assert abs(alertas.sigma_variograma(X, 6) - 0.04) < 0.003
    assert alertas.sigma_observada(X, 6) > 0.05
