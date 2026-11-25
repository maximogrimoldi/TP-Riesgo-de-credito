"""Tests de las fórmulas de la opción: valores conocidos y comparación contra simulación.

Correr con:  python3 -m pytest tests/ -q
"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from barrera.modelos import (prob_barrera, prob_barrera_borrosa, prob_digital,  # noqa: E402
                             prob_digital_borrosa)

RNG = np.random.default_rng(0)


def simular_minimo(S0, mu, sigma, T, pasos, n=20_000):
    """Trayectorias de un browniano con deriva; devuelve (mínimo en el camino, valor final)."""
    dt = T / pasos
    x = np.full(n, float(S0)); minimo = x.copy()
    for _ in range(pasos):
        x += mu * dt + sigma * np.sqrt(dt) * RNG.standard_normal(n)
        np.minimum(minimo, x, out=minimo)
    return minimo, x


def test_ejemplos_del_handoff():
    """S0 = 75, B = 50, T = 12: clientes A–D del documento original."""
    p = prob_barrera(25, np.array([1, 0, -1, 0]), np.array([4, 4, 4, 8]), 12)
    assert np.allclose(p, [0.011, 0.071, 0.260, 0.367], atol=0.001)


def test_debajo_de_la_barrera_es_default_seguro():
    assert prob_barrera(-0.1, 0.0, 1.0, 1.0) == pytest.approx(1.0, abs=1e-8)


def test_barrera_contra_simulacion():
    """Con pasos muy finos, la simulación converge a la fórmula de monitoreo continuo."""
    S0, B, mu, sigma, T = 1.0, 0.0, -0.3, 1.0, 1.0
    minimo, _ = simular_minimo(S0, mu, sigma, T, pasos=4000)
    sim = (minimo <= B).mean()
    assert prob_barrera(S0 - B, mu, sigma, T) == pytest.approx(sim, abs=0.015)


def test_digital_contra_simulacion():
    S0, B, mu, sigma, T = 1.0, 0.0, -0.3, 1.0, 1.0
    _, final = simular_minimo(S0, mu, sigma, T, pasos=50)
    assert prob_digital(S0 - B, mu, sigma, T) == pytest.approx((final <= B).mean(), abs=0.01)


def test_barrera_mayor_que_digital():
    """Tocar la barrera en algún momento es más probable que estar debajo al final."""
    d = np.linspace(0.1, 3, 20)
    assert np.all(prob_barrera(d, 0.0, 1.0, 1.0) >= prob_digital(d, 0.0, 1.0, 1.0))


def test_borrosa_sin_borrosidad_es_la_clasica():
    S0 = np.array([0.3, 0.6, 0.9])
    p_b = prob_barrera_borrosa(S0, B0=0.1, s_link=1e-6, s_diff=0.05, T=4.0)
    assert np.allclose(p_b, prob_barrera(S0 - 0.1, 0.0, 0.05, 4.0), atol=1e-6)


def test_barrera_borrosa_contra_simulacion():
    """Promedio sobre barreras aleatorias B ~ N(B0, s_link²)."""
    S0, B0, s_link, s_diff, T = 0.5, 0.0, 0.2, 0.1, 4.0
    minimo, _ = simular_minimo(S0, 0.0, s_diff, T, pasos=2000)
    B = B0 + s_link * RNG.standard_normal(len(minimo))
    sim = (minimo <= B).mean()
    assert prob_barrera_borrosa(np.array([S0]), B0, s_link, s_diff, T)[0] == pytest.approx(sim, abs=0.01)


def test_digital_borrosa_contra_simulacion():
    S0, B0, s_link, s_diff, T = 0.5, 0.0, 0.2, 0.1, 4.0
    final = S0 + s_diff * np.sqrt(T) * RNG.standard_normal(200_000)
    B = B0 + s_link * RNG.standard_normal(200_000)
    assert prob_digital_borrosa(S0, B0, s_link, s_diff, T) == pytest.approx((final <= B).mean(), abs=0.005)


def test_correccion_bgk_acerca_al_monitoreo_mensual():
    """Si solo miramos una vez por mes, correr la barrera (BGK) aproxima mejor que la fórmula continua."""
    S0, B, sigma, T = 0.3, 0.0, 0.1, 4.0
    minimo, _ = simular_minimo(S0, 0.0, sigma, T, pasos=4)          # 4 observaciones mensuales
    sim = (minimo <= B).mean()
    continua = prob_barrera(S0 - B, 0.0, sigma, T)
    corregida = prob_barrera(S0 - (B - 0.5826 * sigma), 0.0, sigma, T)
    assert abs(corregida - sim) < abs(continua - sim)


def test_normal_bivariada_contra_scipy():
    from scipy.stats import multivariate_normal
    from barrera.modelos import normal_bivariada
    pts = np.random.default_rng(1).uniform(-3, 3, (100, 2))
    for rho in (0.3, 0.9, 0.99):
        ref = multivariate_normal(mean=[0, 0], cov=[[1, rho], [rho, 1]]).cdf(pts)
        assert np.abs(normal_bivariada(pts[:, 0], pts[:, 1], rho) - ref).max() < 1e-4


def test_borrosa_exacta_contra_integracion_densa():
    """La fórmula cerrada coincide con integrar numéricamente sobre 20.001 barreras posibles."""
    from scipy.stats import norm
    S0 = np.array([-0.3, -0.09, 0.0, 0.2, 0.45, 0.7, 0.95])
    B0, sl, sd, T = -0.09, 0.275, 0.0374, 4.0
    z = np.linspace(-9, 9, 20001); w = norm.pdf(z) / norm.pdf(z).sum()
    densa = np.array([(prob_barrera(x - (B0 + sl * z), 0.0, sd, T) * w).sum() for x in S0])
    exacta = prob_barrera_borrosa(S0, B0, sl, sd, T)
    assert np.allclose(exacta, densa, rtol=1e-5)


def test_borrosa_con_tendencia_cero_coincide_con_la_exacta():
    """La rama numérica (con tendencia) evaluada con mu = 0 debe dar lo mismo que la fórmula cerrada."""
    S0 = np.linspace(-0.2, 0.9, 30)
    exacta = prob_barrera_borrosa(S0, -0.09, 0.275, 0.0374, 4.0)
    numerica = prob_barrera_borrosa(S0, -0.09, 0.275, 0.0374, 4.0, mu=np.zeros_like(S0))
    m = exacta > 1e-3
    assert np.max(np.abs(numerica - exacta)[m] / exacta[m]) < 0.005


def test_probit_recupera_los_parametros():
    """Datos simulados de un probit: el ajuste ponderado devuelve las probabilidades verdaderas."""
    import pandas as pd
    from scipy.stats import norm
    from barrera.modelos import Probit
    rng = np.random.default_rng(1)
    S0 = rng.uniform(-0.2, 1, 200_000)
    p = norm.cdf(-1.5 - 3 * S0)
    c = pd.DataFrame({"S0": S0, "target": (rng.uniform(size=S0.size) < p).astype(int), "w": 1.0})
    m = Probit().ajustar(c)
    assert np.abs(m.predecir(c) - p).max() < 0.01


def test_borrosa_con_poco_movimiento_es_un_probit():
    """Si s_diff → 0, tocar la barrera equivale a B ≥ S0: P = N((B0 − S0)/s_link), un probit en S0."""
    from scipy.stats import norm
    S0 = np.linspace(-0.3, 1, 50)
    p = prob_barrera_borrosa(S0, -0.1, 0.27, 1e-6, 4.0)
    assert np.allclose(p, norm.cdf((-0.1 - S0) / 0.27), atol=1e-4)
