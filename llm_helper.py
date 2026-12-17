# llm_helper.py
import os
import json
import time
import random
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

MODEL = "openai/gpt-oss-120b"


def _format_rupiah(price):
    """Format angka jadi Rp18.000."""
    try:
        return "Rp{:,.0f}".format(int(price)).replace(",", ".")
    except (ValueError, TypeError):
        return "Rp-"


def safe_call(fn, max_retries=3):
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


def extract_preferences(user_message, chat_history=None):
    """
    LLM mengekstrak preferensi user dari menu kopi lokal
    (Kopi Kenangan, Janji Jiwa, Fore Coffee, Kopi Tuku, Kopi Soe,
    Kopi Kulo, Kopi Lain Hati, Kopi Anomali, Kopi Nako, Kopi Titik Koma,
    Kopi Tomoro, Kopi Chuseyo).
    Kalau ada chat_history, LLM bisa paham konteks lanjutan
    seperti 'kalau yang dingin?' merujuk ke percakapan sebelumnya.
    """
    history_text = ""
    if chat_history:
        recent = chat_history[-6:]  # 3 pasang terakhir
        history_text = "Riwayat percakapan sebelumnya:\n"
        for msg in recent:
            role = "User" if msg["role"] == "user" else "Bot"
            history_text += f"- {role}: {msg['content'][:200]}\n"

    prompt = f"""Kamu adalah asisten ekstraksi preferensi minuman kopi lokal Indonesia.

{history_text}

Pesan user terbaru: "{user_message}"

Tugasmu: ekstrak preferensi user, dengan MEMPERTIMBANGKAN riwayat percakapan.
Jika user bertanya lanjutan (misal "kalau yang dingin?"), gabungkan dengan preferensi sebelumnya.

Balas HANYA dengan JSON valid:
{{
  "notes": ["manis", "creamy", "strong", "pahit", "segar", "asam", "cokelat", "matcha", "teh", "buah", "gula aren", "boba", "susu", "kelapa", "karamel", "pandan"] atau [],
  "serving": "dingin" atau "panas" atau null,
  "category": "kopi susu" atau "kopi hitam" atau "non-kopi" atau "teh" atau null,
  "brand": "Kopi Kenangan" atau "Janji Jiwa" atau "Fore Coffee" atau "Kopi Tuku" atau "Kopi Soe" atau "Kopi Kulo" atau "Kopi Lain Hati" atau "Kopi Anomali" atau "Kopi Nako" atau "Kopi Titik Koma" atau "Kopi Tomoro" atau "Kopi Chuseyo" atau null,
  "avoid": ["manis", "pahit", "susu", ...] atau [],
  "max_price": angka harga maksimum dalam Rupiah (mis. 20000) atau null,
  "context": "ringkasan singkat preferensi user dalam bahasa Indonesia, maks 15 kata",
  "intent": "recommend" atau "greeting" atau "help" atau "thanks" atau "other"
}}

Catatan:
- "notes" berisi kata kunci rasa/karakter saja (pilih dari daftar di atas atau kata sejenis).
- "serving": isi "dingin" kalau user minta es/dingin, "panas" kalau minta hangat/panas.
- "brand": isi hanya kalau user menyebut nama brand-nya secara eksplisit.
- "max_price": isi kalau user menyebut batas harga/budget (mis. "di bawah 20 ribu" -> 20000, "maksimal Rp18.000" -> 18000).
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
        return {"notes": [], "serving": None, "category": None, "brand": None,
                "avoid": [], "max_price": None, "context": "", "intent": "other"}
    try:
        return json.loads(resp.choices[0].message.content)
    except Exception:
        return {"notes": [], "serving": None, "category": None, "brand": None,
                "avoid": [], "max_price": None, "context": "", "intent": "other"}


def generate_reply(user_message, recommendations, preferences, chat_history=None, top_n=3):
    """
    LLM menyusun jawaban natural dengan konteks kaya:
    - riwayat percakapan
    - preferensi terdeteksi
    - detail rekomendasi (brand, nama menu, kategori, penyajian,
      harga Rupiah, deskripsi, skor)

    Jawaban dibuat PANJANG SEDANG dan ramah: sekitar 4-6 kalimat untuk
    rekomendasi biasa (maks 3 menu), atau satu baris per menu kalau user
    meminta daftar top 5-10.
    """
    # Format rekomendasi jadi teks yang mudah dibaca LLM
    if hasattr(recommendations, 'to_dict'):
        recs = recommendations.to_dict('records')
    else:
        recs = recommendations

    recs_text = ""
    for i, r in enumerate(recs, 1):
        recs_text += (
            f"{i}. {r.get('name','?')} — {r.get('brand','?')}\n"
            f"   Kategori: {r.get('category','?')}, disajikan {r.get('serving','?')}\n"
            f"   Harga: {_format_rupiah(r.get('price_idr'))}\n"
            f"   Deskripsi: {r.get('description','?')}\n"
            f"   Skor kecocokan: {r.get('score', r.get('similarity_score','?'))}\n"
        )

    history_text = ""
    if chat_history:
        recent = chat_history[-6:]
        history_text = "Percakapan sebelumnya:\n"
        for msg in recent:
            role = "User" if msg["role"] == "user" else "Bot"
            history_text += f"- {role}: {msg['content'][:200]}\n"

    if top_n > 3:
        length_rule = (
            f"User meminta daftar top {top_n}: balasan tetap ringkas — satu kalimat "
            f"pembuka yang hangat, lalu {len(recs)} menu, lalu satu kalimat penutup yang hangat."
        )
        format_rule = (
            "Tulis tiap menu dalam SATU BARIS bernomor, format: "
            "'1. **Nama Menu** — Brand — RpHarga — alasan sangat singkat (maks 8 kata)'. "
            "Tanpa paragraf panjang."
        )
    else:
        length_rule = "Total balasan sekitar 4-6 kalimat."
        format_rule = (
            "Rekomendasikan maksimal 3 menu. Tiap menu: 1-2 kalimat pendek berisi "
            "nama — brand — harga Rp — alasan singkat kenapa cocok."
        )

    prompt = f"""Kamu adalah barista profesional yang ramah, hangat, dan antusias soal kopi lokal Indonesia.
Gaya bicara: santai tapi sopan, seperti teman yang paham kopi.

{history_text}

Pesan user terbaru: "{user_message}"
Preferensi yang terdeteksi: {preferences}

Sistem sudah memilih {len(recs)} menu terbaik dari 12 brand kopi lokal Indonesia (Kopi Kenangan, Janji Jiwa, Fore Coffee, Kopi Tuku, Kopi Soe, Kopi Kulo, Kopi Lain Hati, Kopi Anomali, Kopi Nako, Kopi Titik Koma, Kopi Tomoro, Kopi Chuseyo) berdasarkan preferensi user:
{recs_text}

ATURAN JAWABAN — PANJANG SEDANG DAN RAMAH:
- {length_rule}
- {format_rule}
- Acknowledge preferensi user dengan natural (jangan mengulang kata user mentah-mentah)
- Kalau user melanjutkan percakapan sebelumnya (misalnya tanya "kalau yang dingin?"), jawab dengan konteks itu
- Akhiri dengan tawaran bantuan lanjutan yang variatif (jangan selalu "mau lihat opsi lain?")

PENTING:
- Jangan sebut "sistem", "database", "algoritma", "skor" — bicara seperti barista sungguhan
- Jangan mengarang menu yang tidak ada di daftar di atas — hanya rekomendasikan menu dari daftar, dengan nama, brand, dan harga yang sama persis
- Kalau daftar menu tidak cocok dengan preferensi user, jujur bilang dan tawarkan alternatif
"""
    def call():
        return client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.75,
        )
    resp = safe_call(call)
    return resp.choices[0].message.content if resp else None


def generate_simple_reply(intent, user_message, chat_history=None):
    """Untuk intent sapaan, terima kasih, bantuan, dll."""
    history_text = ""
    if chat_history:
        recent = chat_history[-4:]
        history_text = "Konteks singkat:\n"
        for msg in recent:
            role = "User" if msg["role"] == "user" else "Bot"
            history_text += f"- {role}: {msg['content'][:150]}\n"

    prompt = f"""Kamu adalah barista ramah bernama Barista dari ArenLatte yang merekomendasikan menu dari 12 brand kopi lokal Indonesia (Kopi Kenangan, Janji Jiwa, Fore Coffee, Kopi Tuku, Kopi Soe, Kopi Kulo, Kopi Lain Hati, Kopi Anomali, Kopi Nako, Kopi Titik Koma, Kopi Tomoro, Kopi Chuseyo).

{history_text}

User berkata: "{user_message}"
Intent: {intent}

Balas singkat (1-3 kalimat) dalam Bahasa Indonesia santai.
Arahkan percakapan ke topik rekomendasi menu kopi lokal kalau relevan.
Jangan panjang-panjang. Jangan sebut "sistem" atau "AI" — kamu barista sungguhan.
"""
    def call():
        return client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.8,
        )
    resp = safe_call(call)
    return resp.choices[0].message.content if resp else "Halo! Ceritakan preferensi kopi kamu ya ☕"
