# retriever.py
"""
Retriever berbasis Vector Search (semantic embedding).
Menggunakan Sentence-Transformers + ChromaDB untuk mencari
menu kopi lokal (12 brand: Kopi Kenangan, Janji Jiwa, Fore Coffee,
Kopi Tuku, Kopi Soe, Kopi Kulo, Kopi Lain Hati, Kopi Anomali,
Kopi Nako, Kopi Titik Koma, Kopi Tomoro, Kopi Chuseyo)
yang relevan dengan preferensi user.

Data: data/menu_indonesia.csv (198 menu; kolom: name, brand, category,
serving, price_idr, description). Lihat data/SUMBER_DATA.md.
"""
import pandas as pd
from sentence_transformers import SentenceTransformer
import chromadb


class HybridCoffeeRetriever:
    def __init__(self, csv_path="data/menu_indonesia.csv", db_path="chroma_db"):
        # 1. Load data (untuk metadata & referensi)
        self.df = pd.read_csv(csv_path)
        for col in ['name', 'brand', 'category', 'serving', 'description']:
            if col in self.df.columns:
                self.df[col] = self.df[col].fillna('').astype(str)
            else:
                self.df[col] = ''
        if 'price_idr' in self.df.columns:
            self.df['price_idr'] = pd.to_numeric(
                self.df['price_idr'], errors='coerce').fillna(0).astype(int)
        else:
            self.df['price_idr'] = 0
        self.df = self.df[self.df['name'].str.strip() != ''].reset_index(drop=True)

        # 2. Load embedding model + ChromaDB
        self.embed_model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
        client = chromadb.PersistentClient(path=db_path)
        self.collection = client.get_collection("coffee")

        print(f"[Retriever] Siap. {len(self.df)} menu dimuat.")

    def retrieve(self, query, top_n=3):
        """
        Cari menu paling relevan dengan query menggunakan
        semantic similarity dari embedding.
        """
        # Encode query jadi vektor
        q_emb = self.embed_model.encode([query])[0].tolist()

        # Query ChromaDB
        results = self.collection.query(
            query_embeddings=[q_emb],
            n_results=top_n,
        )

        # Ambil metadata hasil
        rows = []
        for i, meta in enumerate(results['metadatas'][0]):
            distance = results['distances'][0][i]
            similarity = round(max(0.0, 1.0 - distance), 3)
            rows.append({
                'name': meta['name'],
                'brand': meta['brand'],
                'category': meta['category'],
                'serving': meta['serving'],
                'price_idr': meta['price_idr'],
                'description': meta['description'],
                'score': similarity,
            })

        return pd.DataFrame(rows)


if __name__ == "__main__":
    retriever = HybridCoffeeRetriever()

    tests = [
        "es kopi susu manis yang creamy",
        "kopi strong pahit buat begadang",
        "minuman segar tidak terlalu manis",
        "kopi panas buat pagi hari",
    ]

    for q in tests:
        print(f"\n🔍 Query: '{q}'")
        results = retriever.retrieve(q, top_n=3)
        for i, row in results.iterrows():
            print(f"   • {row['name']} — {row['brand']}, Rp{row['price_idr']:,}")
            print(f"     {row['description'][:80]}")
            print(f"     Score: {row['score']}")
