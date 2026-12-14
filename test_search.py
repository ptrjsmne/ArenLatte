# test_search.py
from sentence_transformers import SentenceTransformer
import chromadb

model = SentenceTransformer("all-MiniLM-L6-v2")
client = chromadb.PersistentClient(path="chroma_db")
collection = client.get_collection("coffee")

# Contoh query
queries = [
    "kopi dengan rasa buah-buahan yang segar",
    "kopi yang kuat dan pahit",
    "kopi wangi bunga",
]

for q in queries:
    print(f"\n🔍 Query: '{q}'")
    q_emb = model.encode([q])[0].tolist()
    results = collection.query(
        query_embeddings=[q_emb],
        n_results=3,
    )
    for i, meta in enumerate(results['metadatas'][0]):
        print(f"   {i+1}. {meta['name']} ({meta['origin']}, {meta['roast']})")
        print(f"      Notes: {meta['tasting_notes'][:80]}")