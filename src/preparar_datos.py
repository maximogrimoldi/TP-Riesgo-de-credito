"""Convierte los CSV originales de Kaggle (Home Credit Default Risk) a parquet.
Guarda solo lo que usa el TP: application_train completo e installments_payments
filtrado a clientes de train (los de test no tienen TARGET).
Uso: python3 src/preparar_datos.py <dir_csv_kaggle> data
"""
import sys, os
import pandas as pd

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
app = pd.read_csv(os.path.join(src, "application_train.csv"))
app.to_parquet(os.path.join(out, "application_train.parquet"),
               compression="zstd", compression_level=19, index=False)
ins = pd.read_csv(os.path.join(src, "installments_payments.csv"),
                  dtype={"SK_ID_PREV": "int32", "SK_ID_CURR": "int32",
                         "NUM_INSTALMENT_VERSION": "float32", "NUM_INSTALMENT_NUMBER": "int16",
                         "DAYS_INSTALMENT": "float32", "DAYS_ENTRY_PAYMENT": "float32"})
ins = ins[ins.SK_ID_CURR.isin(app.SK_ID_CURR)]
ins.sort_values(["SK_ID_CURR", "SK_ID_PREV", "NUM_INSTALMENT_NUMBER"]).to_parquet(
    os.path.join(out, "installments_payments.parquet"),
    compression="zstd", compression_level=19, index=False)
print(f"application_train: {len(app):,} filas; installments (train): {len(ins):,} filas")
