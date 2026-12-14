# Jalankan:  python app.py  ->  buka http://127.0.0.1:5000
import json
import os
import threading
import uuid
from datetime import date, datetime

os.chdir(os.path.dirname(os.path.abspath(__file__)))

from threading import Lock

from flask import Flask, jsonify, render_template, request

from chatbot import CoffeeChatbot

app = Flask(__name__)

_bot = None
_bot_lock = Lock()

HISTORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "history.json")
_history_lock = threading.Lock()
_active_session_id = None
_pending_restore = None  


def _now_iso():
    """Waktu lokal sekarang, format ISO (detik)."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _load_history():
    """Baca history.json; kalau belum ada / rusak, mulai dari kosong."""
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("sessions"), list):
            return data
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        pass
    return {"sessions": []}


def _save_history(data):
    """Tulis history.json secara aman (file sementara + rename)."""
    tmp = HISTORY_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, HISTORY_FILE)


def _find_session(data, session_id):
    for s in data.get("sessions", []):
        if s.get("id") == session_id:
            return s
    return None


def _new_session_obj():
    now = _now_iso()
    return {
        "id": uuid.uuid4().hex[:12],
        "title": "Percakapan baru",
        "created_at": now,
        "updated_at": now,
        "messages": [],
    }


def _make_title(text):
    """Judul session dari pesan pertama user, dipotong ~40 karakter."""
    t = " ".join(str(text).split())
    if len(t) > 40:
        return t[:40].rstrip() + "…"
    return t or "Percakapan baru"


def _group_label(updated_iso):
    """Kelompok tanggal untuk sidebar: Hari ini / Kemarin / dst."""
    try:
        d = datetime.fromisoformat(updated_iso).date()
    except (ValueError, TypeError):
        return "Lebih lama"
    delta = (date.today() - d).days
    if delta <= 0:
        return "Hari ini"
    if delta == 1:
        return "Kemarin"
    if delta <= 7:
        return "7 hari terakhir"
    if delta <= 30:
        return "1 bulan terakhir"
    return "Lebih lama"


def _restore_bot_context(messages):
    """Pulihkan chat_history bot dari pesan-pesan sebuah session.

    Kalau bot belum dimuat, simpan dulu dan terapkan saat bot dimuat.
    """
    global _pending_restore
    clean = [{"role": m.get("role"), "content": m.get("content", "")}
             for m in messages
             if m.get("role") in ("user", "assistant")]
    if _bot is not None:
        _bot.reset()
        _bot.chat_history = clean
    else:
        _pending_restore = clean


def get_bot():
    global _bot, _pending_restore
    if _bot is None:
        with _bot_lock:
            if _bot is None:
                _bot = CoffeeChatbot()
                if _pending_restore is not None:
                    _bot.chat_history = _pending_restore
                    _pending_restore = None
    return _bot


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    global _active_session_id
    data = request.get_json(force=True, silent=True) or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Pesan kosong."}), 400

    # --- Pastikan ada session aktif (baru kalau belum ada) ---
    with _history_lock:
        hdata = _load_history()
        session = (_find_session(hdata, _active_session_id)
                   if _active_session_id else None)
        if session is None:
            # Hapus session kosong lain yang belum pernah dipakai.
            hdata["sessions"] = [s for s in hdata["sessions"] if s["messages"]]
            session = _new_session_obj()
            hdata["sessions"].insert(0, session)
            _active_session_id = session["id"]
        if not session["messages"]:
            session["title"] = _make_title(message)
        session["messages"].append({"role": "user", "content": message})
        session["updated_at"] = _now_iso()
        _save_history(hdata)
        session_id = session["id"]

    # --- Minta balasan bot ---
    try:
        reply = get_bot().process_message(message)
        error_text = None
    except Exception as e:
        reply = None
        error_text = f"Maaf, ada kendala teknis: {e}"
        # process_message sudah menyimpan pesan user ke chat_history
        # bot sebelum LLM gagal; samakan dengan menyimpan teks error
        # sebagai balasan, supaya konteks tetap konsisten.
        if _bot is not None:
            _bot.chat_history.append({"role": "assistant",
                                      "content": error_text})

    # --- Simpan balasan (atau teks error) ke riwayat ---
    with _history_lock:
        hdata = _load_history()
        session = _find_session(hdata, session_id)
        if session is not None:
            if error_text is not None:
                session["messages"].append({"role": "assistant",
                                           "content": error_text,
                                           "error": True})
            else:
                session["messages"].append({"role": "assistant",
                                           "content": reply})
            session["updated_at"] = _now_iso()
            _save_history(hdata)

    if error_text is not None:
        return jsonify({"error": error_text, "session_id": session_id}), 500
    return jsonify({"reply": reply, "session_id": session_id})


@app.route("/api/new", methods=["POST"])
def new_chat():
    """Buat session baru dan jadikan aktif (tombol 'Baru')."""
    global _active_session_id, _pending_restore
    with _history_lock:
        hdata = _load_history()
        # Hapus session kosong lain yang belum pernah dipakai.
        hdata["sessions"] = [s for s in hdata["sessions"] if s["messages"]]
        session = _new_session_obj()
        hdata["sessions"].insert(0, session)
        _save_history(hdata)
        _active_session_id = session["id"]
    if _bot is not None:
        _bot.reset()
    else:
        _pending_restore = []
    return jsonify({"session_id": session["id"], "title": session["title"]})


@app.route("/api/reset", methods=["POST"])
def reset():
    """Kompatibilitas: reset = mulai session baru."""
    result = new_chat()
    body = result.get_json()
    return jsonify({"ok": True, "session_id": body.get("session_id")})


@app.route("/api/status")
def status():
    return jsonify({"ready": _bot is not None,
                    "session_id": _active_session_id})


@app.route("/api/history")
def history_list():
    """Daftar session, dikelompokkan: Hari ini / Kemarin /
    7 hari terakhir / 1 bulan terakhir / Lebih lama."""
    with _history_lock:
        hdata = _load_history()
    order = ["Hari ini", "Kemarin", "7 hari terakhir",
             "1 bulan terakhir", "Lebih lama"]
    grouped = {label: [] for label in order}
    sessions = sorted(hdata.get("sessions", []),
                      key=lambda s: s.get("updated_at", ""), reverse=True)
    for s in sessions:
        label = _group_label(s.get("updated_at", ""))
        grouped[label].append({
            "id": s["id"],
            "title": s.get("title", "Percakapan baru"),
            "updated_at": s.get("updated_at", ""),
        })
    groups = [{"label": label, "sessions": grouped[label]}
              for label in order if grouped[label]]
    return jsonify({"groups": groups,
                    "active_session_id": _active_session_id})


@app.route("/api/history/<session_id>")
def history_get(session_id):
    """Ambil satu session lengkap + jadikan aktif dan pulihkan
    konteks bot dari pesan-pesannya."""
    global _active_session_id
    with _history_lock:
        hdata = _load_history()
        session = _find_session(hdata, session_id)
    if session is None:
        return jsonify({"error": "Session tidak ditemukan."}), 404
    _active_session_id = session["id"]
    _restore_bot_context(session.get("messages", []))
    return jsonify({"session": session})


if __name__ == "__main__":
    print("ArenLatte jalan di http://127.0.0.1:5000")
    print("   Berhenti dengan Ctrl+C")
    # debug=False: tanpa reloader, supaya server tidak restart sendiri
    # saat ada file yang berubah (pernah memutus request user).
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)