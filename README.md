<img src="extension/icons/logo.svg" width="88" alt="Logo Logmager">

# Logmager

**Biar magang nggak bikin mager ngisi logbook.**

Ekstensi browser untuk mengisi **Log Aktivitas Kampus Merdeka** di Student Portal IPB sekaligus.
Tulis kegiatanmu di Excel, pilih folder, klik **Kirim**. Puluhan log selesai dalam hitungan menit.

https://github.com/user-attachments/assets/40432ff5-5cde-4f5c-9bbf-081febb8192a

### **[➜ Pasang Logmager dari Chrome Web Store](https://chromewebstore.google.com/detail/gjhmgccpfhjdnomfgmpolaokeohbolgm)**
Gratis · Chrome & Edge · Password tidak pernah diminta

---

## Cara pakai

### 1. Pasang (sekali)
1. Buka **[Logmager di Chrome Web Store](https://chromewebstore.google.com/detail/gjhmgccpfhjdnomfgmpolaokeohbolgm)**.
2. Klik **Add to Chrome**, lalu **Add extension**.

Logmager akan ter-update otomatis.

### 2. Siapkan folder (sekali di awal magang)
1. Login ke **[Student Portal](https://studentportal.ipb.ac.id)** → **Kemahasiswaan** → **Aktivitas** → **Log Aktivitas**.
2. Klik tombol **Logmager** di kanan bawah.
3. Isi **tanggal mulai**, **tanggal selesai**, dan **hari kerja** magangmu.
4. Klik **Buat folder persiapan**, lalu buat folder baru, misalnya `Documents\Magang`, dan pilih folder itu.

Logmager membuatkan folder seperti ini:
```
persiapan-log-magang-2026-08-03/
├── template-log-magang.xlsx   <- daftar tanggal, tinggal isi kegiatannya
└── bukti/
    ├── 2026-08-03/            <- taruh foto bukti hari itu di sini
    ├── 2026-08-04/
    └── ...
```

### 3. Isi pengaturan (sekali)
Masih di panel, isi bagian **Pengaturan**: jam mulai & selesai, jenis kegiatan, tipe (Offline/Online/Hybrid), lokasi, dan dosen.
Semuanya tersimpan otomatis, jadi kamu tidak perlu mengisinya lagi.

### 4. Kirim log (tiap minggu, atau kapan saja)
1. Buka `template-log-magang.xlsx`, isi kolom **Kegiatan** untuk hari-hari yang mau dikirim, lalu **Save**.
2. *(Opsional)* Taruh foto bukti di `bukti/<tanggal>/`.
3. Buka panel Logmager di halaman Log Aktivitas, klik **Pilih folder persiapan**, lalu pilih folder `persiapan-log-magang-…`.
   Kalau browser bertanya *"Upload … files?"*, klik **Upload**. File hanya dibaca di browser kamu, tidak diunggah ke mana pun.
4. Periksa daftar yang muncul, lalu klik **Kirim**.

Selesai! Tanggal yang sudah ada di portal otomatis dilewati, jadi aman diulang kapan saja.

---

## Pertanyaan umum

<details>
<summary><b>Bukti aktivitas wajib, nggak?</b></summary>

Tidak. Di Pengaturan, centang **Boleh kirim tanpa bukti**. Tanggal yang folder buktinya kosong tetap dikirim
tanpa lampiran dan ditandai *Siap · tanpa bukti*.
</details>

<details>
<summary><b>Bukti boleh berupa apa saja?</b></summary>

JPG, PNG, atau 1 PDF per tanggal. Kalau ada beberapa foto di satu tanggal, semuanya otomatis digabung jadi 1 gambar.
Foto iPhone (HEIC) kadang tidak bisa dibuka Chrome. Ubah ke JPG, atau setel iPhone ke
*Settings → Camera → Formats → Most Compatible*.
</details>

<details>
<summary><b>Folder tidak bisa dipilih / "Buat folder persiapan" gagal</b></summary>

Chrome tidak mengizinkan memilih **Documents**, **Desktop**, atau **Downloads** secara langsung. Buat subfolder baru
di dalamnya, misalnya `Documents\Magang`. Kalau tetap gagal, klik **Unduh .zip**, lalu klik kanan file ZIP-nya → **Extract All**.
</details>

<details>
<summary><b>Biar minggu depan nggak pilih folder lagi?</b></summary>

Setelah memilih folder, klik **Ingat folder ini**. Minggu berikutnya cukup klik **Pakai folder terakhir**.
</details>

<details>
<summary><b>Kegiatanku sudah ada di Google Sheets / spreadsheet sendiri</b></summary>

Di panel, buka **Pakai cara lain**. Blok kolom **Tanggal** dan **Kegiatan**, copy, lalu paste di sana. Setelah itu pilih folder `bukti/`.
Format tanggal yang dikenali antara lain `2026-08-11`, `11/08/2026`, `11 Agustus 2026`, dan `8/11/2026` (format US, terdeteksi otomatis).
</details>

<details>
<summary><b>Tiba-tiba ke-logout dari Student Portal</b></summary>

Portal hanya mengizinkan satu sesi login. Kalau kamu login di browser atau perangkat lain, sesi sebelumnya terputus.
Login lagi, lalu klik **Kirim** ulang. Log yang sudah terkirim tidak akan dobel.
</details>

<details>
<summary><b>Pakai Edge, atau tidak bisa membuka Chrome Web Store?</b></summary>

- **Edge:** buka link Chrome Web Store yang sama. Kalau Edge bertanya, klik **Allow extensions from other stores**.
- **Pasang manual:** unduh `logmager-extension-<versi>.zip` dari [rilis terbaru](https://github.com/guuzenn/logmager/releases/latest)
  dan **Extract All**. Buka `chrome://extensions`, nyalakan **Developer mode**, klik **Load unpacked**, lalu pilih folder hasil extract.
  Cara ini tidak ter-update otomatis.
</details>

<details>
<summary><b>Dulu pakai versi Tampermonkey</b></summary>

Pasang versi Chrome Web Store, lalu hapus script Logmager di Tampermonkey supaya tidak dobel.
Pengaturanmu tetap ada.
</details>

> **Catatan:** Logmager adalah tool tidak resmi dan tidak berafiliasi dengan IPB. Logmager berjalan di tab yang sudah kamu
> login-kan dan hanya berkomunikasi dengan `studentportal.ipb.ac.id`. Isi log tetap tanggung jawabmu, jadi tulis sesuai
> kegiatan asli. Detail privasi ada di [PRIVACY.md](PRIVACY.md).

---

<details>
<summary><b>Untuk developer: Python CLI & build extension</b></summary>

### Python CLI
Butuh Python 3.10+ dan Google Chrome. Di Windows, pakai `py` kalau `python` tidak dikenali.
```bash
pip install -r requirements.txt
```
1. Copy `config.example.yaml` jadi `config.yaml`, lalu isi URL halaman log, tanggal magang, dan nilai default.
2. `python main.py init`: membuat `log.csv` (semua hari kerja) dan folder `bukti/YYYY-MM-DD/`.
   Sudah punya spreadsheet? Isi `file_log: Logbook.xlsx` dan `sheet: NamaSheet` di `config.yaml`.
3. `python main.py cek`: melihat entri yang siap.
4. `python main.py run --dry-run`: browser terbuka, form diisi tanpa disimpan.
5. `python main.py run`: kirim. Opsi: `--limit 5`, `--tanggal 2026-07-14`, `--tanpa-bukti`.

`config.yaml`, `log.csv`, `bukti/`, `*.xlsx`, dan `.browser-profile/` sudah masuk `.gitignore`.

### Build extension
Extension (Manifest V3) dibangun dari `auto-log-ipb.user.js`. Versinya mengikuti `@version` di file itu.
```bash
node tools/build-extension.mjs
```
Hasilnya `dist/extension/` (untuk **Load unpacked**) dan `dist/logmager-extension-<versi>.zip` (untuk Chrome Web Store dan rilis).
</details>
