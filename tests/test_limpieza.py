"""Tests de la preparación y limpieza de datos (con datos sintéticos, no necesitan los datos de AMEX).

Correr con:  python3 -m pytest tests/ -q
"""
import importlib.util
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from barrera import limpieza, series  # noqa: E402

RNG = np.random.default_rng(0)


def panel_sintetico(n_clientes=40, meses=13, faltantes=()):
    filas = []
    for c in range(n_clientes):
        fechas = pd.date_range("2017-03-01", periods=meses, freq="MS")
        x = 0.6 + np.cumsum(RNG.normal(0, 0.03, meses))
        for t, (f, v) in enumerate(zip(fechas, x)):
            filas.append({"customer_ID": f"c{c:03d}", "S_2": f, "t": t,
                          "P_2": np.nan if (c, t) in faltantes else v})
    return pd.DataFrame(filas)


def etiquetas_sinteticas(ids):
    y = (np.arange(len(ids)) % 4 == 0).astype(int)
    return pd.DataFrame({"target": y, "w": np.where(y == 1, 1, 20)}, index=pd.Index(ids, name="customer_ID"))


# ── Ruido de AMEX ──────────────────────────────────────────────────────────────
def test_quitar_ruido_recupera_el_valor_original():
    original = np.round(RNG.uniform(-0.45, 1.0, 50_000), 2)
    con_ruido = (original + RNG.uniform(0, 0.01, original.size)).astype("float32")
    assert np.allclose(limpieza.quitar_ruido_amex(pd.Series(con_ruido)), original, atol=1e-9)


def test_quitar_ruido_respeta_el_tope_en_float32():
    """1,0099999 en float32 es 1,00 + ruido: tiene que volver a 1,00 (no a 1,01)."""
    x = pd.Series([np.float32(1.01), np.float32(1.004)], dtype="float32")
    assert np.allclose(limpieza.quitar_ruido_amex(x), [1.0, 1.0])


def test_quitar_ruido_conserva_faltantes():
    x = pd.Series([0.5, np.nan, 0.73])
    assert limpieza.quitar_ruido_amex(x).isna().tolist() == [False, True, False]


def test_firma_de_ruido_en_variable_entera():
    panel = pd.DataFrame({"R_2": RNG.integers(0, 2, 10_000) + RNG.uniform(0, 0.01, 10_000)})
    t = limpieza.firma_ruido(panel, ["R_2"])
    assert t.loc["R_2", "% de valores en [k, k + 0,01)"] == 100
    assert t.loc["R_2", "valores enteros distintos"] == 2


# ── Diagnósticos ───────────────────────────────────────────────────────────────
def test_picos_detecta_un_pico_aislado():
    p = panel_sintetico()
    i = p.index[(p.customer_ID == "c005") & (p.t == 6)][0]
    p.loc[i, "P_2"] += 2.0                                   # sube mucho y vuelve
    assert limpieza.picos(p).iloc[0] > 0


def test_faltantes_clasifica_clientes():
    p = panel_sintetico(faltantes={(0, 3)} | {(1, t) for t in range(13)})
    t = limpieza.faltantes(p, etiquetas_sinteticas(p.customer_ID.unique()))
    assert t.loc["falta a veces", "clientes"] == 1
    assert t.loc["falta siempre", "clientes"] == 1
    assert t.loc["nunca falta", "clientes"] == 38


def test_integridad_detecta_duplicados():
    p = panel_sintetico(n_clientes=3)
    p = pd.concat([p, p.iloc[[0]]])
    assert limpieza.integridad(p, etiquetas_sinteticas(p.customer_ID.unique())).iloc[0] == 1


def test_cobertura_suma_todos_los_clientes():
    p = panel_sintetico(n_clientes=10)
    p = p[~((p.customer_ID == "c000") & (p.t >= 3))]        # un cliente con solo 3 resúmenes
    t = limpieza.cobertura(p, etiquetas_sinteticas(p.customer_ID.unique()))
    assert t.clientes.sum() == 10 and t.loc["1 a 5 resúmenes", "clientes"] == 1


# ── Insumos por cliente ────────────────────────────────────────────────────────
def test_resumen_por_cliente_exige_historia_minima_y_trunca():
    p = panel_sintetico(n_clientes=5)
    p = p[~((p.customer_ID == "c000") & (p.t >= 4))]        # 4 resúmenes: queda afuera
    r = series.resumen_por_cliente(p)
    assert "c000" not in r.index and len(r) == 4 and (r.n == 13).all()
    r7 = series.resumen_por_cliente(p, hasta=7)
    assert (r7.n == 7).all()
    ult = p[(p.customer_ID == "c001") & (p.t == 6)].P_2.iloc[0]
    assert np.isclose(r7.loc["c001", "S0"], ult)


def test_tendencia_recupera_una_recta():
    p = panel_sintetico(n_clientes=1)
    p["P_2"] = 0.5 + 0.02 * p.t
    r = series.resumen_por_cliente(p)
    assert np.isclose(r.mu.iloc[0], 0.02) and np.isclose(r.s2.iloc[0], 0.0)


def test_variograma_de_un_browniano_crece_lineal():
    n, meses, sigma = 3000, 13, 0.04
    x = 0.5 + np.cumsum(RNG.normal(0, sigma, (n, meses)), axis=1)
    p = pd.DataFrame({"customer_ID": np.repeat([f"c{i}" for i in range(n)], meses), "P_2": x.ravel()})
    s_diff, ruido = series.difusion(series.variograma(p, set(p.customer_ID)))
    assert abs(s_diff - sigma) < 0.002 and abs(ruido) < 0.0005


# ── Preparación de datos (CSV → parquet) ──────────────────────────────────────
def test_convertir_csv_a_parquet(tmp_path):
    spec = importlib.util.spec_from_file_location("prep", RAIZ / "analisis" / "00_preparar_datos.py")
    prep = importlib.util.module_from_spec(spec); spec.loader.exec_module(prep)
    df = pd.DataFrame({"customer_ID": ["a", "a", "b"], "S_2": ["2017-03-01", "2017-04-01", "2017-03-05"],
                       "P_2": [0.51, 0.52, 0.9], "D_63": ["CO", "CO", "CR"], "D_64": ["O", "O", "R"],
                       "B_1": [0.1, 0.2, 0.3]})
    csv = tmp_path / "train_data.csv"
    df.to_csv(csv, index=False)
    with zipfile.ZipFile(tmp_path / "train_data.csv.zip", "w") as z:
        z.write(csv, "train_data.csv")
    destino = tmp_path / "train.parquet"
    prep.convertir(tmp_path / "train_data.csv.zip", destino, tamanio_parte=2)   # dos partes
    out = pq.read_table(destino).to_pandas()
    assert len(out) == 3 and str(out.P_2.dtype) == "float32"
    assert pd.api.types.is_datetime64_any_dtype(out.S_2) and out.D_63.tolist() == ["CO", "CO", "CR"]
