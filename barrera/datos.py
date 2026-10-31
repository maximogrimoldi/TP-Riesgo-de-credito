"""Carga del panel de AMEX, etiquetas, pesos y split por cliente."""
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

import config
from barrera import limpieza


def verificar_datos():
    """Corta con un mensaje claro si faltan los datos."""
    faltan = [p for p in (config.PANEL, config.ETIQUETAS) if not p.exists()]
    if faltan:
        raise SystemExit(
            "Faltan datos: " + ", ".join(str(p) for p in faltan)
            + "\nCorré primero: python3 analisis/00_preparar_datos.py"
        )


def cargar_panel(columnas=(config.VARIABLE,), limpio=True):
    """Panel de resúmenes mensuales, ordenado por cliente y fecha.

    limpio: aplica las reglas de barrera/limpieza.py (por defecto, sí).

    Devuelve las columnas pedidas más:
      customer_ID, S_2 (fecha del resumen) y t (número de resumen: 0, 1, 2, ...).
    """
    verificar_datos()
    cols = ["customer_ID", "S_2", *columnas]
    panel = pq.read_table(config.PANEL, columns=cols).to_pandas()
    panel = panel.sort_values(["customer_ID", "S_2"]).reset_index(drop=True)
    panel["t"] = panel.groupby("customer_ID").cumcount()
    return limpieza.limpiar(panel, list(columnas)) if limpio else panel


def cargar_etiquetas():
    """Etiqueta de default (target) y peso de cada cliente, indexado por customer_ID.

    Peso: Kaggle conservó solo el 5% de los clientes que no caen, así que cada uno
    de ellos representa a 20. Con los pesos, las tasas vuelven a la escala real.
    """
    verificar_datos()
    lab = pd.read_csv(config.ETIQUETAS).set_index("customer_ID")
    lab["w"] = np.where(lab.target == 1, 1, config.PESO_NEGATIVOS)
    return lab


def split_clientes(ids, semilla=config.SEMILLA, frac=config.FRACCION_TRAIN):
    """Conjunto de clientes de train. El resto es test. Split por cliente, no por fila."""
    ids = np.array(sorted(ids))
    rng = np.random.default_rng(semilla)
    rng.shuffle(ids)
    return set(ids[: int(frac * len(ids))])


def clientes_completos(panel, col=config.VARIABLE):
    """Clientes con los 13 resúmenes y la variable sin faltantes en ninguno."""
    n = panel.groupby("customer_ID")[col].count()
    return set(n[n == config.RESUMENES_COMPLETOS].index)


def fecha_final(panel):
    """Fecha del último resumen de cada cliente (desde ahí corre el horizonte de la etiqueta)."""
    return panel.groupby("customer_ID").S_2.max()
