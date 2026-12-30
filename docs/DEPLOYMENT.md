# Deployment

## Docker

```bash
docker compose up --build
```

Layanan tersedia di port 8000 dan basis data disimpan pada volume `data`.

## Pengaturan

| Variabel | Bawaan | Keterangan |
|---|---|---|
| FOODWISE_DB | backend/foodwise.db | Lokasi SQLite |
| FOODWISE_DEMO | 1 | Isi 0 pada produksi untuk menutup akun contoh |
| CLIP_MODEL | openai/clip-vit-base-patch32 | Nama atau folder model |
| OLLAMA_URL, OLLAMA_MODEL | localhost:11434, qwen3:8b | LLM lokal |

## Daftar periksa produksi

1. Pasang HTTPS di depan aplikasi (Caddy atau Nginx). Tanpa HTTPS, token dan kata sandi terkirim terbuka.
2. Isi `FOODWISE_DEMO=0`.
3. Pindahkan SQLite ke PostgreSQL sebelum memakai lebih dari satu proses.
4. Pindahkan pembatas laju dari memori ke Redis.
5. Jalankan OCR, CLIP, dan LLM sebagai pekerja antrean terpisah.
6. Cadangkan basis data harian dan uji pemulihannya.

Langkah 3 sampai 5 adalah rancangan dan belum diterapkan pada MVP.
