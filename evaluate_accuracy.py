# evaluate_accuracy.py
"""
Evaluasi akurasi rekomendasi ArenLatte.

ArenLatte bukan model klasifikasi, jadi akurasinya tidak dihitung dengan
accuracy_score (TP/TN/FP/FN), melainkan dengan metrik sistem rekomendasi /
information retrieval:

- Precision@3 : dari 3 rekomendasi teratas, berapa persen yang relevan.
                Ini yang dilaporkan sebagai "akurasi rekomendasi".
- Hit Rate@3  : persen query yang minimal punya 1 rekomendasi relevan
                di 3 teratas.
- Recall@10   : dari semua menu relevan di dataset, berapa persen yang
                berhasil muncul di 10 teratas.
- MRR@10      : seberapa atas posisi rekomendasi relevan pertama
                (1 = selalu di peringkat pertama).

Ground truth: menu dianggap RELEVAN untuk sebuah query uji bila memenuhi
semua kriteria query tersebut (kategori, brand, penyajian, kata kunci,
harga maksimum) berdasarkan data/menu_indonesia.csv.
Daftar query uji + kriterianya ada di evaluation/test_queries.csv,
jadi kriterianya bisa dicek/diubah tanpa mengubah kode.

Yang dievaluasi adalah retriever-nya langsung (semantic search),
bukan jawaban LLM, jadi script ini tidak butuh GROQ_API_KEY.

Cara menjalankan (dari folder project, setelah `python embedder.py`):
    python evaluate_accuracy.py

Hasil per query disimpan ke evaluation/results.csv.
"""
import os

import pandas as pd

from retriever import HybridCoffeeRetriever

MENU_CSV = "data/menu_indonesia.csv"
TEST_CSV = "evaluation/test_queries.csv"
RESULT_CSV = "evaluation/results.csv"
TOP_N = 10  # ambil 10 teratas, metrik @3 dihitung dari 3 pertama


def is_relevant(menu_row, criteria):
    """True bila menu memenuhi semua kriteria query uji."""
    if criteria.get("category") and menu_row["category"] != criteria["category"]:
        return False
    if criteria.get("brand") and menu_row["brand"] != criteria["brand"]:
        return False
    # serving bisa "dingin", "panas", atau "dingin/panas"
    if criteria.get("serving") and criteria["serving"] not in str(menu_row["serving"]):
        return False
    if criteria.get("max_price") and int(menu_row["price_idr"]) > criteria["max_price"]:
        return False
    keywords = criteria.get("keywords_any") or []
    if keywords:
        text = f"{menu_row['name']} {menu_row['description']}".lower()
        if not any(kw in text for kw in keywords):
            return False
    return True


def parse_criteria(row):
    """Ubah satu baris test_queries.csv jadi dict kriteria."""
    def clean(value):
        value = "" if pd.isna(value) else str(value).strip()
        return value or None

    keywords = clean(row.get("keywords_any"))
    max_price = clean(row.get("max_price"))
    return {
        "category": clean(row.get("category")),
        "brand": clean(row.get("brand")),
        "serving": clean(row.get("serving")),
        "keywords_any": [k.strip().lower() for k in keywords.split(";")] if keywords else [],
        "max_price": int(float(max_price)) if max_price else None,
    }


def evaluate(retriever, menu_df, test_df, top_n=TOP_N):
    """Jalankan semua query uji, kembalikan DataFrame hasil per query."""
    rows = []
    for _, test in test_df.iterrows():
        query = test["query"]
        criteria = parse_criteria(test)

        # Ground truth: semua menu di dataset yang memenuhi kriteria
        relevant_keys = {
            (r["name"], r["brand"])
            for _, r in menu_df.iterrows()
            if is_relevant(r, criteria)
        }

        # Rekomendasi dari sistem
        results = retriever.retrieve(query, top_n=top_n)
        flags = [
            (r["name"], r["brand"]) in relevant_keys
            for _, r in results.iterrows()
        ]

        precision_at_3 = sum(flags[:3]) / 3
        hit_at_3 = 1.0 if any(flags[:3]) else 0.0
        recall_at_10 = (sum(flags) / len(relevant_keys)) if relevant_keys else 0.0
        mrr = next((1 / (i + 1) for i, f in enumerate(flags) if f), 0.0)

        rows.append({
            "query": query,
            "total_relevan_di_dataset": len(relevant_keys),
            "relevan_di_top3": sum(flags[:3]),
            "precision_at_3": round(precision_at_3, 3),
            "hit_at_3": hit_at_3,
            "recall_at_10": round(recall_at_10, 3),
            "mrr_at_10": round(mrr, 3),
            "top3_rekomendasi": " | ".join(
                f"{r['name']} ({r['brand']})" for _, r in results.head(3).iterrows()
            ),
        })
        print(f"Query: {query!r:55} relevan di top-3: {sum(flags[:3])}/3 "
              f"(Precision@3 = {precision_at_3:.0%})")
    return pd.DataFrame(rows)


def main():
    menu_df = pd.read_csv(MENU_CSV)
    test_df = pd.read_csv(TEST_CSV)
    print(f"Dataset: {len(menu_df)} menu | Query uji: {len(test_df)}\n")

    retriever = HybridCoffeeRetriever()
    results = evaluate(retriever, menu_df, test_df)

    os.makedirs(os.path.dirname(RESULT_CSV), exist_ok=True)
    results.to_csv(RESULT_CSV, index=False)

    print("\n=== HASIL EVALUASI ARENLATTE ===")
    print(f"Akurasi rekomendasi (Precision@3) : {results['precision_at_3'].mean():.2%}")
    print(f"Hit Rate@3                        : {results['hit_at_3'].mean():.2%}")
    print(f"Recall@10                         : {results['recall_at_10'].mean():.2%}")
    print(f"MRR@10                            : {results['mrr_at_10'].mean():.3f}")
    print(f"\nDetail per query disimpan ke {RESULT_CSV}")


if __name__ == "__main__":
    main()
