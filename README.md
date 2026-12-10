# Financial Tracker

Aplikasi web pencatat keuangan pribadi berbasis Python (Flask). Dibuat sebagai Proyek Kelompok
Dasar-Dasar Pemrograman 1, Semester Gasal 2026/2027, Fakultas Ilmu Komputer Universitas Indonesia.
Berjalan lokal di komputer; seluruh data tersimpan sebagai file JSON di folder `data`.

## Masalah yang Diangkat

Banyak mahasiswa tidak tahu ke mana uang sakunya habis di akhir bulan karena pemasukan dan
pengeluaran tidak dicatat. Mencatat di buku atau spreadsheet sering terhenti di tengah jalan karena
merepotkan. Financial Tracker dibuat agar mencatat transaksi cukup beberapa klik, saldo dan
pola pengeluaran langsung terlihat, dan target tabungan (misalnya laptop atau liburan) bisa dipantau
progresnya.

## Fitur

- **Dashboard:** total saldo, pemasukan, pengeluaran, dan grafik arus kas
- **Transaksi:** tambah, ubah, hapus (dengan konfirmasi), cari, dan filter (jenis, kategori, kata kunci)
- **Analitik:** pengeluaran dan pemasukan per kategori serta per bulan
- **Target tabungan:** banyak target sekaligus, setor/tarik dana, ubah, hapus, progres tiap target
- **Ekspor dan impor** data dalam format CSV dan JSON
- Nominal otomatis berformat titik ribuan (`1500000` menjadi `1.500.000`)
- Uang masuk berwarna hijau, uang keluar berwarna merah

## Anggota Kelompok E-14

| Nama | NPM | GitHub | Bagian yang dikerjakan |
|---|---|---|---|
| Faza Dhafina Desciaki Rani | 2606887746 | @znacra | Setup repo, backend inti (`app.py`, `storage.py`, `finance_logic.py`, `routes.py`) |
| Riana Febrianti | 2606748925 | @4rian | Tampilan, halaman dashboard, transaksi, dan analitik |
| Sherafina Farira Amanda | 2606806906 | @sherafinafa | Target tabungan, ekspor/impor, dokumentasi |

## Teknologi

Python 3.9+, Flask, HTML, CSS, JavaScript, dan penyimpanan JSON.

## Cara Menjalankan

Butuh **Python 3.9+** ([python.org](https://www.python.org/downloads/); centang
*Add python.exe to PATH* saat instalasi).

### Windows, cara cepat
Ambil proyeknya, lalu klik dua kali **`jalankan.bat`**. Pertama kali ia menyiapkan lingkungan
dan memasang Flask (perlu internet), lalu membuka aplikasi di browser.

### Lewat terminal (Windows, macOS, Linux)
```bash
git clone https://github.com/[username]/financial-tracker.git
cd financial-tracker
python -m venv .venv
```
Aktifkan lingkungan: Windows `.venv\Scripts\activate`, macOS/Linux `source .venv/bin/activate`. Lalu:
```bash
python -m pip install -r requirements.txt
python app.py
```
Buka **http://127.0.0.1:5000** di browser. Tekan `Ctrl + C` di terminal untuk menghentikan.
Di Windows, jika `python` tidak dikenali, coba `py`.

> **Melihat tampilan lama?** Lakukan *hard refresh*: `Ctrl + Shift + R`.
> Jika file aplikasi diganti saat server berjalan, hentikan (`Ctrl + C`) lalu jalankan lagi.

Opsi lanjutan: `set FT_PORT=8080` mengganti port (macOS/Linux: `export FT_PORT=8080`);
`set FT_DEBUG=1` mengaktifkan mode pengembangan (auto-reload).

## Data

| File | Isi |
|---|---|
| `data/transactions.json` | seluruh transaksi |
| `data/savings_goal.json` | daftar target tabungan (format lama berisi satu target tetap terbaca) |

File dibuat otomatis bila belum ada dan tidak ikut di repositori (lihat `.gitignore`). Bila sebuah
file rusak, ia dipindah menjadi `*.rusak-<waktu>.json` (tidak dihapus) dan aplikasi tetap berjalan.
**Cadangkan** dengan menyalin folder `data` atau lewat menu ekspor.

## Ekspor dan Impor

Di halaman **Transaksi**, buka panel *Ekspor & impor data*.

- **Ekspor CSV** (kolom `id, tanggal, jenis, kategori, catatan, nominal`, UTF-8) dan **JSON**
  (transaksi + target tabungan).
- **Impor** `.csv` atau `.json`, maksimal 2 MB / 10.000 transaksi:
  - *Gabungkan*: menambah transaksi baru; yang `id`-nya sudah ada dilewati.
  - *Ganti seluruh data*: menggantikan semua transaksi (ada konfirmasi).
  - Semua-atau-tidak-sama-sekali: bila ada baris tidak valid, tidak ada data yang diubah
    dan alasan per baris ditampilkan.
  - CSV dari Excel dikenali (pemisah `,` atau `;`, tanggal `DD/MM/YYYY`, awalan `Rp`).
    Kolom wajib: `jenis` (`masuk`/`keluar`) dan `nominal`.
- **File contoh untuk mencoba** ada di folder `contoh/`: `transaksi-contoh.csv` dan
  `contoh-data-lengkap.json`. Berkas CSV tanpa kolom `id` akan menggandakan data jika diimpor
  dua kali, sedangkan JSON tidak karena setiap transaksinya punya `id`.

## Struktur Folder

```
financial-tracker/
├── app.py               # titik masuk aplikasi
├── jalankan.bat         # pembuka cepat Windows
├── requirements.txt
├── tracker/
│   ├── storage.py       # baca/tulis JSON, file default, cadangan file rusak
│   ├── finance_logic.py # validasi, ringkasan, filter, impor, progres target
│   ├── transfer.py      # ekspor/impor CSV dan JSON
│   └── routes.py        # halaman dan REST API
├── templates/           # base, dashboard, transaksi, analitik, target
├── static/              # style.css, app.js
├── contoh/              # file contoh untuk demo impor
└── data/                # file JSON (dibuat otomatis)
```

## API Singkat

| Method | Endpoint | Fungsi |
|---|---|---|
| GET | `/api/dashboard` | ringkasan saldo + ringkasan target |
| GET | `/api/analytics` | per kategori + tren bulanan |
| GET/POST | `/api/transactions` | daftar (`?q=&jenis=&kategori=`) / tambah |
| PUT/DELETE | `/api/transactions/<id>` | ubah / hapus |
| GET/POST | `/api/goals` | daftar target tabungan / tambah target |
| PUT/DELETE | `/api/goals/<id>` | ubah / hapus satu target |
| POST | `/api/goals/<id>/alokasi` | setor atau tarik dana (`aksi=setor\|tarik`, `nominal`) |
| GET | `/api/export/csv` · `/api/export/json` | unduh data |
| POST | `/api/import` | impor (`berkas`, `mode=gabung\|ganti`) |
