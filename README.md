# ArenLatte — Rekomendasi Kopi (Flask)

Chatbot rekomendasi menu kopi lokal Indonesia (Kopi Kenangan,
Janji Jiwa, Fore Coffee, Kopi Tuku, Kopi Soe, Kopi Kulo,
Kopi Lain Hati, Kopi Anomali, Kopi Nako, Kopi Titik Koma,
Kopi Tomoro, Kopi Chuseyo) berbasis AI (Groq) + Semantic Search
(Sentence-Transformers + ChromaDB). Versi ini memakai **Flask**,
bukan Streamlit. Logika chatbot tidak berubah — hanya tampilannya
yang diganti dari `app.py` Streamlit ke Flask.

File Streamlit yang lama disimpan sebagai `app_streamlit.py` (cadangan).

## Dataset

`data/menu_indonesia.csv` — **198 menu minuman** dari 12 brand lokal:

| Brand | Jumlah |
|---|---|
| Kopi Kenangan | 20 |
| Janji Jiwa | 28 |
| Fore Coffee | 31 |
| Kopi Tuku | 14 |
| Kopi Soe | 14 |
| Kopi Nako | 14 |
| Kopi Tomoro | 14 |
| Kopi Chuseyo | 14 |
| Kopi Kulo | 13 |
| Kopi Lain Hati | 13 |
| Kopi Anomali | 12 |
| Kopi Titik Koma | 11 |

Kolom: `name` (nama menu), `brand`, `category` (kopi susu / kopi
hitam / non-kopi / teh), `serving` (dingin / panas / dingin-panas),
`price_idr` (harga reguler dalam Rupiah), `description` (rasa/karakter
minuman dalam Bahasa Indonesia).

Sumber menu dan harga (diakses 2026-12-05, rincian lengkap di
`data/SUMBER_DATA.md`): menukuliner.net dan candi.id (Kopi Kenangan,
Janji Jiwa), artikel.rumah123.com dan hargacampur.com (Fore Coffee),
menukuliner.net dan nonabelanja.com (Kopi Tuku, Kopi Nako, Kopi Kulo,
Kopi Lain Hati, Kopi Anomali, Kopi Titik Koma, Kopi Chuseyo, Kopi Soe),
armitafibri.com dan nonabelanja.com (Kopi Tomoro).

> **Disclaimer harga:** harga adalah harga gerai reguler (ukuran
> standar). Harga bisa berbeda antar kota/outlet, lebih mahal di
> aplikasi pesan antar, dan bisa berubah sewaktu-waktu mengikuti
> kebijakan brand. Untuk Kopi Kenangan yang sumbernya memberi harga
> kisaran, dipakai batas bawah kisaran; begitu juga untuk Kopi Tomoro
> (harga kisaran ukuran small/medium/large, dipakai harga small).
> Cek harga di gerai sebelum memesan.

## Cara menjalankan

```bash
# 1. Masuk ke folder project
cd ArenLatte

# 2. (Disarankan) buat virtual environment
python -m venv venv

# Windows:
venv\Scripts\activate
# Mac / Linux:
source venv/bin/activate

# 3. Install semua dependency
pip install -r requirements.txt

# 4. Buat file .env dari contohnya, lalu isi GROQ_API_KEY kamu
#    (buat key gratis di https://console.groq.com/keys)
cp .env.example .env   # Windows: copy .env.example .env
#    lalu edit .env dan ganti isinya dengan API key kamu.
#    File .env tidak ikut ter-upload ke GitHub (ada di .gitignore).

# 4b. Pertama kali saja: bangun vector database dari dataset
python embedder.py

# 5. Jalankan aplikasinya
python app.py
```

Buka browser ke **http://127.0.0.1:5000**. Berhenti dengan `Ctrl+C`.

Aplikasi dijalankan dengan `debug=False` (tanpa reloader) supaya
server tidak restart sendiri saat ada file yang berubah — mode
debug pernah membuat request gagal di tengah jalan.

## Riwayat percakapan

Tampilan desktop memakai layout dua kolom: sidebar kiri berisi
riwayat percakapan (seperti ChatGPT), area kanan untuk chat. Di
layar kecil (HP), sidebar disembunyikan dan bisa dibuka dengan
tombol ☰ di header.

- Setiap percakapan tersimpan otomatis di file **`history.json`**
  di folder project (penyimpanan lokal, bukan database server).
  File ini dibuat otomatis saat pesan pertama dikirim.
- Judul percakapan diambil dari pesan pertama user (maks ~40 karakter).
- Sidebar mengelompokkan percakapan: **Hari ini**, **Kemarin**,
  **7 hari terakhir**, **1 bulan terakhir**, dan **Lebih lama**.
- Tombol **🔄 Baru** (atau **＋ Percakapan baru** di sidebar)
  memulai percakapan baru. Mengklik percakapan lama di sidebar
  membuka isinya dan memulihkan konteks bot, jadi lanjutan
  obrolan tetap nyambung.
- Kalau balasan bot gagal (mis. API key Groq tidak berlaku),
  pesan error-nya tetap tersimpan di riwayat supaya jujur.
- Untuk menghapus semua riwayat, hapus file `history.json`
  (atau isi dengan `{"sessions": []}`) saat server tidak jalan.

Catatan:

- Pesan pertama agak lama karena model embedding
  (`paraphrase-multilingual-MiniLM-L12-v2`, ~90 MB) dimuat dulu.
  Butuh internet pada saat pertama kali jalan.
- Folder `chroma_db/` adalah vector database hasil generate dan
  tidak disimpan di GitHub. Bangun pertama kali dengan
  `python embedder.py`, dan rebuild dari `data/menu_indonesia.csv`
  (mis. setelah menambah/mengubah menu) dengan:
  `python embedder.py --rebuild`.
- File `.env` jangan dihapus dan jangan disebar — isinya API key Groq.
- `recommender.py` (TF-IDF) dan `test_search.py` tidak dipakai oleh
  aplikasi Flask, tapi tetap ada sebagai bagian dari project.

## Evaluasi akurasi rekomendasi

ArenLatte adalah sistem rekomendasi (semantic search), bukan model
klasifikasi, jadi akurasinya diukur dengan metrik rekomendasi:
**Precision@3** (persen rekomendasi relevan di 3 teratas, dilaporkan
sebagai akurasi rekomendasi), **Hit Rate@3**, **Recall@10**, dan
**MRR@10**.

Tahapannya:

1. Siapkan query uji beserta kriteria menu yang dianggap relevan
   (kategori, brand, penyajian, kata kunci, harga maksimum) di
   `evaluation/test_queries.csv` (20 query).
2. Ground truth ditentukan dari `data/menu_indonesia.csv`: menu yang
   memenuhi semua kriteria query dianggap relevan.
3. Setiap query dijalankan ke retriever, lalu 3 rekomendasi teratas
   dibandingkan dengan ground truth.
4. Rata-rata Precision@3 dari semua query adalah akurasi rekomendasinya.

Jalankan (tidak butuh `GROQ_API_KEY`, yang dievaluasi retriever-nya):

```bash
python evaluate_accuracy.py
```

Hasil per query tersimpan di `evaluation/results.csv`
(hasil sebelum revisi filter disimpan di `evaluation/results_baseline.csv`).

Retriever-nya hybrid: filter metadata (brand, kategori, penyajian,
harga maksimum) dari query/preferensi LLM, lalu semantic search,
lalu reranking dengan bonus kata kunci rasa berbobot IDF
(kata khas seperti "boba"/"vanilla" bobotnya lebih besar daripada
kata umum seperti "manis").

Hasil evaluasi 20 query uji (17 Desember 2026):

| Metrik | Sebelum filter | Sesudah filter |
|---|---|---|
| Akurasi rekomendasi (Precision@3) | 68,34% | **95,00%** |
| Hit Rate@3 | 85,00% | **100,00%** |
| Recall@10 | 27,44% | **52,12%** |
| MRR@10 | 0,806 | **1,000** |

## Struktur project

```
app.py              -> aplikasi Flask (halaman chat + API + riwayat)
app_streamlit.py    -> aplikasi Streamlit lama (cadangan)
history.json        -> riwayat percakapan (dibuat otomatis)
templates/index.html -> halaman chat (layout dua kolom + sidebar)
static/style.css    -> tampilan (tema kopi)
static/script.js    -> kirim pesan ke API, tampilkan balasan + riwayat
chatbot.py          -> logika chatbot (tidak berubah)
retriever.py        -> semantic search (ChromaDB + embedding)
llm_helper.py       -> panggil LLM Groq (model openai/gpt-oss-120b)
data/menu_indonesia.csv -> dataset 198 menu lokal (12 brand, lihat data/SUMBER_DATA.md)
data/SUMBER_DATA.md -> sumber menu/harga + konvensi harga
chroma_db/          -> vector database (sudah jadi)
evaluate_accuracy.py -> evaluasi akurasi rekomendasi (Precision@3 dll.)
evaluation/test_queries.csv -> 20 query uji + kriteria menu relevan
evaluation/results.csv -> hasil evaluasi per query (dibuat otomatis)
```

## API

- `GET /` — halaman chat
- `POST /api/chat` — body JSON `{"message": "..."}`, balas `{"reply": "...", "session_id": "..."}` (atau `{"error": "..."}` bila gagal)
- `POST /api/new` — buat percakapan baru, balas `{"session_id": "...", "title": "..."}`
- `POST /api/reset` — sama seperti `/api/new` (kompatibilitas), balas `{"ok": true, "session_id": "..."}`
- `GET /api/history` — daftar session dikelompokkan per tanggal, balas `{"groups": [{"label": "Hari ini", "sessions": [...]}]}`
- `GET /api/history/<id>` — isi lengkap satu session + pulihkan konteks bot, balas `{"session": {...}}`
- `GET /api/status` — `{"ready": true/false, "session_id": ...}`, apakah bot sudah dimuat
