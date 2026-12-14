# data_loader.py
import pandas as pd

def load_coffee_data():
    df = pd.read_csv("data/kopi.csv")

    # Rename kolom RoasterDB ke nama standar sistem kita
    df = df.rename(columns={
        'title': 'name',
        'origin_country': 'origin',
        'roast_level': 'roast',
        'tasting_notes_sca_nodes': 'tasting_notes',
        'process_method': 'process',
    })

    # Isi nilai kosong untuk kolom yang kita pakai
    for col in ['name', 'origin', 'roast', 'tasting_notes', 'process']:
        if col in df.columns:
            df[col] = df[col].fillna('').astype(str)

    return df