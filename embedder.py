# embedder.py
"""
Mengubah data menu lokal di menu_indonesia.csv menjadi vektor
embedding dan menyimpannya ke ChromaDB untuk pencarian semantik.
"""
import os
import pandas as pd
from sentence_transformers import SentenceTransformer
import chromadb

# Konfigurasi
MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
DB_PATH = "chroma_db"                   # folder tempat DB disimpan
COLLECTION_NAME = "coffee"


def build_coffee_text(row):
    """Gabungkan atribut menu jadi satu teks deskriptif untuk di-embed"""
    parts = []
    if row.get('name'):
        parts.append(str(row['name']))
    if row.get('brand'):
        parts.append(f"dari {row['brand']}")
    if row.get('category'):
        parts.append(f"kategori {row['category']}")
    if row.get('serving'):
        parts.append(f"disajikan {row['serving']}")
    if row.get('price_idr'):
        try:
            parts.append(f"harga Rp{int(row['price_idr']):,}".replace(",", "."))
        except (ValueError, TypeError):
            pass
    if row.get('description'):
        parts.append(str(row['description']))
    return ", ".join(parts)


def build_embeddings(csv_path="data/menu_indonesia.csv", force_rebuild=False):
    """Bangun/rebuild vector database dari CSV"""

    # Cek apakah DB sudah ada
    if os.path.exists(DB_PATH) and not force_rebuild:
        print(f"[Embedder] Vector DB sudah ada di '{DB_PATH}'. Skip rebuild.")
        print("           Kalau mau rebuild, jalankan: python embedder.py --rebuild")
        return

    print(f"[Embedder] Memuat data dari {csv_path}...")
    df = pd.read_csv(csv_path)

    # Isi nilai kosong
    for col in ['name', 'brand', 'category', 'serving', 'description']:
        if col in df.columns:
            df[col] = df[col].fillna('').astype(str)
        else:
            df[col] = ''
    if 'price_idr' in df.columns:
        df['price_idr'] = pd.to_numeric(
            df['price_idr'], errors='coerce').fillna(0).astype(int)
    else:
        df['price_idr'] = 0

    # Hapus baris tanpa nama
    df = df[df['name'].str.strip() != ''].reset_index(drop=True)
    print(f"[Embedder] {len(df)} menu valid dimuat.")

    # Buat teks deskriptif untuk setiap menu
    print("[Embedder] Membuat teks deskriptif...")
    texts = [build_coffee_text(row) for _, row in df.iterrows()]

    # Load model embedding
    print(f"[Embedder] Memuat model '{MODEL_NAME}' (pertama kali ~90MB)...")
    model = SentenceTransformer(MODEL_NAME)

    # Encode semua teks jadi vektor
    print("[Embedder] Mengubah teks jadi vektor embedding...")
    embeddings = model.encode(texts, show_progress_bar=True, convert_to_numpy=True)
    print(f"[Embedder] Selesai. Bentuk matriks: {embeddings.shape}")

    # Setup ChromaDB
    print(f"[Embedder] Menyimpan ke ChromaDB di '{DB_PATH}'...")
    if os.path.exists(DB_PATH):
        import shutil
        shutil.rmtree(DB_PATH)

    client = chromadb.PersistentClient(path=DB_PATH)
    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    # Simpan embeddings + metadata
    ids = [f"coffee_{i}" for i in range(len(df))]
    metadatas = []
    for _, row in df.iterrows():
        metadatas.append({
            "name": str(row['name']),
            "brand": str(row['brand']),
            "category": str(row['category']),
            "serving": str(row['serving']),
            "price_idr": int(row['price_idr']),
            "description": str(row['description']),
        })

    collection.add(
        ids=ids,
        embeddings=embeddings.tolist(),
        documents=texts,
        metadatas=metadatas,
    )
    print(f"[Embedder] ✅ {len(ids)} menu berhasil disimpan ke vector DB.")


if __name__ == "__main__":
    import sys
    force = "--rebuild" in sys.argv
    build_embeddings(force_rebuild=force)
