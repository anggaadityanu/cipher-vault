# CipherVault

CipherVault adalah aplikasi web lokal untuk mengenkripsi dan mendekripsi file (maksimal 10 MB) menggunakan skema **enkripsi hibrida**: RSA-OAEP (SHA-256) untuk membungkus kunci sesi, dan AES-256-GCM untuk mengenkripsi isi file. Nama file asli ikut diautentikasi, sehingga perubahan pada file atau namanya akan terdeteksi saat dekripsi.

Aplikasi ini dibuat sebagai tugas mata kuliah Kriptografi dan berjalan sepenuhnya di komputer pengguna. File tidak dikirim ke server luar.

## Fitur

- Membuat pasangan kunci RSA 2048, 3072, atau 4096 bit, dengan password opsional untuk kunci privat.
- Enkripsi file apa pun (dokumen, PDF, gambar, video, audio, arsip, dan lainnya) hingga 10 MB.
- Dekripsi file `.cvlt` dengan mengembalikan nama file asli.
- Menampilkan waktu proses dan SHA-256 file asli serta hasil dekripsi untuk verifikasi.
- Riwayat aktivitas (kunci, enkripsi, dekripsi) yang tersimpan lokal di `history.json`, lengkap dengan filter dan opsi hapus.
- Drag-and-drop file dan validasi ukuran di sisi browser.

## Teknologi

| Bagian | Teknologi |
|---|---|
| Backend | Python 3.10+, Flask 3 |
| Kriptografi | `cryptography` (AES-256-GCM, RSA-OAEP SHA-256) |
| Frontend | HTML, CSS, JavaScript murni (tanpa framework) |
| Penyimpanan riwayat | File JSON lokal |

## Struktur Proyek

```text
cipher-vault/
├── app.py              # Server Flask dan endpoint API
├── cipher.py           # Logika kriptografi dan format file .cvlt
├── history.py          # Pencatatan dan pembacaan riwayat aktivitas
├── requirements.txt    # Daftar dependensi Python
├── README.md           # Dokumentasi proyek
├── .gitignore          # Berkas yang tidak ikut di-commit
├── history.json        # Dibuat otomatis saat pertama kali ada aktivitas (tidak di-commit)
├── templates/
│   └── index.html      # Struktur halaman satu halaman (SPA)
└── static/
    ├── app.js          # Logika antarmuka, drag-and-drop, pemanggilan API, dan riwayat
    └── style.css       # Gaya tampilan tema gelap
```

### Penjelasan berkas

- **`cipher.py`** berisi `generate_keypair`, `encrypt_bytes`, dan `decrypt_bytes`, serta validasi kunci PEM dan ukuran file. Semua kesalahan yang aman ditampilkan ke pengguna memakai kelas `CipherError`.
- **`app.py`** menyediakan halaman utama dan API JSON. Respons sukses berupa file unduhan dengan header tambahan, sedangkan respons gagal berupa JSON `{"error": "..."}`.
- **`history.py`** menyimpan maksimal 200 entri terbaru ke `history.json`. Yang dicatat hanya waktu, jenis aksi, nama file, ukuran, status, pesan, dan hash. Isi file tidak pernah disimpan.
- **`static/app.js`** mengatur navigasi tab, dropzone, pengiriman form dengan `fetch`, pengunduhan hasil, dan tampilan riwayat.

## Persyaratan

- Python 3.10 atau lebih baru. Versi yang direkomendasikan adalah Python 3.12 atau 3.13.
- `pip` dan modul `venv`.
- Browser modern (Chrome, Edge, Firefox).
- Windows 10/11, Ubuntu, atau WSL.

## Instalasi dan Menjalankan

Semua perintah dijalankan dari folder `cipher-vault`.

### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

Jika PowerShell menolak menjalankan script aktivasi:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Jika `python` tidak dikenali, coba `py -3` sebagai pengganti.

### Windows (CMD)

```bat
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

### Ubuntu atau WSL

```bash
sudo apt update
sudo apt install -y python3-venv python3-full
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

Catatan: Ubuntu dan WSL melarang `pip install` langsung ke sistem (`externally-managed-environment`). Gunakan virtual environment seperti di atas, jangan menambahkan `--break-system-packages`.

Setelah server berjalan, buka **http://127.0.0.1:5050** di browser.

Untuk menghentikan server, tekan `Ctrl+C` di terminal. Untuk keluar dari virtual environment, jalankan `deactivate`.

### Mengganti port

Port default adalah `5050`. Untuk mengubahnya, atur variabel lingkungan `PORT` sebelum menjalankan aplikasi.

```bash
PORT=8000 python app.py            # Ubuntu / WSL
```

```powershell
$env:PORT=8000; python app.py      # PowerShell
```

## Cara Menggunakan

### 1. Buat kunci (tab "1 · Kunci")

1. Pilih ukuran kunci: 2048, 3072, atau 4096 bit.
2. Isi password untuk kunci privat jika diinginkan. Kosongkan jika tidak.
3. Klik **Buat kunci**. Browser akan mengunduh `cipher-keys-<bit>.zip`.
4. Ekstrak ZIP tersebut. Isinya:
   - `public.pem`: dibagikan ke orang yang akan mengirimimu file.
   - `private.pem`: disimpan rahasia. Jangan pernah dibagikan.

### 2. Enkripsi file (tab "2 · Enkripsi")

1. Pilih atau seret file sumber (maksimal 10 MB).
2. Pilih `public.pem` milik penerima.
3. Klik **Enkripsi & unduh**. Hasilnya adalah file dengan akhiran `.cvlt`, misalnya `laporan.pdf.cvlt`.
4. Kartu hasil menampilkan ukuran file, waktu proses, dan SHA-256 file asli.

### 3. Dekripsi file (tab "3 · Dekripsi")

1. Pilih file `.cvlt`.
2. Pilih `private.pem` yang berpasangan dengan `public.pem` saat enkripsi.
3. Isi password jika kunci privat dilindungi password.
4. Klik **Dekripsi & unduh**. File asli akan diunduh dengan nama aslinya.

### 4. Riwayat (tab "4 · Riwayat")

- Menampilkan semua aktivitas kunci, enkripsi, dan dekripsi, termasuk yang gagal beserta alasannya.
- Filter berdasarkan jenis aksi: Semua, Kunci, Enkripsi, atau Dekripsi.
- Tombol **Hapus riwayat** mengosongkan `history.json`.

## Format File `.cvlt`

Semua bilangan bulat ditulis dalam urutan big-endian.

| Bagian | Ukuran | Isi |
|---|---|---|
| MAGIC | 5 byte | `CVLT\x02`, penanda format dan versi |
| Panjang kunci terbungkus | 2 byte | Panjang `wrapped_key` |
| Kunci sesi terbungkus | N byte | Kunci AES-256 acak, dienkripsi RSA-OAEP (SHA-256) |
| Nonce | 12 byte | Nonce acak untuk AES-GCM |
| Panjang nama | 1 byte | Maksimal 255 |
| Nama file asli | M byte | UTF-8, ikut diautentikasi sebagai AAD |
| Ciphertext | sisa | Isi file terenkripsi, diikuti tag GCM 16 byte |

Nama file dimasukkan sebagai AAD (Additional Authenticated Data), sehingga mengubah nama di header akan membuat dekripsi gagal.

## API

Semua endpoint berada di server lokal dan menerima `multipart/form-data` untuk unggahan.

| Metode | Endpoint | Fungsi | Respons sukses |
|---|---|---|---|
| GET | `/` | Halaman utama | HTML |
| POST | `/api/keys` | Membuat pasangan kunci (`bits`, `password`) | ZIP berisi `private.pem` dan `public.pem` |
| POST | `/api/encrypt` | Mengenkripsi file (`source`, `public_key`) | File `.cvlt` |
| POST | `/api/decrypt` | Mendekripsi file (`cipher_file`, `private_key`, `password`) | File asli |
| GET | `/api/history` | Mengambil riwayat | JSON daftar aktivitas |
| DELETE | `/api/history` | Menghapus riwayat | `{"ok": true}` |

Header tambahan pada respons file: `X-Elapsed-Ms`, `X-Output-Bytes`, `X-Input-Bytes`, dan `X-SHA256`.

Respons gagal selalu berbentuk `{"error": "pesan"}` dengan status 400 (kesalahan pengguna), 413 (file terlalu besar), atau 500 (kesalahan server).

## Keamanan

- **Kunci privat** (`private.pem`) adalah satu-satunya cara membuka file. Jika hilang, file tidak bisa dipulihkan.
- **Password kunci privat** sebaiknya diisi. Tanpa password, siapa pun yang memegang `private.pem` bisa mendekripsi file.
- **Kunci sesi AES** dibuat acak untuk setiap file, sehingga dua enkripsi dari file yang sama menghasilkan keluaran berbeda.
- **Integritas** dijamin oleh tag AES-GCM. Jika file atau nama file diubah, dekripsi akan gagal dan tidak ada data yang dikembalikan.
- **Server Flask bawaan** hanya untuk penggunaan lokal. Jangan menjalankannya di internet tanpa server produksi dan HTTPS.
- **Riwayat** hanya menyimpan metadata. Isi file tidak pernah ditulis ke disk oleh aplikasi.

## Batasan

- Ukuran file dibatasi 10 MB.
- Setiap file menggunakan satu kunci RSA untuk membungkus kunci AES, sehingga pengiriman ke banyak penerima harus dienkripsi ulang untuk setiap penerima.
- Aplikasi ini belum mendukung penandatanganan digital atau verifikasi identitas pengirim.
- Riwayat hanya tersimpan di satu komputer.

## Pemecahan Masalah

| Masalah | Solusi |
|---|---|
| `externally-managed-environment` saat `pip install` | Gunakan virtual environment (`python3 -m venv .venv`), jangan memakai `--break-system-packages`. |
| `python: command not found` di Ubuntu/WSL | Gunakan `python3`, atau pasang dengan `sudo apt install python3`. |
| `Activate.ps1` ditolak PowerShell | Jalankan `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` terlebih dahulu. |
| Port 5050 sudah dipakai | Ganti dengan variabel `PORT` seperti di bagian "Mengganti port". |
| "Kunci privat dilindungi password" | Isi kolom password dengan password yang dipakai saat membuat kunci. |
| "Password salah atau file kunci privat tidak valid" | Pastikan password benar dan `private.pem` berpasangan dengan `public.pem` penerima. |
| "Kunci tidak cocok, atau isi file sudah diubah" | File `.cvlt` rusak atau dimodifikasi, atau kunci privat yang digunakan bukan pasangannya. |
| Halaman tidak berubah setelah mengganti file | Muat ulang dengan `Ctrl+F5` untuk membersihkan cache browser. |
