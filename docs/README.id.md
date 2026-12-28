# Lirikin — Panduan Bahasa Indonesia

**Your music. Your lyrics. Your desktop.**  
Widget lirik desktop ringan (*local-first*) untuk **Spotify Desktop** dan **Spotify Microsoft Store Edition** di Windows, dilengkapi tampilan *frosted glass*, Romaji Jepang lokal, terjemahan opsional, equalizer reaktif audio, dan maskot *pixel-art*.

> *Catatan: Lirikin adalah proyek open-source independen dan tidak berafiliasi dengan Spotify.*

---

## Cara Mengunduh

Unduh paket rilis dari halaman [GitHub Releases](https://github.com/fakhrihabibi/Lirikin/releases) (saat dipublikasikan):
- **`Lirikin-Setup-x64.exe`**: Installer Windows per-user (Start Menu shortcut, opsi Desktop & Startup, uninstaller bersih).
- **`Lirikin-Portable-x64.zip`**: Ekstrak ke folder mana saja lalu jalankan `Lirikin.exe` tanpa perlu instalasi Python.
- **`Lirikin-Standalone-x64.exe`**: File tunggal `.exe` siap pakai.

---

## Cara Instalasi

1. **Menggunakan Installer (`Lirikin-Setup-x64.exe`)**:
   - Jalankan installer dan ikuti langkah di layar (tidak memerlukan hak administrator).
   - Data pengguna di `%LOCALAPPDATA%\Lirikin\` tetap aman saat upgrade maupun uninstall.
2. **Menggunakan Versi Portable (`Lirikin-Portable-x64.zip`)**:
   - Ekstrak arsip ZIP ke folder tujuan, lalu klik dua kali `Lirikin.exe`.

*(Catatan: File `.exe` yang belum ditandatangani secara digital dapat memunculkan peringatan Windows SmartScreen saat pertama kali dijalankan.)*

---

## Cara Menggunakan Lirikin

1. Jalankan **Lirikin**.
2. Putar lagu di **Spotify**.
3. **Klik kiri + seret** untuk memindahkan widget, atau seret tepi kiri/kanan untuk mengubah lebar.
4. **Klik kanan** pada widget atau ikon System Tray untuk membuka menu pengaturan.

---

## Fitur Utama

- **Tanpa Spotify API Key**: Membaca metadata lagu dan timeline langsung dari Windows GSMTC.
- **Lirik Tersinkronisasi & Offset**: Mengambil `.lrc` dari `lrclib.net`, mendukung tag `[offset:ms]`, serta penyesuaian sinkronisasi per lagu (`±0.2s`).
- **Offline Mode & Impor Lirik Lokal**: Impor file `.lrc` atau `.txt` untuk lagu yang sedang diputar dan aktifkan **Offline Mode** agar aplikasi tidak melakukan koneksi internet sama sekali.
- **Romaji & Terjemahan Opsional**: Konversi Kanji/Kana ke Romaji secara lokal (`pykakasi`) dan terjemahan asinkron opsional.
- **Audio Visualizer & Maskot Pixel**: Equalizer 3-bar dari audio WASAPI lokal serta maskot **Cat**, **Fox**, dan **Bunny** yang bereaksi terhadap ketukan musik.

---

## Keyboard Shortcuts

| Pintasan / Aksi | Fungsi |
|---|---|
| `Ctrl + Alt + L` | Tampilkan / Sembunyikan widget |
| `Ctrl + Alt + T` | Aktifkan / Matikan mode *Click-Through* (ikon `CT` muncul di pojok kanan atas) |
| `Ctrl + Alt + Up` / `Down` | Geser sinkronisasi lirik (`+0.2s` / `-0.2s`) |
| Scroll Mouse di atas lirik | Lompat waktu pemutaran `+5s` / `-5s` |
| Klik dua kali baris lirik | Lompat ke timestamp baris tersebut |

---

## Pengaturan

Klik kanan widget untuk mengatur:
- **Mode & Size Preset**: 2 baris / 4 baris, `Auto (Flexible)`, `Small`, `Medium`, `Large`.
- **Mascot**: `Cat`, `Fox`, `Bunny`, atau `None`.
- **Translate To**: `Indonesian (id)`, `English (en)`, atau `Romaji / Original`.
- **Offline Mode** & **Import Local Lyrics (.lrc/.txt)...**
- **Settings & Cache**: Ekspor/impor pengaturan, reset tampilan, atau bersihkan cache lirik (lirik impor lokal tidak ikut terhapus).

---

## Offline Mode

Saat **Offline Mode** diaktifkan:
- Aplikasi tidak mengirim permintaan jaringan ke `lrclib.net` maupun layanan terjemahan.
- Lirik yang sudah pernah di-cache serta lirik impor lokal (`.lrc`/`.txt`) tetap dapat ditampilkan.

---

## Troubleshooting

- **Spotify tidak terdeteksi**: Pastikan Spotify sedang memutar lagu dan cek log di `%LOCALAPPDATA%\Lirikin\logs\lirikin.log`.
- **Shortcut bentrok**: Jika aplikasi lain sudah memakai `Ctrl+Alt+L` atau `Ctrl+Alt+T`, Lirikin akan menampilkan notifikasi toast; gunakan ikon System Tray untuk mengontrol widget.
- **Equalizer tidak bergerak**: Pastikan perangkat output audio default Windows aktif dan tidak dalam kondisi mute sistem.

---

## Keterbatasan Aplikasi

- **Windows 10 (22H2 / Build 19045)** sudah teruji; **Windows 11** merupakan target yang belum diuji langsung di perangkat Windows 11.
- WASAPI loopback menangkap seluruh audio output default Windows, bukan hanya Spotify secara eksklusif.
- Terjemahan online menggunakan endpoint Google Translate tidak resmi via `deep-translator` dan dapat terkena batas permintaan (*rate limit*).

---

## Lisensi
Aplikasi gabungan Lirikin didistribusikan di bawah **GNU General Public License v3.0 (GPL-3.0)** ([LICENSE](../LICENSE)), dengan tetap mempertahankan pemberitahuan hak cipta MIT asli pada [LICENSES/MIT-ORIGINAL.txt](../LICENSES/MIT-ORIGINAL.txt). Detail kepatuhan lisensi pihak ketiga tersedia di [THIRD_PARTY_NOTICES.txt](../THIRD_PARTY_NOTICES.txt) dan [docs/LICENSE_COMPLIANCE.md](LICENSE_COMPLIANCE.md).
