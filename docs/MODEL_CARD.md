# Kartu model: pencocok bahan hybrid

**Kegunaan:** mengubah baris struk berbahasa Indonesia menjadi salah satu dari 45 bahan. Tidak untuk menilai keamanan pangan.

**Pelatihan:** singkatan sintetis dari alias pada `bahan.csv` ditambah kata non-pangan. Tidak ada data pengguna.

**Pengujian:** 105 baris bahan dan 40 baris bukan bahan yang ditulis tangan, terpisah dari pembangkit pelatihan. Akurasi 84,8% (selang kepercayaan 95%: 78,1 sampai 91,4), salah kelas 1,9%, positif palsu 5,0%.

**Keterbatasan:** data uji disusun pengembang, bukan struk toko sungguhan. Singkatan yang belum dikenal hanya 71,4% benar. Bahan di luar 45 jenis tidak dikenali. Bahan daerah kurang terwakili.

**Risiko utama:** salah kelas dapat memberi tanggal simpan yang keliru. Pengendaliannya layar konfirmasi, tanda "Periksa", dan peringatan pemeriksaan fisik untuk bahan berisiko.
