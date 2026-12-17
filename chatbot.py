# chatbot.py
import re

from retriever import HybridCoffeeRetriever
from llm_helper import (
    extract_preferences,
    generate_reply,
    generate_simple_reply,
)


def _format_rupiah(price):
    """Format angka jadi Rp18.000."""
    try:
        return "Rp{:,.0f}".format(int(price)).replace(",", ".")
    except (ValueError, TypeError):
        return "Rp-"


def _detect_top_n(message):
    """Deteksi jumlah rekomendasi yang diminta user ('top 10', '5 rekomendasi', dst).

    Mengembalikan int 1-10, atau None kalau user tidak meminta jumlah tertentu.
    """
    text = message.lower()
    for pattern in (
        r"top\s*(\d{1,2})",          # "top 10", "top 5", "top10"
        r"(\d{1,2})\s*rekomendasi",  # "5 rekomendasi", "10 rekomendasi"
        r"rekomendasi\s*(\d{1,2})",  # "rekomendasi 10"
        r"(\d{1,2})\s+kopi\b",       # "10 kopi dong"
    ):
        m = re.search(pattern, text)
        if m:
            return max(1, min(10, int(m.group(1))))
    return None


class CoffeeChatbot:
    def __init__(self):
        self.retriever = HybridCoffeeRetriever()
        self.chat_history = []  # memory percakapan multi-turn
        self.last_query = ""

    def process_message(self, message: str) -> str:
        # Simpan pesan user ke history dulu
        self.chat_history.append({"role": "user", "content": message})

        # 1. LLM pahami pesan + konteks percakapan
        prefs = extract_preferences(message, chat_history=self.chat_history)
        intent = prefs.get("intent", "other")

        # Jumlah rekomendasi yang diminta user ("top 10", "5 rekomendasi", dst.)
        requested_n = _detect_top_n(message)
        top_n = requested_n or 3

        # 2. Intent non-rekomendasi
        if intent in ("greeting", "help", "thanks", "other"):
            has_prefs = (
                prefs.get("notes") or prefs.get("serving")
                or prefs.get("category") or prefs.get("brand")
                or prefs.get("max_price")
            )
            if not has_prefs and requested_n is None:
                reply = generate_simple_reply(
                    intent, message, chat_history=self.chat_history
                )
                self.chat_history.append({"role": "assistant", "content": reply})
                return reply

        # 3. Bangun query untuk retriever
        query_parts = []
        if prefs.get("notes"):
            query_parts += prefs["notes"]
        if prefs.get("category"):
            query_parts.append(prefs["category"])
        if prefs.get("serving"):
            query_parts.append(prefs["serving"])
        if prefs.get("brand"):
            query_parts.append(prefs["brand"])

        # Kalau query kosong, tapi ada context, pakai context
        if not query_parts and prefs.get("context"):
            query_parts.append(prefs["context"])

        # "Top 10" tanpa preferensi khusus: pakai query umum soal kopi populer
        if not query_parts and requested_n is not None:
            query_parts.append("kopi enak populer")

        if not query_parts:
            reply = ("Hmm, aku belum menangkap preferensi kopimu. "
                     "Coba ceritakan yang kamu mau — manis atau pahit, "
                     "es atau panas? Contoh: \"Aku mau es kopi susu yang manis\"")
            self.chat_history.append({"role": "assistant", "content": reply})
            return reply

        query = " ".join(query_parts)
        self.last_query = query

        # 4. Retrieval hybrid: filter brand/kategori/penyajian/harga
        #    dari preferensi LLM, lalu semantic search + reranking.
        #    Harga juga diparsing retriever dari pesan asli user,
        #    jadi tetap ketangkap walau LLM melewatkannya.
        filters = {
            "brand": prefs.get("brand"),
            "category": prefs.get("category"),
            "serving": prefs.get("serving"),
            "max_price": prefs.get("max_price"),
        }
        try:
            results = self.retriever.retrieve(
                f"{message} {query}", top_n=top_n, filters=filters
            )
        except Exception as e:
            reply = f"Maaf, ada kendala teknis saat mencari menu: {e}"
            self.chat_history.append({"role": "assistant", "content": reply})
            return reply

        if results is None or len(results) == 0:
            reply = "Maaf, belum ada menu yang cocok. Coba preferensi lain ya."
            self.chat_history.append({"role": "assistant", "content": reply})
            return reply

        # 5. LLM susun jawaban natural dengan konteks kaya
        reply = generate_reply(
            message, results, prefs, chat_history=self.chat_history, top_n=top_n
        )

        # 6. Fallback kalau LLM error (tetap ringkas: satu baris per menu)
        if reply is None:
            reply = "Maaf ya, aku lagi susah merangkai jawabannya. Ini beberapa menu yang cocok buat kamu:\n\n"
            for i, row in results.iterrows():
                reply += (f"• **{row['name']}** — {row['brand']}, "
                          f"{_format_rupiah(row['price_idr'])} — "
                          f"{row['description']}\n")
            reply += "\nCoba tanya lagi dengan preferensi yang lebih spesifik ya!"

        self.chat_history.append({"role": "assistant", "content": reply})
        return reply

    def reset(self):
        """Reset percakapan"""
        self.chat_history = []
        self.last_query = ""
