# Dokumentasi teknis

![Arsitektur](arsitektur.svg)

## Alur integrasi

1. Peramban mengirim gambar atau teks ke `/api/baca/*` dengan token.
2. Backend memeriksa token, ukuran (maksimal 8 MB), dan tanda tangan berkas.
3. Modul AI mengembalikan usulan baris beserta keyakinan. Belum ada yang disimpan.
4. Pengguna memeriksa, lalu `/api/stok` menyimpan stok, koreksi, dan log.
5. `/api/menu` dan `/api/belanja` dihitung dari basis data setiap kali dibuka.

## API

| Metode | Jalur | Fungsi |
|---|---|---|
| POST | /api/daftar, /api/masuk, /api/demo | Akun dan sesi |
| POST | /api/baca/struk, /teks, /foto | Usulan bahan dari AI |
| GET, POST | /api/stok | Lihat dan simpan stok |
| POST | /api/stok/{id}/pakai, /kondisi | Catat pemakaian, umpan balik masa simpan |
| GET | /api/menu | Empat menu teratas |
| POST | /api/menu/masak, /variasi | Kurangi stok, variasi LLM |
| GET | /api/belanja, /api/dampak, /api/pantau | Prakiraan, nilai terbuang, kualitas AI |
| GET, DELETE | /api/akun/ekspor, /api/akun | Hak akses dan hapus data |

Dokumentasi interaktif tersedia di `/docs` saat server berjalan.

## Penanganan kesalahan AI

| Kejadian | Tindakan |
|---|---|
| Keyakinan di bawah 0,55 | Baris tidak diusulkan |
| Keyakinan di bawah 0,80, atau jumlah tidak tertulis | Ditandai "Periksa" |
| Fuzzy dan ML tidak sepakat | Keyakinan dibatasi 0,79 sehingga selalu diperiksa |
| Harga di luar 1/5 sampai 5 kali acuan | Diganti harga acuan dan ditandai |
| Koreksi pengguna | Disimpan sebagai pemetaan khusus rumah tangga itu |
| Gambar gagal dibaca atau melewati 20 detik | Pesan untuk memotret ulang atau mengetik |
| LLM mati atau melanggar aturan | Resep asli tetap tampil |

## Data dan versi model

Foto tidak disimpan. Log hanya memuat modul, keyakinan, hasil, dan latensi. Kata sandi memakai PBKDF2-SHA256 300.000 iterasi; token disimpan dalam bentuk hash. Pengklasifikasi dilatih dari `bahan.csv` dengan benih tetap saat server mulai, sehingga versi data menentukan versi model.
