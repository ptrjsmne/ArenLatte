# llm_helper.py
import os
import json
import time
import random
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))  # key asli dihapus sebelum upload ke GitHub  

MODEL = "openai/gpt-oss-120b"


def safe_call(fn, max_retries=3):
    """Wrapper untuk handle rate limit (error 429)"""
    for i in range(max_retries):
        try:
            return fn()
        except Exception as e:
            err = str(e).lower()
            if ("429" in err or "rate" in err) and i < max_retries - 1:
                wait = (2 ** i) + random.random()
                print(f"[Rate limit] Menunggu {wait:.1f} detik...")
                time.sleep(wait)
            else:
                raise
    return None


def extract_preferences(user_message):
    """LLM mengekstrak preferensi user menjadi struktur JSON"""
    prompt = f"""Kamu adalah asisten ekstraksi preferensi kopi.
Dari pesan user berikut, ekstrak preferensi kopi mereka.

Balas HANYA dengan JSON valid, tanpa teks lain, dengan format:
{{
  "roast": "light" atau "medium" atau "dark" atau null,
  "origin": ["ethiopia", "colombia", ...] atau [],
  "notes": ["fruity", "chocolate", "nutty", "floral", "citrus", "caramel", "spicy", "earthy"] atau [],
  "avoid": ["bitter", "asam", ...] atau [],
  "intent": "recommend" atau "greeting" atau "help" atau "thanks" atau "other"
}}

Pesan user: "{user_message}"
"""
    def call():
        return client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.1,
        )
    resp = safe_call(call)
    if resp is None:
        return {"roast": None, "origin": [], "notes": [], "avoid": [], "intent": "other"}
    try:
        return json.loads(resp.choices[0].message.content)
    except Exception:
        return {"roast": None, "origin": [], "notes": [], "avoid": [], "intent": "other"}


def generate_reply(user_message, recommendations, preferences):
    """LLM menyusun jawaban natural dengan gaya barista"""
    prompt = f"""Kamu adalah barista profesional yang ramah dan antusias soal kopi.
Jawab dalam Bahasa Indonesia santai tapi sopan.

Konteks:
- Pesan user: "{user_message}"
- Preferensi terdeteksi: {preferences}
- Hasil rekomendasi sistem: 
{recommendations}

Tulis balasan (2-5 kalimat) yang:
1. Menyapa hangat atau acknowledge preferensi user
2. Sebutkan 2-3 kopi teratas dengan alasan singkat kenapa cocok
3. Akhiri dengan tawaran bantuan lanjutan (contoh: "mau lihat opsi lain?")

Jangan sebutkan "sistem", "database", atau "algoritma" — bicara seperti barista sungguhan.
"""
    def call():
        return client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
        )
    resp = safe_call(call)
    if resp is None:
        return None
    return resp.choices[0].message.content


def generate_simple_reply(intent, user_message):
    """Untuk intent non-rekomendasi (sapaan, bantuan, terima kasih)"""
    prompt = f"""Kamu adalah barista ramah. User berkata: "{user_message}"
Intent: {intent}

Balas singkat (1-3 kalimat) dalam Bahasa Indonesia, arahkan ke topik rekomendasi kopi.
"""
    def call():
        return client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
        )
    resp = safe_call(call)
    return resp.choices[0].message.content if resp else "Halo! Ceritakan preferensi kopi kamu ya ☕"