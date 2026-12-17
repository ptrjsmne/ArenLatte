# retriever.py
"""
Retriever hybrid: filter metadata + semantic search + bonus kata kunci.

Menggunakan Sentence-Transformers + ChromaDB untuk mencari menu kopi
lokal (12 brand: Kopi Kenangan, Janji Jiwa, Fore Coffee, Kopi Tuku,
Kopi Soe, Kopi Kulo, Kopi Lain Hati, Kopi Anomali, Kopi Nako,
Kopi Titik Koma, Kopi Tomoro, Kopi Chuseyo) yang relevan dengan
preferensi user.

Tiga tahap pencarian:
1. Filter metadata (brand, kategori, penyajian, harga maksimum)
   yang disebut user, diterapkan sebagai `where` di ChromaDB.
   Filter bisa dikirim eksplisit dari chatbot (hasil ekstraksi LLM)
   atau diparsing otomatis dari teks query (parse_filters).
2. Semantic search (embedding) di dalam hasil filter tersebut.
3. Reranking: menu yang nama/deskripsinya mengandung kata kunci rasa
   yang diminta user (mis. "boba", "creamy", "gula aren") diberi
   bonus skor, supaya tidak kalah dari menu generik yang mirip
   secara semantik tapi tidak punya rasa yang diminta.

Kalau filter terlalu ketat sampai hasilnya kurang dari yang diminta,
filter dilonggarkan bertahap (penyajian -> kategori -> semua),
sedangkan brand dan harga maksimum dipertahankan paling lama karena
itu batasan paling eksplisit dari user.

Data: data/menu_indonesia.csv (198 menu; kolom: name, brand, category,
serving, price_idr, description). Lihat data/SUMBER_DATA.md.
Evaluasi akurasinya: python evaluate_accuracy.py
"""
import math
import re

import pandas as pd
from sentence_transformers import SentenceTransformer
import chromadb

# Alias brand yang mungkin disebut user -> nama brand di dataset.
# Diurutkan dari yang paling panjang supaya "kopi kenangan" tidak
# tertangkap alias pendek duluan.
BRAND_ALIASES = [
    ("kopi kenangan", "Kopi Kenangan"),
    ("janji jiwa", "Janji Jiwa"),
    ("fore coffee", "Fore Coffee"),
    ("kopi lain hati", "Kopi Lain Hati"),
    ("kopi titik koma", "Kopi Titik Koma"),
    ("titik koma", "Kopi Titik Koma"),
    ("lain hati", "Kopi Lain Hati"),
    ("chuseyo", "Kopi Chuseyo"),
    ("tomoro", "Kopi Tomoro"),
    ("anomali", "Kopi Anomali"),
    ("kenangan", "Kopi Kenangan"),
    ("fore", "Fore Coffee"),
    ("tuku", "Kopi Tuku"),
    ("nako", "Kopi Nako"),
    ("kulo", "Kopi Kulo"),
    ("soe", "Kopi Soe"),
]

# Kata kunci rasa/karakter khas: kalau user menyebutnya dan menu
# mengandungnya, menu itu dapat bonus skor saat reranking.
TASTE_NOTES = [
    "gula aren", "aren", "creamy", "boba", "matcha", "cokelat",
    "coklat", "karamel", "vanilla", "vanila", "kelapa", "pandan",
    "segar", "manis", "pahit", "strong", "asam", "buah", "latte",
    "americano", "espresso", "cold brew",
]

NOTE_BONUS_MAX = 0.25   # batas total bonus kata kunci rasa


def parse_filters(query):
    """Ekstrak filter (brand, kategori, penyajian, harga maks) dari teks query.

    Hanya memakai teks query itu sendiri, contoh:
    "kopi susu dari Fore Coffee"      -> brand=Fore Coffee, kategori=kopi susu
    "kopi susu harga di bawah 20 ribu" -> kategori=kopi susu, max_price=20000
    "minuman non-kopi dingin"          -> kategori=non-kopi, serving=dingin
    """
    text = f" {query.lower()} "
    filters = {}

    for alias, brand in BRAND_ALIASES:
        if re.search(rf"\b{re.escape(alias)}\b", text):
            filters["brand"] = brand
            break

    if re.search(r"\bnon[-\s]?kopi\b", text):
        filters["category"] = "non-kopi"
    elif "kopi hitam" in text:
        filters["category"] = "kopi hitam"
    elif "kopi susu" in text:
        filters["category"] = "kopi susu"
    elif re.search(r"\bteh\b", text):
        filters["category"] = "teh"

    wants_hot = bool(re.search(r"\b(panas|hangat)\b", text))
    wants_cold = bool(re.search(r"\b(es|dingin|iced)\b", text))
    if wants_hot and not wants_cold:
        filters["serving"] = "panas"
    elif wants_cold and not wants_hot:
        filters["serving"] = "dingin"

    max_price = _parse_max_price(text)
    if max_price:
        filters["max_price"] = max_price

    return filters


def _parse_max_price(text):
    """Cari batas harga dari query, mis. 'Rp20.000', 'di bawah 20 ribu', 'maks 18k'."""
    if not re.search(r"(harga|bawah|maks|budget|rp|ribu|\brb\b|\d\s*k\b|murah)", text):
        return None
    for m in re.finditer(r"(\d{1,3}(?:[.,]\d{3})+|\d+)\s*(ribu|rb|k)?\b", text):
        number, unit = m.group(1), m.group(2)
        value = int(number.replace(".", "").replace(",", ""))
        if unit:  # 20 ribu / 20rb / 20k
            value *= 1000
        if value >= 1000:  # angka kecil tanpa satuan bukan harga (mis. "top 10")
            return value
    return None


def parse_notes(query):
    """Kata kunci rasa khas yang disebut di query."""
    text = query.lower()
    notes = [note for note in TASTE_NOTES if note in text]
    # "gula aren" sudah mencakup "aren", jangan dihitung dobel
    if "gula aren" in notes and "aren" in notes:
        notes.remove("aren")
    return notes


def _build_where(filters):
    """Ubah dict filter jadi klausa `where` ChromaDB (atau None)."""
    conditions = []
    if filters.get("brand"):
        conditions.append({"brand": {"$eq": filters["brand"]}})
    if filters.get("category"):
        conditions.append({"category": {"$eq": filters["category"]}})
    if filters.get("max_price"):
        conditions.append({"price_idr": {"$lte": int(filters["max_price"])}})
    if filters.get("serving"):
        # serving di dataset: "dingin", "panas", atau "dingin/panas"
        conditions.append({"$or": [
            {"serving": {"$eq": filters["serving"]}},
            {"serving": {"$eq": "dingin/panas"}},
        ]})
    if not conditions:
        return None
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}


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

        # Bonus kata kunci rasa berbobot IDF: kata khas yang jarang
        # muncul di dataset (mis. "boba", "vanilla") bobotnya lebih
        # besar daripada kata umum (mis. "manis", "segar"), sama
        # seperti prinsip TF-IDF.
        texts = (self.df['name'] + ' ' + self.df['description']).str.lower()
        self.note_bonus = {}
        for note in TASTE_NOTES:
            freq = int(texts.str.contains(re.escape(note)).sum())
            self.note_bonus[note] = 0.05 * math.log(len(self.df) / max(freq, 1))

        print(f"[Retriever] Siap. {len(self.df)} menu dimuat.")

    def retrieve(self, query, top_n=3, filters=None):
        """
        Cari menu paling relevan: filter metadata -> semantic search
        -> reranking bonus kata kunci rasa.

        `filters` opsional dari chatbot (hasil ekstraksi LLM), isinya
        boleh brand/category/serving/max_price. Filter yang tidak
        dikirim akan diparsing otomatis dari teks query.
        """
        # Gabungkan filter hasil parsing query dengan filter eksplisit
        # (filter eksplisit menang kalau sama-sama ada).
        merged = parse_filters(query)
        for key, value in (filters or {}).items():
            if value:
                merged[key] = value

        q_emb = self.embed_model.encode([query])[0].tolist()
        pool_size = max(top_n, self.collection.count())

        # Coba filter penuh dulu; kalau hasilnya kurang dari top_n,
        # longgarkan bertahap: buang penyajian, lalu kategori,
        # terakhir semua filter. Brand & harga dipertahankan terlama.
        relax_steps = [
            merged,
            {k: v for k, v in merged.items() if k != "serving"},
            {k: v for k, v in merged.items() if k not in ("serving", "category")},
            {},
        ]
        rows = []
        seen = set()
        for step in relax_steps:
            key = tuple(sorted(step.items()))
            if key in seen:
                continue
            seen.add(key)
            results = self.collection.query(
                query_embeddings=[q_emb],
                n_results=pool_size,
                where=_build_where(step),
            )
            rows = self._rows_from_results(results)
            if len(rows) >= top_n:
                break

        # Reranking: bonus untuk kata kunci rasa yang diminta user
        notes = parse_notes(query)
        for row in rows:
            text = f"{row['name']} {row['description']}".lower()
            bonus = min(
                sum(self.note_bonus[note] for note in notes if note in text),
                NOTE_BONUS_MAX,
            )
            row['final_score'] = round(row['score'] + bonus, 3)

        rows.sort(key=lambda r: r['final_score'], reverse=True)
        return pd.DataFrame(rows[:top_n])

    @staticmethod
    def _rows_from_results(results):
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
        return rows


if __name__ == "__main__":
    retriever = HybridCoffeeRetriever()

    tests = [
        "es kopi susu manis yang creamy",
        "kopi strong pahit buat begadang",
        "minuman segar tidak terlalu manis",
        "kopi panas buat pagi hari",
        "kopi susu dari Fore Coffee",
        "kopi susu harga di bawah Rp20.000",
    ]

    for q in tests:
        print(f"\n🔍 Query: '{q}'  filter: {parse_filters(q)}")
        results = retriever.retrieve(q, top_n=3)
        for i, row in results.iterrows():
            print(f"   • {row['name']} — {row['brand']}, Rp{row['price_idr']:,}")
            print(f"     {row['description'][:80]}")
            print(f"     Score: {row['score']} (final: {row['final_score']})")
