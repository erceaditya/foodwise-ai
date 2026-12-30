# FoodWise AI

Aplikasi web untuk mencatat bahan dapur dari struk, mengingatkan bahan yang hampir busuk, memilihkan menu, dan menghitung belanja. Semua model berjalan lokal, tanpa API berbayar.

Rizqi Chandra Aditya, 2511600427, Magister Ilmu Komputer, Universitas Budi Luhur.

## Menjalankan di macOS

```bash
brew install python@3.12 tesseract tesseract-lang
cd foodwise-ai
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend && uvicorn app.main:app --port 8000
```

Buka http://localhost:8000 lalu pilih **Coba dengan data contoh**. Contoh struk: `docs/contoh_struk.jpg`.

### Mengaktifkan pengenalan foto (CLIP)

```bash
pip install -r backend/requirements-foto.txt
```

Model diunduh otomatis (sekitar 600 MB) saat foto pertama dibaca. Jalankan ulang server setelah pemasangan.

### Mengaktifkan variasi menu (LLM lokal)

```bash
brew install ollama
ollama serve              # biarkan berjalan di terminal terpisah
ollama pull qwen3:8b      # sekitar 5 GB, cocok untuk RAM 16 GB
```

Bila terasa lambat: `ollama pull qwen3:4b`, lalu jalankan server dengan `OLLAMA_MODEL=qwen3:4b`.

## Aplikasi Android

Versi Android berjalan mandiri di HP (Android 9 atau lebih baru), tanpa server dan tanpa izin internet. GitHub Actions merakit APK setiap kali folder `android` berubah, lalu menerbitkannya di halaman **Releases**.

Mesin pencocokan, menu, dan belanja dipindahkan ke `android/app/src/main/assets/mesin.js` dan menghasilkan keluaran yang sama dengan versi Python pada data uji. Pembacaan foto memakai Google ML Kit, bukan Tesseract, sehingga angka OCR pada `eval/hasil.json` tidak berlaku untuk Android. Pengenalan foto bahan (CLIP) dan variasi menu (LLM) hanya ada di versi web.

APK ditandatangani dengan kunci demo publik (`android/demo.keystore`) dan hanya untuk uji coba.

Setelah mengubah data bahan, resep, atau tampilan web:

```bash
python android/alat/ekspor_model.py
python android/alat/buat_html.py
```

## Tes dan evaluasi

```bash
pip install pytest && pytest -q tests
python eval/evaluasi.py                        # sekitar 5 menit
python eval/evaluasi_foto.py data/foto_uji     # perlu CLIP dan foto asli
python eval/evaluasi_llm.py 30                 # perlu Ollama
```

`evaluasi.py` memakai DejaVu Sans Mono di Linux dan Menlo di macOS, sehingga angka OCR dapat sedikit berbeda antarsistem.

## Status fitur

| Fitur | Status |
|---|---|
| OCR struk, pencocokan, konfirmasi, stok, menu, belanja, dampak, pemantauan | Berfungsi dan diuji |
| Pengenalan foto (CLIP) | Alur kode diuji dengan model tiruan; akurasi model asli belum diukur |
| Variasi menu (LLM) | Validator diuji; kualitas model asli belum diukur |

## Struktur

```
backend/app     main.py (API), receipt.py (OCR), matcher.py, vision.py, planner.py, llm.py, monitoring.py, db.py
backend/data    bahan.csv (45 bahan), resep.txt (40 resep)
frontend        index.html
eval            data uji, skrip, hasil.json
tests           13 tes otomatis
android         aplikasi Android mandiri
docs            TEKNIS.md, DEPLOYMENT.md, MODEL_CARD.md, arsitektur
```
