# Sumber Data Menu — ArenLatte

Dataset: `menu_indonesia.csv` — **198 menu minuman** dari 12 brand kopi
lokal Indonesia. Diambil dari menu asli yang dipublikasikan (bukan karangan).

| Brand | Jumlah | Sumber | Diakses |
|---|---|---|---|
| Kopi Kenangan | 20 | menukuliner.net — daftar harga menu delivery Kopi Kenangan (diperbarui 23–28 Nov 2026); candi.id — "Menu Kopi Kenangan Terbaru dan Harganya 2026" | 2026-12-05 |
| Janji Jiwa | 28 | candi.id — "Menu Kopi Janji Jiwa Terbaru dan Harganya 2026"; menukuliner.net — daftar harga menu delivery Kopi Janji Jiwa (diperbarui 26–27 Nov 2026) | 2026-12-05 |
| Fore Coffee | 31 | artikel.rumah123.com — "Daftar Menu Fore Coffee Terbaru"; hargacampur.com — "Harga Menu Fore Coffee" (Okt 2026) | 2026-12-05 |
| Kopi Tuku | 14 | menukuliner.net — daftar harga menu Kopi Tuku BSD & Pamulang (diperbarui 24 Nov 2026); nonabelanja.com — daftar menu Kopi Tuku 2026 | 2026-12-05 |
| Kopi Soe | 14 | menukuliner.net — daftar harga menu Kopi Soe Kapten Tendean Yogyakarta (diperbarui 28 Nov 2026) | 2026-12-05 |
| Kopi Kulo | 13 | menukuliner.net — daftar harga menu Kopi Kulo BSD, Delta Mas & Binjai (diperbarui 23–27 Nov 2026) | 2026-12-05 |
| Kopi Lain Hati | 13 | menukuliner.net — daftar harga menu Kopi Lain Hati (diperbarui Nov 2026) | 2026-12-05 |
| Kopi Anomali | 12 | menukuliner.net — daftar harga menu Kopi Anomali (diperbarui Nov 2026) | 2026-12-05 |
| Kopi Nako | 14 | menukuliner.net — daftar harga menu Kopi Nako (diperbarui Nov 2026); nagantour.com — daftar menu Kopi Nako | 2026-12-05 |
| Kopi Titik Koma | 11 | menukuliner.net — daftar harga menu Kopi Titik Koma (diperbarui Nov 2026) | 2026-12-05 |
| Kopi Tomoro | 14 | armitafibri.com — daftar menu dan harga TOMORO Coffee 2026; nonabelanja.com — menu dan harga TOMORO Coffee 2026 | 2026-12-05 |
| Kopi Chuseyo | 14 | menukuliner.net — daftar harga menu Kopi Chuseyo (diperbarui Nov 2026) | 2026-12-05 |

> **Kopi Yor tidak dimasukkan:** tidak ditemukan daftar menu dan harga yang
> terverifikasi — Kopi Yor adalah kedai kopi kecil di Bandung (bukan jaringan
> besar) dan hanya ada halaman lokasi/Instagram tanpa daftar harga. Sesuai
> aturan dataset, item yang tidak terverifikasi tidak dimasukkan.

## Konvensi harga

- Harga dalam Rupiah (IDR), ukuran reguler, harga gerai (bukan harga
  delivery — harga di aplikasi ojek online biasanya lebih mahal beberapa
  ribu rupiah).
- Untuk Kopi Kenangan, sumber candi.id memberi harga dalam bentuk kisaran
  (mis. Rp18.000–Rp22.000). Yang dipakai di dataset adalah **batas bawah
  kisaran** (harga gerai reguler). Item yang harganya sudah pasti di
  menukuliner.net memakai harga persis dari sana.
- Untuk Kopi Tomoro, sumber memberi harga dalam bentuk kisaran ukuran
  (small/medium/large). Yang dipakai di dataset adalah **batas bawah
  kisaran** (harga ukuran small/reguler).
- Harga bisa berbeda antar kota/outlet dan bisa berubah sewaktu-waktu
  mengikuti kebijakan brand. Selalu cek harga di gerai sebelum memesan.
- Deskripsi rasa ditulis singkat dalam Bahasa Indonesia berdasarkan
  deskripsi menu dari sumber di atas (komposisi dan karakter rasa yang
  tercantum di menu). Item musiman, paket bundel, dan makanan (roti,
  pastry, sandwich) tidak dimasukkan — dataset ini hanya minuman.

## Kolom

- `name` — nama menu persis seperti di menu asli
- `brand` — Kopi Kenangan / Janji Jiwa / Fore Coffee / Kopi Tuku / Kopi Soe /
  Kopi Kulo / Kopi Lain Hati / Kopi Anomali / Kopi Nako / Kopi Titik Koma /
  Kopi Tomoro / Kopi Chuseyo
- `category` — kopi susu / kopi hitam / non-kopi / teh
- `serving` — dingin / panas / dingin/panas
- `price_idr` — harga reguler dalam Rupiah (angka, tanpa titik)
- `description` — rasa/karakter minuman dalam Bahasa Indonesia

## Mengganti / menambah data

1. Tambah baris ke `menu_indonesia.csv` (jangan ubah nama kolom).
2. Rebuild vector database: `python embedder.py --rebuild`.
3. Restart aplikasi (`python app.py`).
