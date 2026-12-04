
## Prasyarat (Requirements)

Pastikan perangkat kamu sudah terinstal:
- **Python 3.8 – 3.11** (disarankan, karena dukungan optimal dari MediaPipe)
- **Webcam** (internal maupun eksternal)

---

## Panduan Instalasi

1. **Clone repositori ini** (atau unduh file `effect_camera.py`):
   ```bash
   git clone https://github.com/muhamadridhoalkautsar-afk/camera_effect.git
   cd camera_effect
   ```

2. **(Opsional) Buat dan aktifkan Virtual Environment:**
   - **Windows:**
     ```bash
     python -m venv venv
     venv\Scripts\activate
     ```
   - **macOS / Linux:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. **Instal pustaka (dependencies) yang dibutuhkan:**
   ```bash
   pip install opencv-python mediapipe numpy
   ```

---

## Cara Menjalankan

Jalankan skrip utama melalui terminal atau *command prompt*:

```bash
python effect_camera.py
```

### Opsi Argumen CLI (Opsional)
Kamu dapat menyesuaikan indeks kamera maupun resolusi layar saat menjalankan program:

```bash
python effect_camera.py --cam 1 --width 1920 --height 1080
```

| Argumen | Default | Keterangan |
| :--- | :--- | :--- |
| `--cam` | `0` | Indeks kamera yang digunakan (ganti ke `1` jika memakai webcam eksternal) |
| `--width` | `1280` | Lebar resolusi tangkapan kamera (dalam piksel) |
| `--height` | `720` | Tinggi resolusi tangkapan kamera (dalam piksel) |

---

## Cara Penggunaan & Kontrol

### 1. Kontrol Gestur Tangan
Arahkan **kedua tangan** ke depan kamera hingga titik pada ibu jari dan jari telunjuk terdeteksi membentuk bidang segi empat:
- **Mengganti Efek:** Rapatkan keempat ujung jari (ibu jari & telunjuk kanan-kiri) hingga menyatu, lalu buka kembali tanganmu untuk berpindah ke efek berikutnya.
- **Mode Fullscreen:** Gerakkan kedua tangan secara cepat maju ke arah kamera (seperti gerakan melempar efek ke layar) untuk mengaktifkan efek ke seluruh layar.
- **Kembali ke Mode Segi Empat:** Jauhkan atau sembunyikan tangan sejenak dari kamera (~0,4 detik), lalu tunjukkan kembali kedua tangan ke layar.

### 2. Kontrol Keyboard (Shortcut)
| Tombol | Fungsi |
| :--- | :--- |
| `N` | Ganti ke efek berikutnya secara manual |
| `F` | *Toggle* mode Fullscreen / Segi Empat |
| `Q` atau `Esc` | Keluar dari aplikasi |

---

## ⚙️ Kustomisasi / Tuning

Kamu bisa mengubah sensitivitas deteksi gestur langsung di bagian atas file `effect_camera.py`:
- `MERGE_RATIO`: Batas jarak jari dianggap menyatu (default: `0.55`)
- `OPEN_RATIO`: Batas jarak jari dianggap terbuka kembali (default: `0.90`)
- `SMOOTH`: Tingkat kehalusan pergerakan kotak efek `0..1` (default: `0.45`)
- `THROW_RATIO`: Sensitivitas gerakan maju/lempar ke kamera (default: `1.20`)