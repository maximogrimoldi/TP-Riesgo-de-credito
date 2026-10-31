"""00 · Preparar los datos (se corre una sola vez).

1. Si no están, baja de Kaggle train_data.csv (~6,7 GB comprimido) y train_labels.csv.
   Requiere: cuenta de Kaggle, haber aceptado las reglas de la competencia
   (https://www.kaggle.com/competitions/amex-default-prediction/rules) y el token en ~/.kaggle/.
2. Convierte el CSV (16 GB) a parquet float32 (~3,9 GB), por partes para no agotar la memoria.

Uso:  python3 analisis/00_preparar_datos.py
"""
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

import pandas as pd  # noqa: E402
import pyarrow as pa  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402

TEXTO = ["customer_ID", "S_2", "D_63", "D_64"]   # columnas que no son numéricas


def bajar(archivo):
    kaggle = shutil.which("kaggle") or str(Path.home() / "Library/Python/3.11/bin/kaggle")
    print(f"  Bajando {archivo} de Kaggle…")
    subprocess.run([kaggle, "competitions", "download", "-c", config.COMPETENCIA_KAGGLE,
                    "-f", archivo, "-p", str(config.DATOS)], check=True)


def convertir(origen=config.CSV_ORIGINAL, destino=config.PANEL, tamanio_parte=500_000):
    """CSV (o .zip con un CSV) → parquet float32, de a partes para no agotar la memoria."""
    print(f"  Convirtiendo {Path(origen).name} → {Path(destino).name} (tarda unos minutos)…")
    writer, n = None, 0
    for parte in pd.read_csv(origen, chunksize=tamanio_parte, dtype={c: "string" for c in TEXTO}):
        num = [c for c in parte.columns if c not in TEXTO]
        parte[num] = parte[num].astype("float32")
        parte["S_2"] = pd.to_datetime(parte["S_2"])
        tabla = pa.Table.from_pandas(parte, preserve_index=False)
        if writer is None:
            writer = pq.ParquetWriter(destino, tabla.schema, compression="zstd")
        writer.write_table(tabla.cast(writer.schema))
        n += len(parte)
        print(f"    {n:,} filas".replace(",", "."), flush=True)
    writer.close()


def main():
    config.DATOS.mkdir(exist_ok=True)
    if not config.ETIQUETAS.exists():
        bajar("train_labels.csv")
        with zipfile.ZipFile(config.DATOS / "train_labels.csv.zip") as z:
            z.extractall(config.DATOS)
    if not config.PANEL.exists():
        if not config.CSV_ORIGINAL.exists():
            bajar("train_data.csv")
        convertir()
    print(f"Listo. Datos en {config.DATOS}:")
    for p in sorted(config.DATOS.iterdir()):
        print(f"  {p.name:<28} {p.stat().st_size / 1e9:6.2f} GB")


if __name__ == "__main__":
    main()
