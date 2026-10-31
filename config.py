"""Configuración central del TP: rutas y supuestos del modelo.

Todo número que sea una DECISIÓN del trabajo vive acá, con su justificación,
para que cada script use exactamente los mismos supuestos.
"""
from pathlib import Path

# ── Rutas ──────────────────────────────────────────────────────────────────────
RAIZ = Path(__file__).resolve().parent
DATOS = RAIZ / "datos"                      # no se versiona (ver .gitignore)
PANEL = DATOS / "train.parquet"             # resúmenes mensuales, generado por 00_preparar_datos.py
ETIQUETAS = DATOS / "train_labels.csv"      # default sí/no por cliente
CSV_ORIGINAL = DATOS / "train_data.csv.zip" # descarga original de Kaggle

RESULTADOS = RAIZ / "resultados"
FIGURAS = RESULTADOS / "figuras"
TABLAS = RESULTADOS / "tablas"
RESUMENES = RESULTADOS / "resumenes"        # un .md por script; se juntan en resultados/resumen.md

COMPETENCIA_KAGGLE = "amex-default-prediction"

# ── Datos ──────────────────────────────────────────────────────────────────────
VARIABLE = "P_2"          # subyacente: "salud crediticia" mensual (anonimizada, grupo "pago")
QUITAR_RUIDO_AMEX = True  # AMEX sumó ruido Uniforme(0; 0,01): se quita con piso(100·x)/100 (ver barrera/limpieza.py)
PESO_NEGATIVOS = 20       # Kaggle dejó solo el 5% de los que NO caen: cada uno representa a 20
MIN_RESUMENES = 6         # historia mínima para estimar nivel, tendencia y volatilidad
RESUMENES_COMPLETOS = 13  # máximo de resúmenes por cliente (13 meses)
DIAS_POR_MES = 30.44

# ── Modelo ─────────────────────────────────────────────────────────────────────
HORIZONTE_MESES = 4.0     # el default se mide en los 120 días posteriores al último resumen
SHRINKAGE_K = 5           # peso (en meses) de la volatilidad típica al estimar la de cada cliente
BETA_BGK = 0.5826         # corrección por monitoreo discreto de Broadie, Glasserman y Kou (1997)
PUNTOS_INTEGRACION = 201  # barrera borrosa CON tendencia: grilla para integrar (sin tendencia hay fórmula exacta)

# ── Validación ─────────────────────────────────────────────────────────────────
SEMILLA = 42
FRACCION_TRAIN = 0.7      # el split es por CLIENTE: ningún cliente aparece en train y en test
TAMANIO_CALIBRACION = 60_000  # submuestra de train para optimizar parámetros (velocidad)
N_SPLITS_ROBUSTEZ = 10
