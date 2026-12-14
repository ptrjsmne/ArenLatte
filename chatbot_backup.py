# chatbot.py
import pandas as pd
from data_loader import load_coffee_data
from recommender import CoffeeRecommender
from llm_helper import extract_preferences, generate_reply, generate_simple_reply


class CoffeeChatbot:
    def __init__(self):
        self.recommender = CoffeeRecommender()
        self.df = load_coffee_data()          # ← sudah diubah
        self.recommender.fit(self.df)
        self.state = "idle"
        self.last_query = ""
        
    def process_message(self, message: str) -> str:
        # 1. LLM pahami pesan user
        prefs = extract_preferences(message)
        intent = prefs.get("intent", "other")

        # 2. Handle intent non-rekomendasi dengan LLM
        if intent in ("greeting", "help", "thanks", "other"):
            has_actual_prefs = (
                prefs.get("notes") or prefs.get("roast") or prefs.get("origin")
            )
            if not has_actual_prefs:
                return generate_simple_reply(intent, message)
            # Kalau ada preferensi tersembunyi, lanjut ke rekomendasi

        # 3. Bangun query untuk Content-Based Filtering
        query_parts = []
        if prefs.get("notes"):
            query_parts += prefs["notes"]
        if prefs.get("roast"):
            query_parts.append(prefs["roast"])
        if prefs.get("origin"):
            query_parts += prefs["origin"]

        if not query_parts:
            return ("Hmm, saya belum menangkap preferensi kopi kamu. "
                    "Coba sebutkan rasa (fruity, chocolate, nutty), "
                    "roast level (light, medium, dark), atau origin "
                    "(Ethiopia, Colombia, Indonesia). Contoh: "
                    "\"Aku mau kopi fruity light roast\"")

        query = " ".join(query_parts)
        self.last_query = query

        # 4. Content-Based Filtering (mesin inti Anda)
        results = self.recommender.recommend_by_preference(query, top_n=3)

        if results is None or len(results) == 0:
            return "Maaf, belum ada kopi yang cocok. Coba preferensi lain ya."

        # 5. LLM susun jawaban natural
        recs_text = results.to_string(index=False)
        reply = generate_reply(message, recs_text, prefs)

        if reply is None:
            # Fallback kalau LLM error
            reply = "Ini rekomendasi untuk kamu:\n\n"
            for i, row in results.iterrows():
                reply += f"• **{row['name']}** ({row['origin']}, {row['roast']})\n"
                reply += f"  Notes: {row['tasting_notes']}\n\n"

        self.state = "recommendation"
        return reply

    def get_more_recommendations(self, top_n=6):
        """Ambil rekomendasi tambahan dari query terakhir"""
        if not self.last_query:
            return None
        return self.recommender.recommend_by_preference(self.last_query, top_n=top_n)